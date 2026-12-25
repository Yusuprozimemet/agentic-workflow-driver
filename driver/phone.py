"""What the phone says to a running driver, and what the driver answers: a /stop, a button or a word
read from the bot is acted on here, and each answer mirrored on the run's issue. Read while a session
runs (driver/session.py), while a usage limit is waited for (driver/limits.py) and between steps."""

import os
import time

from driver import github, issues, lock, notify, status, switchlog, telegram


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
    # a command sent before the run started is answered that it was dropped and does nothing more
    # (a run the listener started has a start of 0: every command it reads is its own),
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
