"""Every container the driver starts but the session's own is named and bounded (Day 22, N56): the
boxed spec-drift.py, each boxed git command, the image's claude, its `gh api user` and the probe.
While one runs, an empty file <state>/containers/<name> records it; past its bound it is killed by
name, and its caller gets a failed result. Standard library only, and no driver module, so that every
module that starts a container can import it."""

import os
import secrets
import subprocess

DRIFT_SECONDS = 900
BOUND_SECONDS = 120
KILL_SECONDS = 10

# A container name -> the state folder that records it, for the runs whose caller has no state to
# pass (preflight.image_claude writes it).
states = {}


def suffix():
    # Not uuid.uuid4: tests feed it a list of the sessions' uuids, which a helper would take first.
    return secrets.token_hex(6)


def name(kind):
    return f"driver-{kind}-{suffix()}"


def named(command, name):
    # The command with `--name <name>` right after its `run --rm`.
    if list(command[1:3]) != ["run", "--rm"]:
        raise ValueError("a named command starts <docker> run --rm")
    return [*command[:3], "--name", name, *command[3:]]


def _forget(record):
    if record is not None:
        try:
            os.remove(record)
        except OSError:
            pass


def run(command, seconds, state=None, **kwargs):
    # subprocess.run's result for the command. A command with no --name runs as before, unbounded
    # and unrecorded. A named one is recorded while it runs when a state folder is known; past its
    # bound it is killed by name and returns code None, with "ran past <seconds> s" as its stderr.
    if "--name" not in command:
        return subprocess.run(command, check=False, **kwargs)
    name = command[command.index("--name") + 1]
    if state is None:
        state = states.get(name)
    record = None
    if state is not None:
        folder = os.path.join(state, "containers")
        os.makedirs(folder, exist_ok=True)
        record = os.path.join(folder, name)
        with open(record, "wb"):
            pass
    kwargs.pop("check", None)
    if kwargs.pop("capture_output", False):
        kwargs["stdout"] = subprocess.PIPE
        kwargs["stderr"] = subprocess.PIPE
    text = bool(kwargs.get("text") or kwargs.get("encoding") or kwargs.get("errors"))
    try:
        proc = subprocess.Popen(command, **kwargs)
    except OSError:
        _forget(record)
        raise
    try:
        out, err = proc.communicate(timeout=seconds)
    except subprocess.TimeoutExpired:
        pass
    else:
        _forget(record)
        return subprocess.CompletedProcess(command, proc.returncode, out, err)
    kill(command[0], name)
    out = "" if text else b""
    try:
        rest = proc.communicate(timeout=KILL_SECONDS)
    except subprocess.TimeoutExpired:
        # The container may still run, so its record stays for halt; another communicate would
        # wait, on Windows, for every process that holds the pipes.
        proc.kill()
    else:
        _forget(record)
        out = rest[0] if rest[0] is not None else out
    why = f"ran past {seconds} s"
    return subprocess.CompletedProcess(command, None, out, why if text else why.encode())


def kill(docker, name):
    # docker kill, bounded: past KILL_SECONDS the client is left and the result says so, code None.
    # No stdin of the caller's: on Windows a fake docker is cmd.exe with a python under it.
    args = [docker, "kill", name]
    proc = subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        out, err = proc.communicate(timeout=KILL_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()
        return subprocess.CompletedProcess(args, None, "", f"docker kill ran past {KILL_SECONDS} s")
    return subprocess.CompletedProcess(args, proc.returncode, out, err)
