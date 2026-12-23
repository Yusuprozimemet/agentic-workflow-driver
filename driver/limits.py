"""The usage limit: whether a session's transcript ends at it, when it resets, and the wait until
then. driver/once.py resumes the session after the wait, or parks."""

import glob
import json
import os
import time

from driver import issues, notify
from driver.phone import bot_stop, halted_answer, write_halt

# The prompt of the session that is resumed once the usage limit has reset: the step's own prompt
# is not sent again, the resumed session has it already.
LIMIT_PROMPT = (
    "The usage limit has reset. Carry on with this step as before, open its one pull request, "
    "and stop.\n"
)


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
