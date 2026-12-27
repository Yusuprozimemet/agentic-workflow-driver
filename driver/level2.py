"""Level 2: what it takes to start (level_2_refusals) and the merge the driver does itself
(level_2_merge), on the head of the newest review line with no blocker. Moved from loop.py unedited
(#374 Z4)."""

from driver import github, runlog, status, switchlog
from driver import home as driver_home
from driver.escapes import no_found


def reviewed_head(records, number):
    # The head of the newest review line for the pull request, when that review has no blocker; else None.
    for record in reversed(records or []):
        if record.get("event") == "review" and record.get("pr") == number:
            return record.get("head") if record.get("blockers") == 0 else None
    return None


def level_2_merge(args, project, number, level2, asked, now):
    # Level 2's merge, decided once per pull request: the count, then the driver's own repository, then
    # the head of the newest review line, then gh pr merge with that head. The head check parks when the
    # review's head is not now, the head this read of the pull request gave. Returns the (line, code) that
    # ends the wait, or None to go on waiting as at level 1; on a failed merge asked holds its reason.
    # Whether it merged is read from GitHub next.
    # Waived, the count is not checked; records are still read, for the review line's head.
    records, _ = runlog.read(args.state)
    if not getattr(args, "waive_counts", False):
        in_a_row = status.level_2_run(records) if records is not None else 0
        if in_a_row < status.LEVEL_2_RUN:
            line = (
                f"level 2: #{number} waits for the maintainer: "
                f"{in_a_row} of {status.LEVEL_2_RUN} in a row"
            )
            print(line, flush=True)
            runlog.level(args.state, number, line)
            asked.append(False)
            return None
    home, started = level2
    _, reason = driver_home.check(home, started)
    if reason:
        return f"halt: {reason}; #{number} not merged", 1
    head = reviewed_head(records, number)
    if head is None or head != now:
        return f"park: #{number} moved after the review", 1
    reason = github.merge(project, args.gh, number, head)
    # A failed merge is kept as its reason: wait_merge then reads the pull request once more.
    asked.append(True if reason is None else reason)
    return None


def level_2_refusals(args, project, config, drift):
    # Level 2 starts only with review on, the sessions in the container, 15 merges in a row without a change
    # and main protected with no bypass. One line per condition that fails, in this order; the protection
    # is read only when the first three hold, so a start that is refused for them makes no api call. A
    # Defect line with no found, in any Day, is the last line: its escape could not be read.
    path = args.config
    missing = no_found(list(enumerate(drift.get("days") or [])))
    found_line = (
        None
        if missing is None
        else (
            "cannot start: level 2 needs each Defect line's found in spec-drift.py's JSON: "
            f"days[{missing[0]}].defects[{missing[1]}] has none"
        )
    )
    lines = []
    if config.get("review") is not True:
        lines.append(f'cannot start: level 2 needs "review": true in {path}')
    if "container_image" not in config:
        lines.append(
            f"cannot start: level 2 needs the sessions in the container: {path} has no container_image"
        )
    # Waived, the count adds no line: steps says it instead, before the session.
    if not getattr(args, "waive_counts", False):
        records, _ = runlog.read(args.state)
        k = status.level_2_run(records) if records is not None else 0
        if k < status.LEVEL_2_RUN:
            lines.append(
                f"cannot start: level 2 needs {status.LEVEL_2_RUN} of {status.LEVEL_2_RUN} "
                f"pull requests in a row merged without a change asked; status counts {k}"
            )
    if lines:
        return lines + ([found_line] if found_line else [])
    waived = tuple(config.get("waived_checks", []))
    reason = github.protection(project, args.gh, waived)
    if reason is not None:
        lines.append(
            "cannot start: level 2 needs main to require a pull request and its checks with no bypass: "
            f"{reason}"
        )
    return lines + ([found_line] if found_line else [])


def waivers(args, waived, in_force):
    # The lines steps says before the session, and the on line's waived_counts: True when the counts are
    # waived, else None. Each waived check is named whatever the level: steps has emptied waived below 2.
    # Each waived count is said as status reads it, so the record shows what the run went without.
    lines = [f'level 2: waived check "{name}"' for name in waived]
    if in_force < 2 or not getattr(args, "waive_counts", False):
        return lines, None
    # Written apart from level_2_refusals' line, which a recorded break of Day 13 finds once.
    records, _ = runlog.read(args.state)
    k = 0 if records is None else status.level_2_run(records)
    lines.append(
        f"level 2: waived count: {k} of {status.LEVEL_2_RUN} pull requests in a row merged "
        "without a change asked"
    )
    if in_force == 3:
        switches, _ = switchlog.read(args.state)
        k = status.level_3_run(records or [], switches or [])
        lines.append(
            f"level 3: waived count: {k} of {status.LEVEL_3_RUN} phases in a row at level 2 with no "
            "escape, no merge by hand and no step at level 1"
        )
    return lines, True


def say_on(args, waived, in_force):
    # Says, before the session, waivers' lines and then each merge setting in force. Returns the on line's
    # waived_counts and its merge fields, None for one left out. The settings act only at a level in force
    # of 2 or 3, so below it they are neither said nor written.
    lines, waived_counts = waivers(args, waived, in_force)
    oversized = in_force >= 2 and getattr(args, "merge_oversized", False)
    protected = getattr(args, "merge_protected", []) if in_force >= 2 else []
    if oversized:
        lines.append(
            "merge_oversized: a pull request that carries Oversized: is merged with no park"
        )
    lines += [f"merge_protected: a change to `{path}` is merged with no park" for path in protected]
    for line in lines:
        print(line, flush=True)
    return waived_counts, {
        "merge_oversized": oversized or None,
        "merge_protected": protected or None,
    }
