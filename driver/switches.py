"""halt, clear, raise and off, the switches a person pulls with run-steps.py; halt, clear and raise
also write the switch log (switchlog.py). halt writes <state>/halt and,
when the lock names a live driver, kills that process's tree; it also kills a session the run log
names as still alive, the container the run log names for a session, and each helper container
recorded in <state>/containers/. Only after every kill does it report on the run's issue from
<state>/run.json. clear removes the halt file and a stale lock, and refuses while a
driver lives. raise lifts a lowered level back to driver.json's. off closes the project's open
"Driver run" issues, so the run ends after its current step. Each prints its lines and returns its exit code; none starts anything."""

import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys

from driver import boxgit, issues, lock, once, runlog, switchlog

TREE = "halt: set; killed pid {} and the processes it started"
REPORT_KEYS = ("project", "gh", "issue", "step", "session")


def halt(state, docker="docker", home=None):
    os.makedirs(state, exist_ok=True)
    with open(os.path.join(state, "halt"), "wb") as f:
        f.write(f"halted at {lock.now().strftime(lock.STAMP)}".encode())
    # Read before the lock's kill, so that a session outside the driver's tree is still known.
    session, pid, reason = runlog.live_session(state)
    if reason:
        print(f"halt: {reason}; no session was looked for")
    # The report is owed by either kill, and made once, after every container is killed (C22.13).
    code, owed, found = 0, False, False
    if os.path.exists(lock.path(state)):
        held = lock.read(state)
        if held is None:
            print(f"halt: set; {lock.path(state)} cannot be read, so nothing was killed")
            code, found = 1, True
        elif lock.lives(*held):
            found = True
            code = kill(held[0])
            if code == 0:
                owed = True
    # Alive after the lock's kill means it was outside that tree; one the kill ended is not read.
    tried = session is not None and runlog.live_session(state)[:2] == (session, pid)
    if tried and kill_session(session, pid):
        owed = True
    # A container outlives the docker client that ran it, so the one the log names is killed too.
    container_session, name = runlog.live_container(state)
    if name and _kill_container(docker, container_session, name):
        found = True
    # Each helper running records its name in <state>/containers/. A record whose container is
    # killed or gone is removed; one whose kill failed stays, for the next halt.
    helpers = os.path.join(state, "containers")
    if os.path.isdir(helpers):
        for helper in sorted(os.listdir(helpers)):
            record = os.path.join(helpers, helper)
            if not os.path.isfile(record):
                continue
            killed = _kill_container(docker, None, helper)
            if killed is not None:
                try:
                    os.remove(record)
                except OSError:
                    pass  # the helper's own run may remove it first
            if killed:
                found = True
    if owed:
        _report(state, docker, home)
    # Written after the kills. The session named is the one alive before them: the lock's kill ends it
    # too, and then tried is false, though this halt stopped it.
    switchlog.append(state, "halt", why="run-steps.py halt", session=session)
    if not found and not tried:
        print("halt: set; no driver is running")
    return code


def kill(pid):
    if os.name == "nt":
        reason = _taskkill(pid)
        if reason is None:
            print(TREE.format(pid))
            return 0
        print(f"halt: set; could not kill pid {pid}: {reason}")
        return 1
    # Only a process that leads its group takes its children with a group kill.
    try:
        if os.getpgid(pid) != pid:
            os.kill(pid, signal.SIGKILL)
            print(f"halt: set; killed pid {pid} only: it does not lead its process group")
            return 0
        os.killpg(pid, signal.SIGKILL)
    except OSError as exc:
        print(f"halt: set; could not kill pid {pid}: {exc.strerror or exc}")
        return 1
    print(TREE.format(pid))
    return 0


def _taskkill(pid):
    # None when taskkill ends the tree, else the reason it did not.
    done = subprocess.run(
        ["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, text=True, check=False
    )
    if done.returncode == 0:
        return None
    lines = [line.strip() for line in done.stderr.splitlines() + done.stdout.splitlines()]
    return next((line for line in lines if line), f"taskkill exited {done.returncode}")


def _kill_tree(pid):
    # None when the session's tree is killed, else why not. A session leads no process group.
    if os.name == "nt":
        return _taskkill(pid)
    for target in [pid, *once.descendants(pid)]:
        try:
            os.kill(target, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except OSError as exc:
            return exc.strerror or str(exc)
    return None


def kill_session(session, pid):
    # True when killed. A failure is said, and changes no exit code: the halt file stands.
    reason = _kill_tree(pid)
    if reason is None:
        print(f"halt: set; killed session `{session}` (pid {pid}) and the processes it started")
        return True
    print(f"halt: set; could not kill session `{session}` (pid {pid}): {reason}")
    return False


def _kill_container(docker, session, name):
    # True when the container is killed; False when it was already gone, not said, since it ended
    # by itself; None when the kill failed or ran past its bound, said, and changing no exit code:
    # the halt file stands. A helper has no session, and its line names none.
    try:
        done = once.kill_container(docker, name)
    except OSError as exc:
        reason = exc.strerror or str(exc)
    else:
        if done.returncode == 0:
            of = f" of session `{session}`" if session is not None else ""
            print(f"halt: set; killed container `{name}`{of}")
            return True
        if "No such container" in done.stderr:
            return False
        lines = [line.strip() for line in done.stderr.splitlines() if line.strip()]
        reason = lines[-1] if lines else f"docker exited {done.returncode}"
    print(f"halt: set; could not kill container `{name}`: {reason}")
    return None


def _report(state, docker, home):
    # The run's issue gets what the halt found, so the person reads it on the phone. A run.json that
    # cannot be read is said so; the halt stands either way. A run that was boxed wrote its image
    # and secrets into run.json, and the report then reads the checkout in that image (C21.9).
    path = os.path.join(state, "run.json")
    if not os.path.exists(path):
        return
    try:
        with open(path, "rb") as f:
            record = json.loads(f.read())
    except (OSError, ValueError):
        record = None
    if not isinstance(record, dict) or not all(key in record for key in REPORT_KEYS):
        print(f"halt: no report: {path} cannot be read")
        return
    number = record["issue"]
    boxed = "container_image" in record and "container_secrets" in record
    if boxed:
        # The driver's own folder, where gh runs once boxed: the one holding run-steps.py.
        where = boxgit.held(
            shutil.which(docker) or docker,
            record["container_image"],
            record["container_secrets"],
            record["project"],
            home or os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            state=state,
        )
    else:
        where = contextlib.nullcontext()
    with where:
        gh = record["gh"]
        reason = issues.close(
            record["project"], gh, number, issues.report(record["project"], record), timeout=10
        )
    if reason is None:
        print(f"halt: reported on #{number}")
    else:
        print(f"halt: no report on #{number}: {reason}")


def clear(state):
    if os.path.exists(lock.path(state)):
        held = lock.read(state)
        if held is not None and lock.lives(*held):
            print(f"clear: pid {held[0]} still runs; halt again, or stop it by hand")
            return 1
        os.remove(lock.path(state))
    if os.path.exists(lock.guard(state)):
        os.remove(lock.guard(state))
    halt_file = os.path.join(state, "halt")
    if not os.path.exists(halt_file):
        print("clear: no halt is set")
        return 0
    os.remove(halt_file)
    switchlog.append(state, "clear")
    print("clear: the halt is removed; the driver is off")
    return 0


def lift(state, level):
    # run-steps.py raise; named lift, as raise is Python's. level is driver.json's: a raise line puts the
    # level in force back to it, and nothing is written when it is there already.
    n, _, reason = switchlog.in_force(state, level)
    if reason:
        print(f"cannot raise: the level cannot be read: {reason}", file=sys.stderr)
        return 2
    if level <= n:
        print(f"raise: the level is already {level}, driver.json's")
        return 1
    switchlog.append(state, "level", level=level, by="maintainer")
    print(f"level: raised to {level}, driver.json's")
    return 0


def off(project, gh):
    # Closing a run's issue is the switch (plan.md, "The switches"). Only the maintainer's issues
    # count, as open_issues reads them: a run someone else opened is not a switch.
    listed, reason = issues.open_issues(project, gh)
    if reason is not None:
        print(f"cannot read the project: {reason}", file=sys.stderr)
        return 2
    runs = [issue["number"] for issue in listed if issue["title"].startswith("Driver run")]
    if not runs:
        print("off: no run is going")
        return 0
    for number in runs:
        comment = f"off from the PC at {lock.now().strftime(lock.STAMP)}\n"
        reason = issues.close(project, gh, number, comment)
        if reason is not None:
            print(f"cannot read the project: {reason}", file=sys.stderr)
            return 2
        print(
            f"off: closed the run's issue #{number}; the current step finishes, nothing new starts"
        )
    return 0
