"""--once does one step's checks in order, and the first that applies ends the run: the halt file,
the config, the driver's own repository (the project is the driver's folder, or both share an origin
URL), the lock, the driver's folder left clean, the kit and the CLI (preflight), the project's
issues (the STOP switch), the run log, the parks, the decision, the evidence run, then the
step's failures. Steps 10 and 11 open the run's issue, write `run.json`, the settings and the run
log's start line, then start one `claude -p` session, its prompt on stdin. Step 12 reads the
session's outcome from its stdout, writes the run log's end line, and checks the driver's
repository again: a change or a moved HEAD sets the halt file, because the session ran with the
driver's own files in reach. Then the run's issue is closed with the outcome as its comment, and
`run.json` removed. Every park it prints is also an open issue (Day 5), so that the maintainer can
close it to let the driver go on. While the session runs, --once reads the project's issues every
--poll seconds: an open STOP issue halts the driver, reports on the run's issue and kills the session
(Day 5, "The phone's STOP during a session"). A session that runs past --session-minutes has its tree
killed, and the step parks with a park line. A session whose transcript's last assistant record is
the usage limit waits for the reset and is resumed once, or parks when the reset is more than
--limit-hours away (Day 9). A halt file found when a session returns, its own or a resumed one,
ends the step with a halt line before its outcome is read, and with no end line. The session's
stdout is read line by line on a reader thread, and each line's time and kind are appended to
`<state>/sessions/<session>.events.jsonl`."""

import contextlib
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
from collections import namedtuple
from pathlib import Path

from driver import (
    box,
    boxgit,
    containers,
    github,
    hostgit,
    issues,
    livecheck,
    lock,
    notify,
    runlog,
    status,
    stream,
    switchlog,
    telegram,
    tree,
)
from driver import home as driver_home
from driver import settings as driver_settings
from driver.config import load as load_config
from driver.decide import _is_branch_of, decide
from driver.preflight import box_line, cli_lines, image_claude, kit_lines, token_line
from driver.steps import classify


def refuse(lines):  # exit-2 lines go to stderr, as the preflight's do
    for line in lines:
        print(line, file=sys.stderr)
    return 2


def outcome(out, returncode, session, project, gh, sentence, since=None, record=None):
    # Returns (line, code): the first rule that applies to the session's stdout, as the spec's table.
    # since is the session's start line's at: a pull request of the step merged at or after it is the
    # session's, and record, when given, keeps its number as "merged", so that no check is waited on.
    data = stream.result(out)
    if data is None:
        return (
            f"park: the session ended without a result (exit {returncode}; session `{session}`)",
            1,
        )
    if data.get("is_error") is True:
        subtype = data.get("subtype") or "unknown"
        return f"park: the session ended in an error: `{subtype}` (session `{session}`)", 1
    result = data.get("result")
    if isinstance(result, str):
        # On "\n" only, as stream.result: a PARK line may hold U+2028, which splitlines cuts at.
        lines = [line.strip() for line in result.split("\n") if line.strip()]
        # A PARK line ends the session's reply; it wins over a pull request the session opened.
        if lines and lines[-1].startswith("PARK:"):
            rest = lines[-1][len("PARK:") :].strip()
            return f"park: the session parked: {rest} (session `{session}`)", 1
    prs, reason = github.step_prs(project, gh, sentence, since)
    if reason:
        return reason, 2
    if len(prs) == 1 and prs[0].get("mergedAt") and record is not None:
        record["merged"] = prs[0]["number"]
    if len(prs) == 1:
        return f"opened: #{prs[0]['number']} from `{prs[0]['headRefName']}`", 0
    if not prs:
        return (
            f"park: the session ended with no pull request and no PARK line (session `{session}`)",
            1,
        )
    numbers = ", ".join(f"#{pr['number']}" for pr in prs)
    return f"park: the step has more than one pull request: {numbers}", 1


def park_issue(
    project,
    gh,
    state,
    line,
    sentence,
    session,
    open_list,
    pr=None,
    head=None,
    report=None,
    *,
    telegram=None,
    branch=None,
):
    # Every park --once prints is an issue (Day 5): the maintainer closes it to let the driver go on.
    # A park before a session names none, and loop.py's between-steps record the string "none":
    # both fall back to the newest session the log has for the step. branch, when given, is a
    # branch a stop left with nothing of its own (N61): the issue and the message name the command
    # that removes it, which the driver never runs (rule 7).
    runlog.park(state, sentence, line, pr, head)
    if session in (None, "none"):
        prefix = classify(sentence).prefix
        session = runlog.last_session(state, prefix) if prefix else None
    body = issues.park_body(project, line, sentence, session)
    if report:
        # The phase end's audit report goes below the park's own text.
        body = body.rstrip("\n") + "\n\n" + report
    number, reason = issues.park(project, gh, line, body, open_list)
    if reason:
        print(f"cannot open the park's issue: {reason}", file=sys.stderr)
    command = f"git switch main; git branch -d {branch}" if branch else None
    if number is not None and command:
        text = (
            f"The branch {branch} holds no commit of its own and the tree is clean. To remove it, at "
            f"the PC, in the project's folder:\n\n    {command}"
        )
        # A comment that fails leaves the park as it is.
        try:
            code = issues._comment(project, gh, number, text, timeout=10)
            failed = None
            if code is None:
                failed = "gh issue comment timed out"
            elif code != 0:
                failed = f"gh issue comment exited {code}"
        except Exception as exc:  # noqa: BLE001 - a failed comment never stops the park
            failed = type(exc).__name__
        if failed:
            print(f"cannot comment on the park's issue: {failed}", file=sys.stderr)
    if number is not None and telegram is not None:
        # telegram is the bot's conf here and hides the module, so ask is imported by its name.
        from driver.telegram import ask

        # The park's line and its two buttons; a failed send leaves the park as it is (D24.22).
        text = f"{line}\n#{number}" + (f"\nat the PC first: {command}" if command else "")
        try:
            reason = ask(telegram, text, number)
        except Exception as exc:  # noqa: BLE001 - a park message that fails never stops the park
            reason = type(exc).__name__
        if reason:
            print(f"telegram: no park message: {reason}", flush=True)
    return number


def write_halt(state, why, session=None):
    # Written as bytes, as the rest of the state is; the next --once refuses with this file.
    with open(os.path.join(state, "halt"), "wb") as halt:
        halt.write(f"halted at {lock.now().strftime(lock.STAMP)}: {why}".encode())
    # The switch log names the session a halt stopped, so that the count does not call it a crash.
    switchlog.append(state, "halt", why=why, session=session)


def bot_stop(args, project, number, *, record=None):
    # The date of the first /stop the maintainer's bot holds, or None. Without a bot, or without the
    # run's start, nothing is read. A failed read is skipped, as a failed read of the issues is: the
    # next poll reads again. Commands and presses come in update_id order, each answered as it comes:
    # a command sent before the run started is answered that it was dropped and does nothing more,
    # and what follows the /stop is dropped unanswered, its offset already written. Another chat's
    # command never reaches here. Nothing an answer, a mirror or a close does raises into the poll.
    conf = getattr(args, "telegram", None)
    if conf is None:
        return None
    started = getattr(args, "started", None)
    if started is None:
        return None
    # Read from any date, so that a command older than the run can be answered (D24.25).
    items, reason = telegram.read_each(args.state, conf, None)
    if reason:
        return None
    for kind, item in items:
        try:
            pieces = None
            if kind == "button":
                action, pressed_number, query_id = item
                word = f"{action}:{pressed_number}"
                text = press_answer(args, project, action, pressed_number)
                # The press's answer only stops the phone's spinner and is refused once the press
                # is old, so the message below is the answer that counts (D24.23).
                refused = telegram.pressed(conf, query_id, text)
                if refused:
                    print(f"telegram: no press answer: {refused}", flush=True)
            else:
                word, date, rest = item
                if date < started:
                    text = "dropped: sent before this run started"
                elif word == "/stop":
                    # Its switch-log line comes after the halt's, from halted_answer.
                    return date
                else:
                    text = command_answer(args, project, number, word, date, rest, record=record)
                    if word == "/status" and rest == "all":
                        pieces = telegram.parts(text)
            if pieces is None:
                failed = telegram.answer(conf, text)
            else:
                reasons = [telegram.answer(conf, piece) for piece in pieces]
                failed = next((reason for reason in reasons if reason is not None), None)
            # The command's word only: a /note's text stays on the run's issue.
            switchlog.append(args.state, "telegram", command=word, outcome=text.split("\n")[0])
        except Exception as exc:  # noqa: BLE001 - an answer that fails never stops the run
            failed = type(exc).__name__
        if failed:
            print(f"telegram: no answer: {failed}", flush=True)
    return None


def command_answer(args, project, number, word, date, rest, *, record=None):
    # The answer to one of the maintainer's commands while a run goes; a /status, /note, /on or
    # /merge is mirrored on the run's issue `number` first (None: no mirror), so that GitHub stays the
    # record. record is the merge wait's, read by /merge; a session passes none.
    if word == "/status":
        level = getattr(args, "status_level", 1)
        lines, _, _, _ = status.report_lines(project, args.gh, args.state, level=level)
        # A phone shows the header and the last steps; /status all sends every line (N62).
        if rest == "all":
            note = mirror(args, project, number, date, "/status all", "answered")
        else:
            lines = status.short(lines)
            note = mirror(args, project, number, date, "/status", "answered")
        return "\n".join(lines) + note
    if word == "/note":
        if rest == "":
            return "/note takes a text"
        if number is None:
            return "no run's issue to note on"
        note = mirror(args, project, number, date, "/note", rest)
        return f"noted on #{number}" if note == "" else "not noted:" + note
    if word == "/on":
        note = mirror(args, project, number, date, "/on", "a run is going")
        going = "a run is going" if number is None else f"a run is going: #{number}"
        return going + note
    if word == "/merge" and rest == "":
        return merge_answer(args, project, number, date, record)
    if word in ("/quiet", "/watch"):
        text = notify.quiet(args.state) if word == "/quiet" else notify.watch(args.state)
        return text + mirror(args, project, number, date, word, word[1:])
    return "this driver takes /status, /stop, /note, /merge and /on"


def merge_answer(args, project, number, date, record):
    # The answer to a /merge: the waited pull request merged at the head its checks went green on,
    # when the merge wait's record holds one (loop.wait_merge sets it) and its head has not moved.
    # A failed merge keeps the wait, so a later /merge can try again; it is not mirrored.
    waited = (record or {}).get("waited")
    if waited is None:
        text = "no pull request waits for your merge"
        return text + mirror(args, project, number, date, "/merge", text)
    pr, head, now = waited
    if now != head:
        text = f"not merged: #{pr} moved after its checks went green"
        return text + mirror(args, project, number, date, "/merge", text)
    reason = github.merge(project, args.gh, pr, head)
    if reason:
        return f"not merged: {reason}"
    # The wait's next read sees MERGED and writes it as the maintainer's; a second /merge in the
    # same read finds nothing waited.
    record.pop("waited")
    record["telegram_merge"] = pr
    text = f"merged #{pr} at {head[:7]}"
    return text + mirror(args, project, number, date, "/merge", text)


def press_answer(args, project, action, number):
    # The answer to a press of a park's button: the issue closed when it is an open park, else
    # nothing touched. open_issues lists only the maintainer's issues. A press has no date, so the
    # closing comment's stamp is the time of the close.
    open_list, reason = issues.open_issues(project, args.gh)
    if reason:
        return f"#{number} not closed: {reason}"
    if not any(i["number"] == number and "parked" in i["labels"] for i in open_list):
        return f"#{number} is not an open park"
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    reason = issues.close(project, args.gh, number, f"closed from Telegram at {stamp}", timeout=10)
    if reason:
        return f"#{number} not closed: {reason}"
    if action == "on":
        return f"closed #{number}; a run is going, so nothing more starts"
    return f"closed #{number}"


def mirror(args, project, number, date, command="/stop", outcome="halted"):
    # The command on the run's issue, so that GitHub stays the record. Returns the note the answer
    # ends with: "" once mirrored, else why not. It raises nothing: the halt is written already.
    if number is None:
        return " (no run's issue to mirror on)"
    sent = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(date))
    body = f"Telegram `{command}` from the maintainer, sent {sent}: {outcome}"
    try:
        code = issues._comment(project, args.gh, number, body, timeout=10)
    except Exception as exc:  # noqa: BLE001 - a failed mirror is a note, never a raise
        return f" (no mirror on #{number}: {type(exc).__name__})"
    if code is None:
        return f" (no mirror on #{number}: timed out)"
    if code != 0:
        return f" (no mirror on #{number}: exit {code})"
    return ""


def halted_answer(args, project, number, date):
    # The mirror first, so that the answer can say whether it was made.
    note = mirror(args, project, number, date)
    text = "halted: Telegram /stop" + note
    reason = telegram.answer(args.telegram, text)
    if reason:
        print(f"halt: no answer in Telegram: {reason}", flush=True)
    # Every caller has written the halt file and its switch-log line first, so the /stop's line
    # follows the halt's; it is written whether the answer was sent or not.
    switchlog.append(args.state, "telegram", command="/stop", outcome=text.split("\n")[0])


def first_stop(args, project):
    # A /stop waiting before a session when there is no run's issue yet (an `on`'s first step,
    # --once's step): the halt file is written and the /stop answered with no mirror. Returns the
    # line the run ends with, or None. The halt file and the STOP issues stay ready()'s.
    if os.path.exists(os.path.join(args.state, "halt")):
        return None  # ready() refuses it, with its own line and exit 2
    date = bot_stop(args, project, None)
    if date is None:
        return None
    write_halt(args.state, "Telegram /stop")
    halted_answer(args, project, None, date)
    return "halt: Telegram /stop; nothing more starts"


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

# The prompt of the session that is resumed once the usage limit has reset: the step's own prompt
# is not sent again, the resumed session has it already.
LIMIT_PROMPT = (
    "The usage limit has reset. Carry on with this step as before, open its one pull request, "
    "and stop.\n"
)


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


# kind is "start", "running" (a live session), "wait", "park" or "end"; ready() says which, and why.
# drift is the one ready() decided from when it read the kit again after the tree moved, else None.
Ready = namedtuple("Ready", "kind line code sentence open_list drift branch", defaults=(None, None))


def say(line, code):
    # Exit-2 lines go to stderr, as refuse() sends them; the rest go to stdout.
    print(line, file=sys.stderr if code == 2 else sys.stdout, flush=True)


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


def halted_line(halt):
    return f"cannot start: halted: `{halt}` exists; run-steps.py clear removes it"


def remote_url(folder):
    # The origin's URL, or None. With no origin, git ls-remote --get-url prints the word "origin"
    # back, so that word is no URL: two folders with no origin are not one repository.
    try:
        done = subprocess.run(
            ["git", "ls-remote", "--get-url", "origin"],
            cwd=folder,
            capture_output=True,
            check=False,
        )
    except OSError:
        return None
    if done.returncode != 0:
        return None
    return url_of(done.stdout.decode("utf-8", errors="replace"))


# scheme://[user@]host[:port]/path, any scheme but file; and, with no ://, the scp form
# [user@]host:path, its host two characters or more with no /, so a drive path C:/x stays a path.
SCHEME_URL_RE = re.compile(
    r"(?!file://)[A-Za-z][\w+.-]*://(?:[^@/]*@)?(?P<host>[^/:@]+)(?::\d*)?(?P<path>/.*)"
)
SCP_URL_RE = re.compile(r"(?![A-Za-z][\w+.-]*://)(?:[^@/:]+@)?(?P<host>[^/:@]{2,}):(?P<path>.+)")


def url_of(text):
    # The URL git printed, or None: a read that failed, nothing, or the word "origin" is no URL.
    # A remote URL is host/path: scheme, user and port dropped, .git and / trimmed, case folded.
    text = (text or "").strip()
    if text in ("", "origin"):
        return None
    # The scheme form first: the scp form would read "https" as the host of an https URL.
    match = SCHEME_URL_RE.fullmatch(text) or SCP_URL_RE.fullmatch(text)
    if match is None:
        return text
    host = match["host"].lower()
    rest = match["path"].removesuffix("/").removesuffix(".git").removesuffix("/").removeprefix("/")
    if host == "github.com":
        rest = rest.lower()
    return f"{host}/{rest}"


def own_repository(home, project):
    # True when the project is the driver's own folder, or when both folders share an origin URL.
    # The project's origin is read where its git runs, in the box when the driver is boxed; the
    # driver's own folder is no session's, so its origin is read on the host.
    if os.path.normcase(str(Path(project).resolve())) == os.path.normcase(
        str(Path(home).resolve())
    ):
        return True
    url = url_of(boxgit.read(project, "ls-remote", "--get-url", "origin"))
    return url is not None and url == remote_url(home)


def run(args, home, read_facts, body=None):
    # read_facts is passed in from run-steps.py, so the dry run's own function is used unchanged.
    if hasattr(os, "setpgid"):
        # So that halt kills the session with it (Day 3, "The tree"). This fails only when the
        # process already leads a session, and then the group is already its own.
        try:
            os.setpgid(0, 0)
        except OSError:
            pass
    halt = os.path.join(args.state, "halt")
    if os.path.exists(halt):
        return refuse([halted_line(halt)])
    config, lines = load_config(args.config)
    if lines:
        return refuse(lines)
    args.stale_minutes = config.get("stale_minutes", 10)
    args.status_level = config.get("level", 1)
    # The config is read even when --project is given: later tracks need its budget_usd.
    project = args.project if args.project is not None else config["project"]
    # The bot's file is checked before the lock and before any docker, so a refused start takes no
    # lock and runs nothing. The folders are those a session's container mounts (driver/box.py),
    # checked with or without container_image: N54 names the folder, not the run's kind.
    args.telegram = None
    if "telegram" in config:
        conf, line = bot(config, project, args.state, home)
        if line:
            return refuse([line])
        args.telegram = conf
    # With the container keys every git command on the checkout runs in the session's image from
    # here until the run returns, so no hook or key a session planted runs on the host (C21.1).
    if "container_image" in config:
        where = boxgit.held(
            shutil.which(args.docker) or args.docker,
            config["container_image"],
            config["container_secrets"],
            project,
            home,
            state=args.state,
        )
    else:
        where = contextlib.nullcontext()
    with where:
        return locked(args, home, project, read_facts, config, body)


def bot(config, project, state, home):
    # (conf, None), or (None, the line that refuses): the bot's file loaded, and refused where a
    # session's container could read it. run-steps.py listen checks it the same way.
    conf, line = telegram.load(config["telegram"])
    if line:
        return None, line
    line = telegram.where(
        config["telegram"],
        config.get("container_secrets"),
        [project, state, os.path.join(home, "driver")],
    )
    if line:
        return None, line
    return conf, None


def locked(args, home, project, read_facts, config, body):
    # The driver's own repository, then the lock, held while the checks and the body run.
    # Before the lock, so that a refused start takes none and leaves no state folder behind.
    if own_repository(home, project):
        return refuse([f"cannot start: `{project}` is the driver's own repository"])
    refusal = lock.take(args.state)
    if refusal:
        return refuse([refusal])
    try:
        # The lock's stamp is whole UTC seconds, as Telegram's date, and both --once and on write it.
        held = lock.read(args.state)
        args.started = int(lock.stamp_time(held[1]).timestamp()) if held else None
        old = lock.took_over(args.state)
        if old is not None:
            print(f"lock: taken over from pid {old}, which is gone", flush=True)
        # An earlier run's record goes, so that a halt before this run's session reads none.
        try:
            os.remove(os.path.join(args.state, "run.json"))
        except FileNotFoundError:
            pass
        # `on` passes its own body, which runs the same checks and then the steps (driver/loop.py).
        return (body or checked)(args, home, project, read_facts, config)
    finally:
        lock.release(args.state)


def settle(args, project):
    # Each pull request the log names and has not settled is asked once, so that its merged or
    # closed line is written at this start, before the run's own steps. A reason means GitHub
    # could not say, and nothing is written for it.
    for number, parked in runlog.unsettled(args.state):
        state, _, _, _, reason, head = github.pr_state(project, args.gh, number)
        if reason:
            return reason
        if state == "MERGED":
            changed = None if head is None or parked is None else head != parked
            runlog.merged(args.state, number, head, changed)
        elif state == "CLOSED":
            runlog.closed(args.state, number)
    return None


def checked(args, home, project, read_facts, config):
    started, reason = driver_home.check(home)
    if reason:
        return refuse([f"cannot start: {reason}"])
    drift, code = preflight(args, project, config)
    if drift is None:
        return code
    reason = settle(args, project)
    if reason:
        return refuse([f"cannot read the project: {reason}"])
    step = ready(args, project, read_facts, drift, "container_image" in config)
    phase_end = step.kind == "park" and step.line.startswith("park: the end of Phase ")
    if step.kind == "start" or phase_end:
        # The bot once before a session starts (C25.7); a ready() that ends or parks otherwise keeps
        # its own line and code.
        line = first_stop(args, project)
        if line:
            say(line, 1)
            return 1
    if phase_end:
        # Imported here: driver.audit imports this module.
        from driver import audit

        done = audit.run(args, home, project, config, {"step": step.sentence}, step.line)
        if done is None:
            # The STOP issue stopped the audit; the halt file says why.
            return 1
        line, code, report, session = done
        kind = "park" if line.startswith("park:") else "end"
        step = step._replace(line=line, code=code, kind=kind)
        return stopped(args, project, step, report, session)
    if step.kind != "start":
        return stopped(args, project, step)
    session, line = reached(args, home, project, config)
    if line:
        return refuse([line])
    record, command, prompt, reason = begin(args, home, project, config, step, session)
    if reason:
        return refuse([f"cannot read the project: {reason}"])
    done = one_session(command, prompt, args, project, record)
    if done is None:
        # The STOP issue stopped the session: no outcome, no park and no close; the halt file says why.
        return 1
    line, code = done
    opened = re.match(r"opened: #(\d+)", line) if code == 0 else None
    if opened:
        notify.tell(args, f"opened: #{opened.group(1)}\nnothing to send yet")
    return finish(args, home, project, started, record, line, code, step.open_list)


def container_running(docker, name):
    # True when docker says the container runs. A docker that cannot run says it does not, so the
    # rows below decide as they do without a container.
    try:
        done = subprocess.run(
            [docker, "inspect", "--format", "{{.State.Running}}", name],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return False
    return done.stdout.strip() == "true"


def lone_branch(project, line, step, facts):
    # The branch a stop left (N61), when decide parked on it: a branch of the step, local only, with
    # no commit of its own. None in any other case. The tree is clean here: decide parks on a dirty
    # tree first. The read runs only when the line names such a branch.
    for head in ("park: the project is on ", "park: a branch of this step exists: "):
        if line.startswith(head):
            name = line[len(head) :].removesuffix(", not on main")
            break
    else:
        return None
    if step.kind != "step" or not _is_branch_of(step, name):
        return None
    if name not in facts.branches or name in facts.remote_branches:
        return None
    if (
        tree._run(boxgit.prefix(project), project, ["merge-base", "--is-ancestor", name, "main"])
        != 0
    ):
        return None
    return name


def ready(args, project, read_facts, drift, boxed=False):
    # The step --once would reach, as a Ready. Nothing is printed and no park issue is opened here:
    # stopped() and finish() do both, so that `on` ends its run through the same lines.
    halt = os.path.join(args.state, "halt")
    if os.path.exists(halt):
        return Ready("end", halted_line(halt), 2, None, [])
    open_list, reason = issues.open_issues(project, args.gh)
    if reason:
        return Ready("end", f"cannot read the project: {reason}", 2, None, [])
    # The lowest-numbered STOP issue; only the maintainer's own, as open_issues reads them.
    stops = [issue for issue in open_list if issue["title"].startswith("STOP")]
    if stops:
        number = stops[0]["number"]
        write_halt(args.state, f"STOP issue #{number}")
        text = f"cannot start: halted: the STOP issue #{number} is open;"
        return Ready("end", f"{text} close it, then run-steps.py clear", 2, None, open_list)
    # A live session is waited on, and the rows below are not read until it ends.
    live, pid, reason = runlog.live_session(args.state)
    if live:
        line = f"wait: session `{live}` is still running (pid {pid})"
        return Ready("running", line, 0, None, open_list)
    # A session in a container may outlive its docker client, so a gone pid does not end the wait
    # while docker says the container runs.
    if boxed:
        session, name = runlog.live_container(args.state)
        if name and container_running(args.docker, name):
            line = f"wait: session `{session}` is still running (container `{name}`)"
            return Ready("running", line, 0, None, open_list)
    # A start that took over a lock with no log has nothing to say what the last driver left.
    old = lock.took_over(args.state)
    if old is not None and not os.path.exists(runlog.path(args.state)):
        line = f"park: the run log is missing, and a lock shows a driver ran (pid {old})"
        return Ready("park", line, 1, drift["now"]["next_step"], open_list)
    # A torn log parks here, unless its own park is open: that one waits at row 3, with no comment.
    parks = [issue for issue in open_list if "parked" in issue["labels"]]
    if reason and f"park: {reason}" not in [issue["title"] for issue in parks]:
        return Ready("park", f"park: {reason}", 1, drift["now"]["next_step"], open_list)
    parked = [f"#{issue['number']}" for issue in parks]
    if parked:
        return Ready("end", f"wait: parked {', '.join(parked)}", 0, None, open_list)
    facts = read_facts(project)
    # Read before decide, so that every park below can name the step it parked on.
    sentence = drift["now"]["next_step"]

    # The drift read again after the tree moved, which every Ready below carries; None with no read.
    fresh = None

    def parked_on(line):
        return Ready("park", line, 1, sentence, open_list, fresh)

    def own(drift):
        # Row 4: only the maintainer's own pull requests hold the step, and while one is open the
        # tree is not touched. No open pull request, no read. Returns (drift, None), or (None, a
        # Ready that ends the run).
        if drift["now"]["open_prs"]:
            numbers, line = github.mine(project, args.gh)
            if line:
                return None, Ready("end", line, 2, sentence, open_list)
            kept = [pr for pr in drift["now"]["open_prs"] if pr["number"] in numbers]
            drift = {**drift, "now": {**drift["now"], "open_prs": kept}}
        return drift, None

    drift, ended = own(drift)
    if ended:
        return ended
    if not drift["now"]["open_prs"]:
        moved, line = tree.to_main(project, facts, classify(sentence))
        if line:
            return parked_on(line)
        if moved:
            # The facts first, as before: the kit's read takes minutes in the box, and a merge that
            # lands meanwhile must not make decide() park on facts read after it.
            before, facts = facts, read_facts(project)
            # to_main also says moved when it only fetched, on a step's branch not merged: then
            # nothing moved, decide() parks, and the kit is not read again.
            if (facts.branch, facts.main) != (before.branch, before.main):
                # The step is main's, as it stands after the move: its spec is read again.
                lines, drift = kit_lines(project)
                if lines:
                    return Ready("end", "\n".join(lines), 2, sentence, open_list)
                sentence = drift["now"]["next_step"]
                drift, ended = own(drift)
                if ended:
                    return ended
                fresh = drift
    action = decide(drift, facts)
    # A phase's end is answered by a closed parked issue of its exact title (decide's `answered`), or
    # by a chain record of level 3: a phase end chained once runs no second audit.
    answered = None
    if action.kind == "park" and action.line.startswith("park: the end of Phase "):
        answered, reason = issues.closed_parks(project, args.gh)
        if reason:
            return Ready("end", f"cannot read the project: {reason}", 2, sentence, open_list)
        answered = answered | runlog.chained(args.state)
        action = decide(drift, facts, answered)
    if action.kind != "start":
        if action.kind == "park":
            branch = lone_branch(project, action.line, classify(sentence), facts)
            return Ready("park", action.line, 1, sentence, open_list, fresh, branch)
        return Ready("wait", action.line, 0, sentence, open_list, fresh)
    line = github.evidence_line(project, args.gh, facts.origin_main)
    if line:
        if line.startswith("park:"):
            return parked_on(line)
        return Ready("end", line, 2, sentence, open_list)
    prefix = classify(sentence).prefix
    session, reason = runlog.open_session(args.state, prefix)
    if reason:
        return parked_on(f"park: {reason}")
    failed, reason = runlog.failures(args.state, prefix)
    if reason:
        return parked_on(f"park: {reason}")
    # A crash's session and a step that failed twice park until a closed park of the same title.
    lines = []
    if session:
        lines.append(f"park: the run log names session `{session}` for this step, with no end")
    if len(failed) >= 2:
        lines.append(f"park: the step failed twice: sessions `{failed[-2]}` and `{failed[-1]}`")
    if lines and answered is None:
        answered, reason = issues.closed_parks(project, args.gh)
        if reason:
            return Ready("end", f"cannot read the project: {reason}", 2, sentence, open_list)
    for line in lines:
        if line not in answered:
            return parked_on(line)
    return Ready("start", None, 0, sentence, open_list, fresh)


def stopped(args, project, step, report=None, session=None):
    # A step that starts no session ends here: its line, and a park's issue, as Day 5's. A phase
    # end's audit passes its report and session.
    say(step.line, step.code)
    number = None
    if step.kind == "park":
        number = park_issue(
            project,
            args.gh,
            args.state,
            step.line,
            step.sentence,
            session,
            step.open_list,
            report=report,
            telegram=getattr(args, "telegram", None),
            branch=step.branch,
        )
    date = getattr(args, "telegram_on", None)
    if date is not None:
        # A run the listener started for an /on that ends before any session: the /on goes on the
        # park it opened, or on the first park it waits on (gh lists the newest first).
        if number is None and step.line.startswith("wait: parked #"):
            number = int(step.line[len("wait: parked #") :].split(",")[0])
        note = mirror(args, project, number, date, "/on", "started")
        args.telegram_on = None
        if note:
            print(f"telegram: /on{note}", flush=True)
    return step.code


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


def transcripts(args, record):
    # The folder the session's CLI keeps its transcript in, when the session runs in a container:
    # the container's config folder is <state>/claude. None reads the PC's own folder.
    if record.get("container"):
        return os.path.join(args.state, "claude")
    return None


def limit_reset(session, folder=None):
    # The resetsAt of the session's transcript when its last assistant record is the usage limit,
    # else None. The CLI writes the transcript, one JSON object per line, under its config folder.
    config = folder
    if config is None:
        config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(
            os.path.expanduser("~"), ".claude"
        )
    pattern = os.path.join(glob.escape(config), "projects", "*", f"{session}.jsonl")
    for path in glob.glob(pattern):
        try:
            with open(path, "rb") as transcript:
                text = transcript.read().decode("utf-8", errors="replace")
        except OSError:
            return None
        # Split on newlines only: a line separator inside a JSON string is not the end of a record.
        last = None
        for line in text.split("\n"):
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict) and record.get("type") == "assistant":
                last = record
        if last is None or last.get("apiError") != "usage_limit_reached":
            continue
        params = last.get("apiErrorParams")
        info = params.get("rate_limit_info") if isinstance(params, dict) else None
        reset = info.get("resetsAt") if isinstance(info, dict) else None
        if isinstance(reset, bool) or not isinstance(reset, (int, float)):
            return None
        return reset
    return None


def wait_limit(args, reset, session, project=None, number=None):
    # Sleeps a poll at a time until the reset and one more poll. After each sleep it reads the halt
    # file, then, given the project, the bot and the STOP issues, in read_switches' order; number is
    # the run's issue the /stop is mirrored on. Returns the halt's line when one is found during the
    # wait, None when the wait ran out. A failed read of the issues goes on: the next poll reads again.
    halt = os.path.join(args.state, "halt")
    while True:
        remaining = reset + args.poll - time.time()
        if remaining <= 0:
            return None
        time.sleep(min(args.poll, remaining))
        if os.path.exists(halt):
            return (
                "halt: the halt file was set during the wait for the usage limit "
                f"(session `{session}`)"
            )
        if project is not None:
            date = bot_stop(args, project, number)
            if date is not None:
                write_halt(args.state, "Telegram /stop", session)
                halted_answer(args, project, number, date)
                return (
                    "halt: Telegram /stop during the wait for the usage limit "
                    f"(session `{session}`)"
                )
            open_list, reason = issues.open_issues(project, args.gh)
            stops = [] if reason else [i for i in open_list if i["title"].startswith("STOP")]
            if stops:
                stop = min(i["number"] for i in stops)
                write_halt(args.state, f"STOP issue #{stop}", session)
                notify.halted(args, stop)
                return (
                    f"halt: the STOP issue #{stop} is open during the wait for the usage limit "
                    f"(session `{session}`)"
                )
        notify.still(args)


def halted_after(args, session):
    # A halt file set while the session ran (by `halt` or a hook) leaves its outcome unread, no end line.
    if os.path.exists(os.path.join(args.state, "halt")):
        return f"halt: the halt file was set while the session ran (session `{session}`)"
    return None


def usage_limit(command, args, project, record, out, reset):
    # The session's transcript ends in the usage limit: the driver parks when the reset is further
    # away than --limit-hours, else waits for it and resumes the session once. Returns (line, code),
    # or None when a STOP issue stopped the resumed session.
    session = record["session"]
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(reset))
    if reset - time.time() > args.limit_hours * 3600:
        line = (
            f"park: the usage limit resets at {when}, more than {args.limit_hours:g} hours away "
            f"(session `{session}`)"
        )
        say(line, 1)
        write_end(args.state, session, line, out)
        return line, 1
    line = f"limit: the usage limit was reached; waiting until {when} (session `{session}`)"
    say(line, 0)
    write_end(args.state, session, line, out)
    # In UTC, so that the phone reads the same time wherever the PC is.
    notify.tell(
        args, f"waiting: the usage limit, until {time.strftime('%H:%M', time.gmtime(reset))}Z"
    )
    halted = wait_limit(args, reset, session, project, record["issue"])
    if halted:
        say(halted, 1)
        return halted, 1
    # The resumed command is the session's own, with --resume in place of --session-id.
    resumed = list(command)
    resumed[resumed.index("--session-id")] = "--resume"
    done = run_session(resumed, LIMIT_PROMPT, args, project, record["issue"], record)
    if done is None:
        return None
    if done is PAST:
        line, code = past_bound(args, session)
        say(line, code)
        return line, code
    stdout, returncode = done
    out = stdout.decode("utf-8", errors="replace")
    halted = halted_after(args, session)
    if halted:
        say(halted, 1)
        return halted, 1
    if limit_reset(session, transcripts(args, record)) is not None:
        line, code = f"park: the usage limit was reached (session `{session}`)", 1
    else:
        line, code = outcome(
            out,
            returncode,
            session,
            project,
            args.gh,
            record["step"],
            since=record.get("at"),
            record=record,
        )
    say(line, code)
    write_end(args.state, session, line, out)
    return line, code


def one_session(command, prompt, args, project, record):
    # Runs the session and reads its outcome: (line, code), or None when a STOP issue stopped it.
    done = run_session(command, prompt, args, project, record["issue"], record)
    if done is None:
        return None
    if done is PAST:
        line, code = past_bound(args, record["session"])
        say(line, code)
        return line, code
    stdout, returncode = done
    halted = halted_after(args, record["session"])
    if halted:
        say(halted, 1)
        return halted, 1
    out = stdout.decode("utf-8", errors="replace")
    # A session that hit the usage limit is waited for and resumed, or parked, before its outcome.
    reset = limit_reset(record["session"], transcripts(args, record))
    if reset is not None:
        return usage_limit(command, args, project, record, out, reset)
    line, code = outcome(
        out,
        returncode,
        record["session"],
        project,
        args.gh,
        record["step"],
        since=record.get("at"),
        record=record,
    )
    say(line, code)
    write_end(args.state, record["session"], line, out)
    return line, code


def finish(
    args, home, project, started, record, line, code, open_list, pr=None, head=None, report=None
):
    # The step's end, once its outcome is printed: the park's issue, a halt set during the step, and
    # the run's issue closed with the outcome as its comment. A gh that failed (exit 2) is what the
    # step cannot use, so no further gh call is made. pr and head come from a gated park only.
    number = record["issue"]
    parked = None
    if line.startswith("park:"):
        parked = park_issue(
            project,
            args.gh,
            args.state,
            line,
            record["step"],
            record["session"],
            open_list,
            pr,
            head,
            report,
            telegram=getattr(args, "telegram", None),
        )
    _, reason = driver_home.check(home, started)
    if reason:
        # Written as bytes, as the rest of the state is; the next --once refuses with this file.
        with open(os.path.join(args.state, "halt"), "wb") as halt:
            halt.write(f"halted at {lock.now().strftime(lock.STAMP)}: {reason}".encode())
        print(f"halt: set during the step; {reason}")
    # off's line is printed after its issue was closed, so that issue is not closed again.
    if code != 2 and not line.startswith("off:"):
        # The run's issue is closed with the outcome as its comment, and a halt's report.
        comment = [line]
        if parked is not None:
            comment.append(f"parked: #{parked}")
        if reason:
            comment.append(f"halt: set during the step; {reason}")
            comment.append(issues.report(project, record))
        error = issues.close(project, args.gh, number, "\n".join(comment))
        if error:
            print(f"cannot close the run's issue #{number}: {error}", file=sys.stderr)
    # The step is over: a halt from the PC after it has no run to report on.
    try:
        os.remove(os.path.join(args.state, "run.json"))
    except FileNotFoundError:
        # stop_session removes it on Windows before the kill, so there is nothing left to remove.
        pass
    return 1 if reason else code
