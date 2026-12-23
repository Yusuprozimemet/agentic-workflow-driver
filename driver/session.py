"""One `claude -p` session, from its process to its end line: started with its prompt on stdin, its
stdout read on a reader thread, the project's issues and the bot read every --poll seconds, and its
tree killed by a STOP or at --session-minutes. What its outcome means is read in driver/parks.py."""

import json
import os
import signal
import subprocess
import sys
import threading
import time

from driver import containers, hostgit, issues, lock, notify, runlog, status, stream
from driver.phone import bot_stop, halted_answer, write_halt


def stop_session(proc, args, project, number, record, stop_number, why=None, *, date=None):
    # The halt file is written first, so that every tool call the session makes is refused from here
    # on. The report is written before the kill and cannot keep it: a report that fails or hangs
    # still ends in the kill. On POSIX the kill is --once's own group, so this does not return.
    # why is the halt's reason when a STOP issue is not: "Telegram /stop", sent at date.
    if why is None:
        line = f"halt: the STOP issue #{stop_number} is open; the session is stopped"
        write_halt(args.state, f"STOP issue #{stop_number}", record.get("session"))
    else:
        line = f"halt: {why}; the session is stopped"
        write_halt(args.state, why, record.get("session"))
    print(line, flush=True)
    if record.get("session") is not None:
        # The end line before the report and the kill: on POSIX the kill ends the driver (N61). The
        # stopped session's cost is not known here. A failed write never skips the kill.
        try:
            runlog.end(args.state, record.get("session"), line, None, 0)
        except Exception as exc:  # noqa: BLE001 - the kill comes next whatever the write raised
            print(f"halt: no end line: {type(exc).__name__}", flush=True)
    try:
        # A session with no run's issue (the phase end's audit) has nothing to report on.
        if number is not None:
            reason = issues.close(
                project, args.gh, number, issues.report(project, record), timeout=10
            )
            if reason is None:
                print(f"halt: reported on #{number}", flush=True)
            else:
                print(f"halt: no report on #{number}: {reason}", flush=True)
    except Exception as exc:  # noqa: BLE001 - the kill comes next whatever the report raised
        print(f"halt: no report on #{number}: {type(exc).__name__}", flush=True)
    finally:
        # The mirror and the answer go before the kill, which on POSIX does not return.
        if why is not None:
            try:
                halted_answer(args, project, number, date)
            except Exception as exc:  # noqa: BLE001 - nothing the answer raises skips the kill
                print(f"halt: no answer in Telegram: {type(exc).__name__}", flush=True)
        else:
            notify.halted(args, stop_number)
        sys.stdout.flush()
        sys.stderr.flush()
        if record.get("container"):
            end_container(proc, args.docker, record["container"])
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, check=False
            )
            proc.wait()
            try:
                os.remove(os.path.join(args.state, "run.json"))
            except FileNotFoundError:
                # A STOP during the phase end's audit comes before any step wrote one.
                pass
        else:
            os.killpg(os.getpgid(0), signal.SIGKILL)


def refusal(entry):
    # The input is cut to 200 characters, so a long Write does not put a file into the log.
    if not isinstance(entry, dict):
        return {"tool": "unknown", "input": "{}"}
    tool = entry.get("tool_name")
    return {
        "tool": tool if isinstance(tool, str) else "unknown",
        "input": json.dumps(entry.get("tool_input", {}))[:200],
    }


def write_end(state, session, line, out):
    # The cost and the refusals are the session's own counts; a reply that is not JSON has neither.
    data = stream.result(out) or {}
    denials = data.get("permission_denials")
    refused = None
    if isinstance(denials, list) and denials:
        refused = [refusal(entry) for entry in denials]
    runlog.end(
        state,
        session,
        line,
        data.get("total_cost_usd"),
        len(denials) if isinstance(denials, list) else 0,
        refused=refused,
    )


# What run_session returns when the session ran past --session-minutes: its tree is killed, and the
# step parks on it (past_bound).
PAST = object()


def past_bound(args, session):
    # A session past its bound has no reply, so its end line carries no cost and no refusals.
    line = f"park: the session ran past {args.session_minutes:g} minutes (session `{session}`)"
    write_end(args.state, session, line, "")
    return line, 1


def descendants(pid):
    # The pids under pid, from one snapshot of the process table. The whole snapshot is read before
    # any kill, so a parent that dies first does not hide its children.
    table = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, check=False)
    children = {}
    for line in table.stdout.decode("utf-8", errors="replace").splitlines():
        fields = line.split()
        if len(fields) == 2:
            children.setdefault(int(fields[1]), []).append(int(fields[0]))
    found, todo = [], [pid]
    while todo:
        for child in children.get(todo.pop(), []):
            found.append(child)
            todo.append(child)
    return found


def kill_container(docker, name):
    # The container is killed by its name; the result says whether docker did it. The kill is
    # bounded at containers.KILL_SECONDS: past it, code None and the stderr says so.
    return containers.kill(docker, name)


def end_container(proc, docker, name):
    # Killing the docker client leaves the container running, so the container is killed first: the
    # client then ends by itself. A docker that cannot run is left to the tree kill that follows.
    try:
        kill_container(docker, name)
        proc.wait(timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        pass


def kill_session(proc, docker=None, name=None, reader=None):
    # Kills the session's tree. Not killpg: the session stays in the driver's own process group so
    # that `halt` still kills it (Day 3, "The tree"), and killing that group here would kill the
    # driver before it can park.
    if name is not None:
        end_container(proc, docker, name)
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, check=False
        )
    else:
        for pid in [proc.pid, *descendants(proc.pid)]:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    # A process that escaped the kill and still holds the output pipe must not hang the driver.
    if reader is not None:
        reader.join(10)
    else:
        try:
            proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            pass


def read_stdout(proc, lines, state, session):
    # The only reader of the session's stdout, on its own thread: each line is kept for the outcome and
    # named in the events file. A line the events file cannot take is read on all the same, so that
    # the pipe is always drained.
    for line in iter(proc.stdout.readline, b""):
        lines.append(line)
        try:
            stream.append(state, session, line)
        except OSError:
            pass


def quiet_for(state, session, begun):
    # The seconds from the session's newest event, or from its start when it has none, to now. When neither
    # time reads, the session is not quiet: 0 seconds, so no stale comment.
    now = lock.now()
    for stamp in (stream.last_event(state, session), begun):
        try:
            return (now - lock.stamp_time(stamp)).total_seconds()
        except (TypeError, ValueError):
            pass
    return 0


def run_session(command, prompt, args, project, number, record):
    # Returns (stdout, return code), PAST when the session ran past --session-minutes, or None when a
    # STOP issue stopped the session. The reader thread takes the session's stdout line by line, and
    # the prompt goes on stdin once, after the reader has started. Each --poll seconds the project's
    # issues are read while the session runs, and the bound is checked at each poll.
    proc = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        cwd=os.path.realpath(project),
        env=hostgit.session_env(),
    )
    runlog.pid(
        args.state,
        record["session"],
        proc.pid,
        lock.now().strftime(lock.STAMP),
        container=record.get("container"),
    )
    lines = []
    reader = threading.Thread(
        target=read_stdout, args=(proc, lines, args.state, record["session"]), daemon=True
    )
    reader.start()
    begun = stream.started(args.state, record["session"])
    stream.beat(args.state, record["session"], record.get("step"), begun)
    deadline = time.monotonic() + args.session_minutes * 60
    try:
        proc.stdin.write(prompt.encode("utf-8"))
        proc.stdin.close()
    except OSError:
        # A session that has already exited has closed its input: there is no prompt to send it.
        pass
    while True:
        # The wait ends at the next poll or at the bound, whichever comes first.
        timeout = min(args.poll, max(0, deadline - time.monotonic()))
        reader.join(timeout)
        if not reader.is_alive():
            # The reader ends with the session's stdout, so what is awaited next is the session's exit.
            try:
                proc.wait(timeout=timeout)
                # The reader has read to the end: its pipe is closed here, not left to the collector,
                # whose ResourceWarning reached stderr in some runs and not others.
                proc.stdout.close()
                return b"".join(lines), proc.returncode
            except subprocess.TimeoutExpired:
                pass
        if time.monotonic() >= deadline:
            kill_session(proc, args.docker, record.get("container"), reader)
            return PAST
        stream.beat(args.state, record["session"], record.get("step"), begun)
        # Before the bot and the issues are read, so that a poll whose issue read fails still counts.
        notify.still(args)
        # The bot first: a /stop and a STOP issue at one poll halt once, naming Telegram, and a /stop
        # acts even when the issues cannot be read.
        date = bot_stop(args, project, number)
        if date is not None:
            stop_session(proc, args, project, number, record, None, "Telegram /stop", date=date)
            return None
        open_list, reason = issues.open_issues(project, args.gh)
        if reason:
            # A read that fails is skipped; the next poll reads again.
            continue
        stops = sorted(issue["number"] for issue in open_list if issue["title"].startswith("STOP"))
        if stops:
            stop_session(proc, args, project, number, record, stops[0])
            return None
        if number is None:
            # The phase end's audit has no run's issue: no heartbeat and no stale comment to post.
            continue
        # The heartbeat and the stale check are made at a poll that read the issues, so a session that ends
        # before its first poll leaves no comment on the run's issue. The comment's id and stale flag are read
        # from the session's file at each poll, and kept there only when one of them changed.
        body = issues.heartbeat_body(
            record.get("step"), record["session"], status.live_lines(args.state, record["session"])
        )
        comment_id, stale = stream.comment_state(args.state, record["session"])
        new_id = issues.heartbeat(project, args.gh, number, comment_id, body)
        minutes = getattr(args, "stale_minutes", 10)
        now_stale = stale or (
            quiet_for(args.state, record["session"], begun) >= minutes * 60
            and issues.stale_comment(project, args.gh, number, record["session"], minutes)
        )
        if (new_id, now_stale) != (comment_id, stale):
            stream.keep_comment(args.state, record["session"], new_id, now_stale)
