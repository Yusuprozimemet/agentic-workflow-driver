"""A step's end: the lines it prints, the session's outcome read from its stdout, the park's issue,
and the run's issue closed with the outcome."""

import os
import sys

from driver import github, issues, lock, runlog, stream
from driver import home as driver_home
from driver.phone import mirror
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
    # A park before a session names none, and night.py's between-steps record the string "none":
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


def say(line, code):
    # Exit-2 lines go to stderr, as refuse() sends them; the rest go to stdout.
    print(line, file=sys.stderr if code == 2 else sys.stdout, flush=True)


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
