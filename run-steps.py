"""run-steps.py runs the kit's day loop on a project. --dry-run reads the project and its remote,
prints the one action the driver would take on the next step, and writes nothing in the project.
It exits 0 for start or wait, 1 for park, and 2 when the project lacks a piece of the kit (one
line on stderr for each piece missing). preflight [--project <path>] [--claude <program>] checks the
kit, then the Claude Code CLI, and prints "preflight: ok" and exits 0, or one line per missing
piece on stderr and exits 2. The project is --project; when it is not given, it is the project in
the config (--config, default driver.json beside this file), and a config with a problem exits 2
with one stderr line per problem. halt [--state <dir>] writes <dir>/halt and kills the driver's
process tree when its lock names a live process, then reports on the run's issue from
<dir>/run.json; clear [--state <dir>] removes the halt file and a stale lock, and refuses while a
driver lives. Neither needs a project or a config; --state defaults to the state folder beside this
file. live-check [--state] [--claude] [--python] runs the driver's own tests on the installed Claude
Code and, when they end "OK" with no skip, records its version in <state>/live-checked.txt; on
refuses to start on a version that file does not list. raise [--config] [--state] lifts a lowered level back to driver.json's, writing a raise line to <state>/switches.jsonl. off [--config] [--project] [--gh] closes the project's open "Driver run" issues. status [--config] [--project] [--state] [--gh] [--watch [--poll]] prints where the driver is, one line per step, parks by reason and the cost per merged pull request; with --watch it prints again every --poll seconds until no session is live; it takes no lock and writes nothing. --once
[--config] [--project] [--state] [--claude] [--gh] [--model] [--poll] [--session-minutes] [--limit-hours] does one step's checks in order:
halt, config, the driver's own repository (the project is the driver's folder, or both share an
origin URL), lock, the driver's folder left clean, preflight, the tree brought to main, decide, the evidence run, then the run log;
for now it prints "would start: <sentence>" and starts nothing."""

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from driver import boxgit, hostgit, issues, listen, livecheck, night, once, runlog, status, switches
from driver.config import load as load_config
from driver.decide import Facts, decide
from driver.preflight import box_line, cli_lines, git, kit_lines, token_line


def sha_of(done, ref):
    # The sha `git ls-remote` printed for the ref, or None when it printed no such line.
    for line in done.stdout.splitlines():
        if line.endswith("\t" + ref):
            return line.split("\t")[0]
    return None


def read_facts(project):
    # The remote is read live with ls-remote, not through the remote-tracking refs a fetch moves.
    status = git(project, "status", "--porcelain")
    branch = git(project, "symbolic-ref", "-q", "--short", "HEAD")
    main = git(project, "rev-parse", "--verify", "-q", "refs/heads/main")
    origin = git(project, "ls-remote", "origin", "refs/heads/main")
    heads = git(project, "ls-remote", "--heads", "origin")
    refs = git(project, "for-each-ref", "--format=%(refname:short)", "refs/heads")
    return Facts(
        dirty=tuple(line for line in status.stdout.splitlines() if line),
        branch=branch.stdout.strip() if branch.returncode == 0 else None,
        main=main.stdout.strip() if main.returncode == 0 else None,
        origin_main=sha_of(origin, "refs/heads/main"),
        branches=tuple(line for line in refs.stdout.splitlines() if line),
        remote_branches=tuple(
            line.partition("\t")[2].removeprefix("refs/heads/")
            for line in heads.stdout.splitlines()
            if "\t" in line
        ),
    )


def run_command(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run the kit's day loop on a project.")
    parser.add_argument(
        "command",
        nargs="?",
        choices=[
            "preflight",
            "halt",
            "clear",
            "off",
            "status",
            "on",
            "live-check",
            "raise",
            "listen",
        ],
        help="check the kit and the Claude Code CLI, halt, clear or turn off the driver, print its status, run on, run the live check, raise the level to driver.json's, or listen to the bot while no driver runs",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print the next action, change nothing"
    )
    parser.add_argument("--project", default=None, type=Path, help="the project's folder")
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="the driver's config, read when --project is not given",
    )
    parser.add_argument(
        "--claude",
        default="claude",
        help="the Claude Code program the preflight checks, found on PATH",
    )
    parser.add_argument(
        "--python",
        default=sys.executable,
        help="the Python that runs live-check's tests",
    )
    parser.add_argument(
        "--state",
        type=Path,
        default=Path(__file__).resolve().parent / "state",
        help="the driver's state folder: halt, lock, settings",
    )
    parser.add_argument(
        "--once", action="store_true", help="do one step: check, then start its session"
    )
    parser.add_argument("--gh", default="gh", help="the GitHub CLI program, found on PATH")
    parser.add_argument("--docker", default="docker", help="the Docker CLI program, found on PATH")
    parser.add_argument("--model", default="opus", help="the session's model")
    parser.add_argument(
        "--poll",
        type=float,
        default=30,
        help="seconds between reads of the project's issues during a session or a wait",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="with status: print it again every --poll seconds until no session is live",
    )
    parser.add_argument(
        "--wait-minutes",
        type=float,
        default=30,
        help="minutes on waits that have a bound: no checks, the evidence run",
    )
    parser.add_argument(
        "--session-minutes",
        type=float,
        default=120,
        help="minutes a session may run before its tree is killed and the step parks",
    )
    parser.add_argument(
        "--limit-hours",
        type=float,
        default=6,
        help="hours to the usage limit's reset the driver waits for; further, the step parks",
    )
    parser.add_argument(
        "--telegram-on",
        type=int,
        default=None,
        help="the Unix second of the Telegram /on that started this run (set by listen); its comment goes on the run's issue, and the run takes every waiting command as its own",
    )
    args = parser.parse_args(argv)
    # Whether --config was given: beside --project, only a config given boxes off, status, preflight
    # and the dry run.
    config_given = args.config is not None
    if not config_given:
        args.config = Path(__file__).resolve().parent / "driver.json"
    # Only `on` mirrors the /on that started it; --once would reach the mirror too, so it is refused.
    if args.telegram_on is not None and (args.once or args.command != "on"):
        print("run-steps.py: --telegram-on goes only with on", file=sys.stderr)
        return 2
    if args.once:
        if args.dry_run or args.command:
            print("run-steps.py: --once goes alone", file=sys.stderr)
            return 2
        return once.run(args, Path(__file__).resolve().parent, read_facts)
    if args.command == "on":
        if args.dry_run:
            print("run-steps.py: on goes alone", file=sys.stderr)
            return 2
        return night.run(args, Path(__file__).resolve().parent, read_facts)
    # listen reads driver.json itself, as on does.
    if args.command == "listen":
        if args.dry_run:
            print("run-steps.py: listen goes alone", file=sys.stderr)
            return 2
        return listen.run(args, Path(__file__).resolve().parent)
    # halt and clear touch only the state folder, so they run with no project and no config.
    if args.command == "halt":
        return switches.halt(args.state, args.docker, Path(__file__).resolve().parent)
    if args.command == "clear":
        return switches.clear(args.state)
    # live-check needs no project or config either: it runs the driver's own tests.
    if args.command == "live-check":
        return livecheck.run(args, Path(__file__).resolve().parent)
    # The config is opened only when --project is not given: a project named on the command line
    # must not depend on a file the person may not have.
    # status takes the config's level when it reads a config; with --project it prints level 1.
    status_extra = {}
    # raise goes back to driver.json's level, which --project does not carry.
    if args.command == "raise" and args.project is not None:
        print(
            "cannot raise: raise reads the level from driver.json; give --config, not --project",
            file=sys.stderr,
        )
        return 2
    config = None
    if args.project is None:
        config, lines = load_config(args.config)
        if lines:
            for line in lines:
                print(line, file=sys.stderr)
            return 2
        args.project = config["project"]
        status_extra["level"] = config.get("level", 1)
    if args.command == "raise":
        return switches.lift(args.state, config.get("level", 1))
    box = box_keys(args, config, config_given)
    if box is None:
        return commands(args, status_extra)
    home = Path(__file__).resolve().parent
    # status takes no lock and writes nothing, so its helpers are named and bounded, not recorded.
    state = None if args.command == "status" else args.state
    with boxgit.held(
        shutil.which(args.docker) or args.docker, *box, args.project, home, state=state
    ):
        return commands(args, status_extra, box)


def box_keys(args, config, config_given):
    # The image and the secrets file off, status, preflight and the dry run run boxed with, or None.
    # A config read names them; beside --project, a --config given on the command line is read for
    # these two keys alone. The default driver.json beside --project boxes nothing: a project named
    # on the command line must not depend on a file the person may not have.
    if config is None:
        if not config_given:
            return None
        try:
            config = json.loads(args.config.read_bytes())
        except (OSError, ValueError):
            return None
        if not isinstance(config, dict):
            return None
        keys = (config.get("container_image"), config.get("container_secrets"))
        return keys if all(isinstance(key, str) for key in keys) else None
    if "container_image" not in config:
        return None
    return config["container_image"], config["container_secrets"]


def commands(args, status_extra, box=None):
    # Boxed (box is the image and the secrets file), every git command on the checkout runs in the
    # session's image, and preflight and the dry run check Docker, the image, the secrets file and
    # the token first: their kit's reads would run that docker (C21.8).
    if args.command == "off":
        return switches.off(args.project, args.gh)
    if args.command == "status":
        return status.run(
            args.project,
            args.gh,
            args.state,
            watch=args.poll if args.watch else None,
            **status_extra,
        )
    if box is not None and (args.command == "preflight" or args.dry_run):
        line = box_line(args.docker, *box)
        if line is None:
            line = token_line(args.docker, *box, args.state)
        if line:
            print(line, file=sys.stderr)
            return 2
    if args.command == "preflight":
        lines, _ = kit_lines(args.project)
        lines += cli_lines(args.claude)
        if lines:
            for line in lines:
                print(line, file=sys.stderr)
            return 2
        print("preflight: ok")
        return 0
    if not args.dry_run:
        print("run-steps.py: give --dry-run, --once or a command", file=sys.stderr)
        return 2
    lines, drift = kit_lines(args.project)
    if lines:
        for line in lines:
            print(line, file=sys.stderr)
        return 2
    facts = read_facts(args.project)
    action = decide(drift, facts)
    # As --once: a closed parked issue of a phase's end's exact title answers it, and so does level 3's
    # chain record of it in the run log. Nothing else reads one.
    if action.kind == "park" and action.line.startswith("park: the end of Phase "):
        answered, reason = issues.closed_parks(args.project, args.gh)
        if reason:
            print(f"cannot read the project: {reason}", file=sys.stderr)
            return 2
        answered = answered | runlog.chained(args.state)
        action = decide(drift, facts, answered)
    print(action.line)
    return 1 if action.kind == "park" else 0


def main(argv=None) -> int:
    # Every program the driver starts, whatever the command, runs its git with the project's hooks
    # and core.fsmonitor off, and the environment is put back when main() returns or raises
    # (C20.1, C20.10). A session gets the environment main() was started with (C20.3).
    with hostgit.held():
        return run_command(argv)


if __name__ == "__main__":
    # A parent reading through a pipe reads UTF-8, whatever the locale and PYTHONIOENCODING say;
    # a console keeps its own encoding. Here, not in main(): tests call main() under StringIO.
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
