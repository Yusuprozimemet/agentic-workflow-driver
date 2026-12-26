"""`on` runs the steps one after another, until steps_per_night sessions have started or a park, a
refusal or a halt ends the night. Each step has the same start as --once's; then its pull request is
waited on, reviewed when `review` is on, merged and pulled (the waits are in loop.py). Moved from
loop.py unedited (#374 Z4)."""

import os
import re
from time import sleep

from driver import (
    audit,
    github,  # noqa: F401  a recorded break of C20.9 calls it inside steps
    issues,
    livecheck,
    notify,
    once,
    runlog,
    status,
    switchlog,
)
from driver import home as driver_home
from driver.escapes import read_escapes
from driver.level2 import level_2_refusals, waivers
from driver.loop import reviewing, wait_found, wait_merge, wait_pr, wait_reviewed
from driver.preflight import image_claude, kit_lines
from driver.steps import classify
from driver.switchread import read_switches


def post_chain(args, project, record, pending):
    # One comment on the run's issue: the chain line, then the plan-auditor's report. Once it posts the
    # report's file goes; one that fails is said, as the reviewer's is, keeps the file and does not stop
    # the run. Tried once either way.
    path, body = pending
    number = record["issue"]
    code = issues._comment(project, args.gh, number, body, timeout=30)
    if code == 0:
        os.remove(path)
    else:
        why = "gh issue comment timed out" if code is None else f"gh issue comment exited {code}"
        print(f"chain: no comment on #{number}: {why}", flush=True)


def run(args, home, read_facts):
    # `on`: --once's halt, config and lock checks, the lock held for the whole run.
    return once.run(args, home, read_facts, steps)


def steps(args, home, project, read_facts, config):
    # Each step: the same start as --once's, then its pull request waited on, merged and pulled. A
    # resume does not count as a step, and a pull request found at a start starts no session.
    started, reason = driver_home.check(home)
    if reason:
        return once.refuse([f"cannot start: {reason}"])
    drift, code = once.preflight(args, project, config)
    if drift is None:
        return code
    command = (
        image_claude(args.docker, config["container_image"], args.state)
        if "container_image" in config
        else None
    )
    line = livecheck.refusal(args.state, args.claude, command)
    if line:
        return once.refuse([line])
    # The level in force: driver.json's, or lower while a lowering in the switch log holds it. Level 2's
    # checks and merge apply at 2 or 3; 3 also needs status's count of two phases in a row at level 2.
    in_force, newest, reason = switchlog.in_force(args.state, config.get("level", 1))
    if reason:
        return once.refuse([f"cannot start: the level cannot be read: {reason}"])
    lowered = switchlog.lowered(config.get("level", 1), in_force, newest)
    if lowered:
        once.say(lowered, 0)
    waived = config.get("waived_checks", []) if in_force >= 2 else []
    if in_force >= 2:
        lines = level_2_refusals(args, project, config, drift)
        if in_force == 3 and not getattr(args, "waive_counts", False):
            records, _ = runlog.read(args.state)
            # An unreadable switch log refuses, as above: read as [] it would pass its lowerings unchecked.
            switches, reason = switchlog.read(args.state)
            if reason:
                return once.refuse([f"cannot start: the level cannot be read: {reason}"])
            k = status.level_3_run(records or [], switches)
            if k < status.LEVEL_3_RUN:
                lines.append(
                    "cannot start: level 3 needs 2 of 2 phases in a row at level 2 with no escape, "
                    f"no merge by hand and no step at level 1; status counts {k}"
                )
        if lines:
            return once.refuse(lines)
    reason = once.settle(args, project)
    if reason:
        return once.refuse([f"cannot read the project: {reason}"])
    # Each waiver is said before the session; None, not [] or False, is left out of the on line.
    said, waived_counts = waivers(args, waived, in_force)
    for text in said:
        once.say(text, 0)
    switchlog.append(args.state, "on", waived_checks=waived or None, waived_counts=waived_counts)
    record, count, open_list, shown = None, 0, [], None
    # A chain's (file, comment) not posted yet: the run's issue may not exist when the chain is made.
    pending = None

    def end(line, code, **keys):
        once.say(line, code)
        return once.finish(args, home, project, started, record, line, code, open_list, **keys)

    while True:
        if record is not None:
            # A STOP or a closed run's issue between steps, read as during a wait. A failed read
            # goes on: ready() reads the issues next and refuses.
            line, code, _ = read_switches(args, project, record)
            if line:
                return end(line, code)
            # The project moved on when the step merged: the next step is read from the new main.
            lines, drift = kit_lines(project)
            if lines:
                return end("\n".join(lines), 2)
        # The escapes of Days finished since the last read, before each step, the run's first included:
        # a close that was a night's last step, or merged by hand, is read here.
        in_force, line = read_escapes(args, config, drift, in_force)
        if line:
            return end(line, 2) if record is not None else once.refuse([line])
        # Once more before a session (C25.7): the project's read above takes minutes, and nothing
        # read the bot or the STOP issues since the top of the loop. With no record yet (the
        # run's first pass), the bot alone: read_switches needs the run's issue.
        if record is None:
            line = once.first_stop(args, project)
            if line:
                once.say(line, 1)
                return 1
        else:
            line, code, _ = read_switches(args, project, record)
            if line:
                return end(line, code)
        step = once.ready(args, project, read_facts, drift, "container_image" in config)
        open_list = step.open_list
        if step.drift is not None and step.drift is not drift:
            # ready() moved the tree to main and read its spec again: the escapes are read on it too,
            # and it is the drift the rest of this step and the next pass start from.
            in_force, line = read_escapes(args, config, step.drift, in_force)
            drift = step.drift
            if line:
                return end(line, 2) if record is not None else once.refuse([line])
        if step.kind == "running":
            # Row 2: said once. Each poll reads the table again; row 1 or the row below ends it.
            if step.line != shown:
                once.say(step.line, step.code)
            shown = step.line
            sleep(args.poll)
            if record is None:  # with a record, the top of the loop reads the kit
                lines, drift = kit_lines(project)
                if lines:
                    return once.refuse(lines)
            continue
        report = session = None
        if step.kind == "park" and step.line.startswith(audit.PHASE_PARK_PREFIX):
            # A phase's end: the plan-auditor's session runs before the park's issue opens.
            issue = record["issue"] if record is not None else None
            done = audit.run(
                args, home, project, config, {"step": step.sentence, "issue": issue}, step.line
            )
            if done is None:
                # The STOP issue stopped the audit; the halt file says why, and stop_session
                # closed the run's issue with its report when there was one.
                return 1
            line, code, report, session = done
            if in_force == 3 and line == step.line and audit.no_plan_change(report, session):
                # Level 3 starts the next phase (P53). The report's file is written before the chain
                # record: a crash between them audits again at the next `on`, never chains unreported.
                chain_line = "chain: " + line[len("park: ") :]
                body = f"{chain_line}\n\n{report}"
                path = os.path.join(args.state, f"chain-{session}.md")
                with open(path, "wb") as f:
                    f.write(body.encode("utf-8"))
                runlog.chain(args.state, chain_line, session)
                once.say(chain_line, 0)
                pending = (path, body)
                if record:
                    post_chain(args, project, record, pending)
                    pending = None
                # The next ready() reads the chain record as the phase end's answer, and starts.
                continue
            kind = "park" if line.startswith("park:") else "end"
            step = step._replace(line=line, code=code, kind=kind)
        if step.kind in ("park", "end"):
            if record is None:
                return once.stopped(args, project, step, report, session)
            record = {
                **record,
                "step": step.sentence or record["step"],
                "session": session or "none",
            }
            return end(step.line, step.code, report=report)
        if step.kind == "wait":
            once.say(step.line, step.code)
            record, reason = once.open_record(args, project, step.sentence, "none", open_list)
            if reason:
                return once.refuse([f"cannot read the project: {reason}"])
            if pending is not None:
                # A chain whose next step found its pull request open: the issue opened here.
                post_chain(args, project, record, pending)
                pending = None
            record["pr"] = int(re.search(r"#(\d+)", step.line).group(1))
            line, code = wait_found(args, project, step.line, record, home=home, config=config)
        else:
            session, line = once.reached(args, home, project, config)
            if line:
                return once.refuse([line])
            # At level 2 or 3 the start line carries the level and the phase of the step's Day in the
            # JSON read last, so status can count level 3's phases in a row; None when no Day names it.
            n = classify(step.sentence).day
            phase = next(
                (
                    day.get("phase")
                    for day in drift.get("days") or []
                    if n is not None and isinstance(day, dict) and day.get("day") == n
                ),
                None,
            )
            record, command, prompt, reason = once.begin(
                args,
                home,
                project,
                config,
                step,
                session,
                level=in_force if in_force >= 2 else None,
                phase=phase,
            )
            if reason:
                return once.refuse([f"cannot read the project: {reason}"])
            if pending is not None:
                # A chain at the run's first step: its comment waited for the run's issue.
                post_chain(args, project, record, pending)
                pending = None
            count += 1
            done = once.one_session(command, prompt, args, project, record)
            if done is None:
                # The STOP issue stopped the session; the halt file and the report are written.
                return 1
            line, code = done
            if code != 0 or driver_home.check(home, started)[1]:
                return once.finish(args, home, project, started, record, line, code, open_list)
            record["pr"] = int(re.match(r"opened: #(\d+)", line).group(1))
            notify.tell(args, f"opened: #{record['pr']}\nnothing to send yet")
            if record.get("merged") == record["pr"]:
                # Merged before its session ended: no checks to wait on and nothing to review. The
                # wait line still names it, so a run that ends before the merge line is written does.
                runlog.wait(args.state, record["pr"])
                line, code = None, 0
            elif reviewing(config):
                line, code = wait_reviewed(
                    args, home, project, record["pr"], record, command, config
                )
            else:
                line, code = wait_pr(args, project, record["pr"], record, command)
        keys = {}
        if line is None:
            line, code, keys = wait_merge(
                args,
                project,
                record["pr"],
                record,
                config["human_only"],
                read_facts,
                level2=(home, started) if in_force >= 2 else None,
                in_force=in_force,
            )
        if line is None:
            if count >= config["steps_per_night"]:
                line, code = f"on: {count} steps, the night's count", 0
            elif driver_home.check(home, started)[1]:
                # A resume can change the driver's files too: finish() halts on it.
                line, code = f"merged: #{record['pr']}", 0
        if line is not None:
            return end(line, code, **keys)
