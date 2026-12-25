"""What a session needs before it starts: the kit and the CLI checked, its uuid, the run's issue and
`run.json`, the settings, the run log's start line, the command and the prompt."""

import json
import os
import shutil
import uuid

from driver import box, boxgit, issues, livecheck, notify, runlog
from driver import settings as driver_settings
from driver.parks import refuse
from driver.phone import mirror
from driver.preflight import box_line, cli_lines, image_claude, kit_lines, token_line
from driver.steps import classify


def preflight(args, project, config):
    # The kit and the CLI are checked before the project's issues are read.
    if "container_image" in config:
        # The keys come as a pair (driver.config.load), and only the first of Docker, the image and
        # the secrets file that fails is printed; the image's Claude Code is checked in place of
        # the PC's. Boxed, the kit's reads run in that container, so it is checked first, and a
        # failure refuses alone, before any spec-drift.py runs (C21.8). The token is tried in the
        # image after the box and before the image's claude (H22.1).
        image = config["container_image"]
        line = box_line(args.docker, image, config["container_secrets"])
        if line is None:
            line = token_line(args.docker, image, config["container_secrets"], args.state)
        # The reviewer's own file, when it has one, is tried in the same words as the step's.
        review_secrets = config.get("container_review_secrets")
        if line is None and config.get("review") and review_secrets is not None:
            line = box_line(args.docker, image, review_secrets)
            if line is None:
                line = token_line(args.docker, image, review_secrets, args.state)
        first = (
            [line]
            if line
            else cli_lines("the image's claude", image_claude(args.docker, image, args.state))
        )
        if first:
            return None, refuse(first)
    lines, drift = kit_lines(project)
    if "container_image" not in config:
        lines += cli_lines(args.claude)
    if lines:
        return None, refuse(lines)
    return drift, None


def open_record(args, project, sentence, session, open_list):
    # The run's issue, opened or reused, and run.json beside it: the record a halt's report reads.
    number, reason = issues.open_run(
        project, args.gh, sentence, session, open_list, state=args.state
    )
    if reason:
        return None, reason
    date = getattr(args, "telegram_on", None)
    if date is not None:
        # The /on that started this run, as the run issue's first comment; once a run.
        note = mirror(args, project, number, date, "/on", "started")
        args.telegram_on = None
        if note:
            print(f"telegram: /on{note}", flush=True)
    record = {
        "project": os.path.realpath(project),
        "gh": shutil.which(args.gh),
        "issue": number,
        "step": sentence,
        "session": session,
    }
    # Boxed, the halt's report reads the checkout in the same image; a halt reads no config, so the
    # keys go into the record (C21.9).
    if boxgit.current is not None:
        record["container_image"] = boxgit.current.image
        record["container_secrets"] = boxgit.current.secrets
    # Written as bytes, as the rest of the state is. The session may halt the driver, and the
    # halt's report reads the run's issue from here; the file goes once the step's outcome is out.
    run_path = os.path.join(args.state, "run.json")
    with open(run_path, "wb") as run_file:
        run_file.write(json.dumps(record).encode("utf-8"))
    return record, None


def reached(args, home, project, config):
    # The session's uuid, and with the container keys the probe that checks the session's folders
    # first: a line from it refuses the start, before any issue is opened or any run log line made.
    session = str(uuid.uuid4())
    if "container_image" not in config:
        return session, None
    for folder in ("refusals", "claude"):
        os.makedirs(os.path.join(args.state, folder), exist_ok=True)
    image, secrets = config["container_image"], config["container_secrets"]
    return session, box.reach(args.docker, image, secrets, home, args.state, project, session)


def command(args, home, config, settings, session, extra=()):
    # The session's claude command line, before any container wraps it; `extra` goes before
    # --session-id (the reviewer's --agents and --agent, Track E1).
    boxed = "container_image" in config
    return [
        "claude" if boxed else shutil.which(args.claude),
        "-p",
        "--model",
        args.model,
        "--output-format",
        "stream-json",
        "--verbose",
        "--max-budget-usd",
        str(config["budget_usd"]),
        "--permission-mode",
        "auto",
        "--strict-mcp-config",
        "--settings",
        "/state/container-settings.json" if boxed else settings,
        "--append-system-prompt-file",
        "/driver/rules/session.md"
        if boxed
        else os.path.join(os.path.abspath(str(home)), "driver", "rules", "session.md"),
        *extra,
        "--session-id",
        session,
    ]


def begin(args, home, project, config, step, session, level=None, phase=None):
    # Everything a session needs before it starts: its uuid, the run's issue, the settings, the run
    # log's start line, the command and the prompt. Returns (record, command, prompt, None), or
    # (None, None, None, reason) when the run's issue could not be opened. level and phase, given at
    # level 2 or 3, go on the start line.
    sentence = step.sentence
    record, reason = open_record(args, project, sentence, session, step.open_list)
    if reason:
        return None, None, None, reason
    # The settings are written afresh, and the start line is in the log before the session runs.
    settings_path = driver_settings.write(args.state, home)
    path = shutil.which(args.claude)
    boxed = "container_image" in config
    if boxed:
        # The session runs in a container named for it: its Claude Code is the image's, and its
        # settings and rules are the copies the container mounts.
        image = config["container_image"]
        record["container"] = f"driver-{session}"
        driver_settings.write(args.state, home, inside=True)
        version = livecheck.version(*image_claude(args.docker, image, args.state))
    else:
        version = livecheck.version(path)
    record["at"] = runlog.start(
        args.state,
        sentence,
        classify(sentence).prefix,
        session,
        version,
        issue=record["issue"],
        container=record.get("container"),
        level=level,
        phase=phase,
    )
    notify.tell(args, f"started: {sentence}\n/status shows it; /stop halts")
    argv = command(args, home, config, settings_path, session)
    if boxed:
        argv = box.command(
            args.docker,
            image,
            config["container_secrets"],
            home,
            args.state,
            project,
            record["container"],
            argv,
        )
    # The prompt is on stdin, not in an argument: cmd.exe drops a newline and what follows it.
    prompt = (
        f"Next step: {sentence}\n"
        "Do this one step as CLAUDE.md says, open its one pull request, and stop.\n"
    )
    return record, argv, prompt, None
