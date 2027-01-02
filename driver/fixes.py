"""A fix of a pull request: the run's session resumed with a prompt, for red checks (resume) or for the
reviewer's blockers. The fix line is written to the run log before the session starts. Moved from
loop.py unedited (#374 Z4)."""

from driver import github, notify, once, restarted, runlog


def resume(args, project, number, record, command, failed, used, *, told=None):
    # Builds the fix's prompt from the failed checks and runs it through fix().
    names = ", ".join(entry["name"] for entry in failed)
    log = github.failed_lines(project, args.gh, failed)
    prompt = (
        f"The required checks failed on #{number}: {names}.\n{log}\n"
        "Fix this step's pull request, push, and stop.\n"
    )
    return fix(args, project, number, record, command, prompt, used, told=told)


def fix(args, project, number, record, command, prompt, used, *, told=None):
    # Runs one fix of a pull request: the fix line is written before the session starts, so that a
    # crash during it still counts. Returns (line, code), as the session's outcome reads.
    session = record["session"]
    words, refused = restarted.first(record, number)
    if refused:
        return refused, 2
    prompt = words + prompt
    runlog.fix(args.state, session, number, used + 1)
    if told is not None:
        # told is the event's first words: the red checks' or the reviewer's.
        notify.tell(args, f"{told}, fix round {used + 1} of {FIXES}\nnothing to send yet")
    again = ["--resume" if part == "--session-id" else part for part in command]
    done = once.run_session(again, prompt, args, project, record["issue"], record)
    if done is None:
        # A STOP issue stopped the session; the report and the halt file are already written.
        return "halt: the resumed session was stopped", 1
    if done is once.PAST:
        return once.past_bound(args, session)
    stdout, returncode = done
    halted = once.halted_after(args, session)
    if halted:
        return halted, 1
    out = stdout.decode("utf-8", errors="replace")
    line, code = once.outcome(
        out,
        returncode,
        session,
        project,
        args.gh,
        record["step"],
        since=record.get("at"),
        record=record,
    )
    once.write_end(args.state, session, line, out)
    return line, code


# A pull request's fixes, shared by the red checks and the reviewer's blockers: the run parks when a
# pull request has had this many. wait_pr's own red-check limit is written out where it is used.
FIXES = 2
