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
`<state>/sessions/<session>.events.jsonl`.

The order of the checks and the usage limit's resume are here; the parts are in checks.py, start.py,
session.py, limits.py, parks.py and phone.py. The names marked F401 below are imported for the
modules and tests that reach them as `once.<name>`."""

import contextlib
import os
import re
import shutil
import time

from driver import boxgit, github, lock, notify, runlog, telegram
from driver import home as driver_home
from driver.checks import halted_line, own_repository, ready
from driver.config import load as load_config
from driver.limits import LIMIT_PROMPT, halted_after, limit_reset, transcripts, wait_limit
from driver.parks import (  # noqa: F401
    finish,
    outcome,
    park_issue,
    refuse,
    say,
    stopped,
)
from driver.phone import (  # noqa: F401
    bot_stop,
    first_stop,
    halted_answer,
    press_answer,
    write_halt,
)
from driver.session import (  # noqa: F401
    PAST,
    descendants,
    kill_container,
    past_bound,
    run_session,
    stop_session,
    write_end,
)
from driver.start import (  # noqa: F401
    begin,
    open_record,
    preflight,
    reached,
)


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
    args.waive_counts = config.get("waive_earned_counts") is True
    args.merge_oversized = config.get("merge_oversized") is True
    args.merge_protected = config.get("merge_protected", [])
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
        if held and getattr(args, "telegram_on", None) is not None:
            # Started by the listener, which acknowledged every update up to the one that started
            # this run: what this run reads was sent after it, whatever its date.
            args.started = 0
        old = lock.took_over(args.state)
        if old is not None:
            print(f"lock: taken over from pid {old}, which is gone", flush=True)
        # An earlier run's record goes, so that a halt before this run's session reads none.
        try:
            os.remove(os.path.join(args.state, "run.json"))
        except FileNotFoundError:
            pass
        # `on` passes its own body, which runs the same checks and then the steps (driver/night.py).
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
