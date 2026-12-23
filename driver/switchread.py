"""What every poll reads before anything else: the halt file, the phone's bot, then the project's open
issues. A STOP issue halts the run and the run's issue closed ends it with no new step; the halt's
report goes on the run's issue. Moved from loop.py unedited (#374 Z4)."""

import os

from driver import issues, notify, once, switchlog


def read_switches(args, project, record):
    # Returns (line, code, reason): (line, code, None) when the run must end, (None, None, None) to
    # go on, and (None, None, reason) when the issues could not be read.
    halt = os.path.join(args.state, "halt")
    if os.path.exists(halt):
        return f"halt: `{halt}` exists; nothing more starts", 1, None
    # The bot before the issues, as at a session's poll: a /stop acts even when they cannot be read.
    date = once.bot_stop(args, project, record["issue"], record=record)
    if date is not None:
        once.write_halt(args.state, "Telegram /stop")
        report_closed(args, project, record)
        once.halted_answer(args, project, record["issue"], date)
        return "halt: Telegram /stop; nothing more starts", 1, None
    open_list, reason = issues.open_issues(project, args.gh)
    if reason:
        return None, None, reason
    # The lowest-numbered STOP issue, sorted as once.run_session sorts them.
    stops = sorted(issue["number"] for issue in open_list if issue["title"].startswith("STOP"))
    if stops:
        number = stops[0]
        once.write_halt(args.state, f"STOP issue #{number}")
        notify.halted(args, number)
        reason = issues.close(
            project, args.gh, record["issue"], issues.report(project, record), timeout=10
        )
        if reason is None:
            print(f"halt: reported on #{record['issue']}", flush=True)
        else:
            print(f"halt: no report on #{record['issue']}: {reason}", flush=True)
        return f"halt: the STOP issue #{number} is open; nothing more starts", 1, None
    if record["issue"] not in [issue["number"] for issue in open_list]:
        switchlog.append(args.state, "off", issue=record["issue"])
        return f"off: the run's issue #{record['issue']} is closed; nothing new starts", 0, None
    return None, None, None


def report_closed(args, project, record):
    # The halt's report on the run's issue, which it closes, as a STOP issue's halt reports.
    number = record["issue"]
    failed = issues.close(project, args.gh, number, issues.report(project, record), timeout=10)
    done = f"reported on #{number}" if failed is None else f"no report on #{number}: {failed}"
    print("halt: " + done, flush=True)
