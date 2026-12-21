"""The checks run before a dry run or a session: the project's kit (spec-drift.py, pr-names.py,
evidence.yml and the fields of spec-drift.py's JSON), the remote origin, and the Claude Code CLI
(`--version` and `--help` only), and Docker, the image and the secrets file of a container. Each
check returns the lines of what is missing, none when nothing is. The image's claude, its gh and the
boxed reads run as containers named, recorded and bounded by driver.containers (Day 22)."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from driver import boxgit, containers

# How every command runs: its output read as UTF-8 text; each caller checks its exit code.
READ = {"capture_output": True, "text": True, "encoding": "utf-8"}
# The CLI's output is not ours to trust as UTF-8, so a bad byte is replaced rather than fatal.
CLI = {**READ, "errors": "replace"}
# The oldest Claude Code the driver was checked on, and the flags plan.md's "What to build",
# item 2, passes to `claude -p`, with --resume from the same item.
OLDEST = (2, 1, 170)
FLAGS = (
    "--print",
    "--model",
    "--output-format",
    "--max-budget-usd",
    "--permission-mode",
    "--strict-mcp-config",
    "--settings",
    "--append-system-prompt-file",
    "--session-id",
    "--resume",
)


def git(project, *args):
    # Only the reads the dry run needs; the tests fail on any other subcommand. A login prompt
    # would wait for a person, so git is told to fail instead. Boxed, git runs in the session's
    # image (boxgit), and a docker that cannot be started reads as exit 127 with no output, as _gh
    # reads a gh that cannot be; on the host such a git still raises.
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    command = [*boxgit.prefix(project), *args]
    try:
        return boxgit.run(
            boxgit.prefix(project), args, containers.BOUND_SECONDS, cwd=project, env=env, **READ
        )
    except OSError:
        if boxgit.current is None:
            raise
        return subprocess.CompletedProcess(command, 127, "", "")


# The boxed read's shell: it copies the read-only /work and runs spec-drift.py on the copy, so the
# script can write what it likes and the project is still not written (C25.16).
ON_A_COPY = 'cp -a /work /tmp/w && cd /tmp/w && exec python "$@"'


def drift_in_box(project, tmp):
    # spec-drift.py in the session's image: the project read-only at /work and the temporary folder
    # at /out, each by its realpath (on Windows a temporary folder may otherwise be an 8.3 short
    # name). The command still ends as it did, its --out and --cache in /out.
    current = boxgit.current
    return [
        current.docker,
        "run",
        "--rm",
        "--env-file",
        current.secrets,
        "--mount",
        f"type=bind,source={os.path.realpath(project)},target=/work,readonly",
        "--mount",
        f"type=bind,source={os.path.realpath(tmp)},target=/out",
        "-w",
        "/work",
        current.image,
        "sh",
        "-c",
        ON_A_COPY,
        "sh",
        "scripts/spec-drift.py",
        "--out",
        "/out/spec-drift.json",
        "--cache",
        "/out/cache.json",
    ]


def _remove(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def _read_drift(project, kept=None):
    # One read in its own temporary folder: the drift dict or None, the line saying why there is
    # none, and the cache.json the run left, its bytes or None. A kept cache is copied in first,
    # as bytes, never parsed. Each read has a new folder and a new name, so a second never reads
    # the first's output and a first that outlived its kill cannot write into the second's.
    script = project / "scripts" / "spec-drift.py"
    # The output and the cache go outside the project, so the dry run leaves nothing in it.
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "spec-drift.json"
        cache = Path(tmp) / "cache.json"
        if kept is not None:
            shutil.copyfile(kept, cache)
        boxed = boxgit.current is not None
        if boxed:
            name = containers.name("drift")
            cmd = containers.named(drift_in_box(project, tmp), name)
        else:
            cmd = [sys.executable, str(script), "--out", str(out), "--cache", str(cache)]
        # Its output is not read for anything, so a bad byte in it is replaced, not fatal.
        try:
            if boxed:
                state = boxgit.current.state
                done = containers.run(
                    cmd, containers.DRIFT_SECONDS, state=state, cwd=project, **CLI
                )
            else:
                done = subprocess.run(cmd, check=False, cwd=project, **CLI)
        except OSError:
            # Only boxed: a docker that cannot start, which box_line refuses first (C21.8).
            if not boxed:
                raise
            done = subprocess.CompletedProcess(cmd, 127, "", "")
        if done.returncode is None:
            seconds = containers.DRIFT_SECONDS
            reason = (
                f"cannot read the project: scripts/spec-drift.py in `{name}` ran past {seconds} s, "
                "killed"
            )
            return None, reason, None
        if done.returncode != 0:
            code = done.returncode
            return None, f"cannot read the project: scripts/spec-drift.py exited {code}", None
        try:
            drift = json.loads(out.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            drift = None
        if not isinstance(drift, dict):
            return None, "cannot read the project: scripts/spec-drift.py wrote no JSON", None
        return drift, None, cache.read_bytes() if cache.exists() else None


def run_drift(project):
    # Returns the drift dict, or None and the line saying why there is none. Boxed, spec-drift.py
    # runs in the session's image on a copy of the project, mounted read-only at /work, with the
    # temporary folder at /out, so it runs no program on the host and writes nothing in the
    # project (C21.4, C25.16).
    state = boxgit.current.state if boxgit.current is not None else None
    # Boxed with a state folder, the read's cache is kept there between reads (C25.16): the host
    # copies its bytes in and out and never parses them. With no state folder, or unboxed, none is.
    kept = Path(state) / "drift-cache.json" if state is not None else None
    if kept is not None and kept.exists():
        drift, reason, cache = _read_drift(project, kept)
        if reason is not None:
            # A cache the script cannot read must not stop every later read: it is dropped, and
            # the read run once more without it. Two runs at most, each under its own bound.
            _remove(kept)
            drift, reason, cache = _read_drift(project)
    else:
        drift, reason, cache = _read_drift(project)
    if kept is None:
        return drift, reason
    if reason is not None or cache is None:
        # A failed read keeps no cache, and a script that writes no cache.json keeps none.
        kept.unlink(missing_ok=True)
    else:
        # Whatever cache.json the run left is kept, rewritten or as it was copied in; written
        # beside and renamed, so a reader never sees half a file.
        written = kept.with_name(kept.name + ".tmp")
        written.write_bytes(cache)
        os.replace(written, kept)
    return drift, reason


def field_lines(drift):
    lines = []
    for path in ("now.next_step", "now.open_prs", "order", "days"):
        node = drift
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                lines.append(f"cannot read the project: spec-drift.py's JSON has no {path}")
                break
            node = node[part]
    # A key present with the value None is not missing: a day with no phase is a park, not a refusal.
    days = drift.get("days")
    if isinstance(days, list):
        for i, entry in enumerate(days):
            for key in ("day", "phase", "status"):
                if not isinstance(entry, dict) or key not in entry:
                    lines.append(
                        f"cannot read the project: spec-drift.py's JSON has no days[{i}].{key}"
                    )
    return lines


def github_line(project, drift):
    # Without a GitHub login spec-drift.py exits 0 with no pull requests, so a dry run would
    # start a step it should wait on. The kit's caveat says it found no GitHub remote.
    meta = drift.get("meta")
    caveats = meta.get("caveats", []) if isinstance(meta, dict) else []
    if not any(str(c).startswith("No GitHub remote") for c in caveats):
        return None
    if "github.com" in git(project, "ls-remote", "--get-url", "origin").stdout:
        return (
            "cannot read the project: GitHub could not be read (spec-drift.py found no GitHub "
            "remote, but origin is on github.com)"
        )
    return None


def remote_line(project):
    # With no remote named origin, `ls-remote --get-url` prints "origin" itself; the dry run
    # then parks on "no origin/main" rather than refusing here.
    url = git(project, "ls-remote", "--get-url", "origin").stdout.strip()
    if url == "origin":
        return None
    done = git(project, "ls-remote", "origin")
    if done.returncode != 0:
        return f"cannot read the project: origin could not be read (git ls-remote exited {done.returncode})"
    return None


def kit_lines(project):
    # One line for each piece missing, in the order of the spec's table. The drift is read only
    # when its script is there, and the checks on it only when it was read.
    lines = []
    script = project / "scripts" / "spec-drift.py"
    if not script.exists():
        lines.append(f"cannot read the project: {script} is missing")
    for piece in ("scripts/pr-names.py", ".github/workflows/evidence.yml"):
        if not (project / piece).exists():
            lines.append(f"cannot read the project: {piece} is missing")
    drift = None
    if script.exists():
        drift, line = run_drift(project)
        if line is not None:
            lines.append(line)
    if drift is not None:
        lines += field_lines(drift)
    github = github_line(project, drift) if drift is not None else None
    if github is not None:
        lines.append(github)
    else:
        remote = remote_line(project)
        if remote is not None:
            lines.append(remote)
    return lines, drift


def listed(flag, text):
    # A flag is listed when no letter, digit or dash follows it (--settings-file is not
    # --settings). 2.1.170 lists --append-system-prompt-file only as --append-system-prompt[-file].
    if re.search(re.escape(flag) + r"(?![A-Za-z0-9-])", text):
        return True
    return flag.endswith("-file") and (flag[: -len("-file")] + "[-file]") in text


def cli_lines(program, command=None):
    # Runs only `<program> --version` and `<program> --help`: neither starts a session. A command
    # given (as image_claude returns it) runs in place of the program found on PATH.
    if command is None:
        path = shutil.which(program)
        if path is None:
            return [f"cannot run a session: {program} is not found"]
        command = [path]
    lines = []
    done = containers.run([*command, "--version"], containers.BOUND_SECONDS, **CLI)
    found = re.match(r"(\d+)\.(\d+)\.(\d+)", done.stdout.lstrip()) if done.returncode == 0 else None
    if found is None:
        lines.append(f"cannot run a session: {program} --version printed no version")
    elif tuple(map(int, found.groups())) < OLDEST:
        version = ".".join(found.groups())
        oldest = ".".join(map(str, OLDEST))
        lines.append(
            f"cannot run a session: Claude Code {version} is older than {oldest}, "
            "the oldest the driver was checked on"
        )
    done = containers.run([*command, "--help"], containers.BOUND_SECONDS, **CLI)
    lines += [
        f"cannot run a session: {program} --help lists no {flag}"
        for flag in FLAGS
        if not listed(flag, done.stdout)
    ]
    return lines


def image_claude(docker, image, state=None):
    # The image's claude runs in a container of its own, so the version checked is the image's. It
    # is named, and recorded in the state given, else the box's: containers.run reads it by name.
    name = containers.name("claude")
    if state is None and boxgit.current is not None:
        state = boxgit.current.state
    containers.states[name] = state
    return [shutil.which(docker) or docker, "run", "--rm", "--name", name, image, "claude"]


def box_line(docker, image, secrets):
    # The first of Docker, the image and the secrets file that fails, or None. Only `docker version`
    # and `docker image inspect` run: no container starts here.
    path = shutil.which(docker)
    if path is None:
        return f"cannot start: Docker does not run: {docker} is not found"
    done = subprocess.run([path, "version", "--format", "{{.Server.Version}}"], check=False, **CLI)
    if done.returncode != 0:
        errors = [line.strip() for line in done.stderr.splitlines() if line.strip()]
        last = errors[-1] if errors else f"exit {done.returncode}"
        return f"cannot start: Docker does not run: {last}"
    done = subprocess.run([path, "image", "inspect", image], check=False, **CLI)
    if done.returncode != 0:
        return f"cannot start: the image `{image}` is not built; docs/container.md says how"
    if not os.path.isfile(secrets):
        return f"cannot start: the secrets file `{secrets}` does not exist"
    return None


def token_line(docker, image, secrets, state=None):
    # The session's token, tried in the image before a step (H22.1): a line when GitHub refuses it
    # or gh fails, else None. Named and bounded as Day 22's runs are.
    name = containers.name("gh")
    command = [shutil.which(docker) or docker, "run", "--rm", "--name", name]
    command += ["--env-file", secrets, image, "gh", "api", "user"]
    seconds = containers.BOUND_SECONDS
    done = containers.run(command, seconds, state, **CLI)
    if done.returncode == 0:
        return None
    if done.returncode is None:
        return f"cannot start: `gh api user` in the box gave no answer in {seconds} s"
    errors = [line.strip() for line in done.stderr.splitlines() if line.strip()]
    last = errors[-1] if errors else "no output"
    if "(HTTP 401)" in last:
        return f"cannot start: GitHub refuses the token in {secrets}: {last}"
    return f"cannot start: `gh api user` in the box failed (exit {done.returncode}): {last}"
