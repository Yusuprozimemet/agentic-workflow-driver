"""The escapes of a finished Day, and the lowering they bring. At driver.json's level 2 or 3, before
each step, read_escapes writes an escapes line for every finished Day not read yet and lowers the level
once when one of them holds an escape: a Defect line found at the close, on the dashboard, at the
evidence replay or in a Day's review (P54). The merge wait lowers the same way on a failed evidence run.
Moved from loop.py unedited (#374 Z4)."""

import re

from driver import once, switchlog

# A Defect line found at one of these, or in a "Day NN review" (fullmatch), lowered and stripped, is an
# escape (P54); every other found value is not.
ESCAPE_FOUND = ("close", "dashboard", "evidence replay")

ESCAPE_REVIEW = re.compile(r"day \d+ review")

# The levels in force a lowering goes down from: a level 3 run goes back to 2, a level 2 run to 1.
LOWERS_FROM = (2, 3)


def escape_of(defect):
    # P54's escape: the found value, lowered and stripped, is one of ESCAPE_FOUND or a Day NN review.
    if not isinstance(defect, dict) or not isinstance(defect.get("found"), str):
        return False
    found = defect["found"].strip().lower()
    return found in ESCAPE_FOUND or ESCAPE_REVIEW.fullmatch(found) is not None


def no_found(pairs):
    # The first (i, j) of the Days given, (index in days[], Day), whose defects[j] has no found: the key
    # absent, or null as the kit writes a missing tag. None when every Defect line has one.
    for i, day in pairs:
        if not isinstance(day, dict):
            continue
        for j, defect in enumerate(day.get("defects") or []):
            if not isinstance(defect, dict) or defect.get("found") is None:
                return i, j
    return None


def unread_days(drift, switches):
    # The finished Days not read yet, as (index in days[], Day), by place in the JSON's order, never by
    # number. With a Day an escapes line names in order, every finished Day placed after the latest such
    # one; with none (the first read), only the last-placed finished Day.
    order = drift.get("order") or []
    place = {n: k for k, n in enumerate(order)}
    finished = [
        (i, day)
        for i, day in enumerate(drift.get("days") or [])
        if isinstance(day, dict)
        and day.get("status") in ("done", "closed")
        and day.get("day") in place
    ]
    finished.sort(key=lambda pair: place[pair[1]["day"]])
    named = [r.get("day") for r in switches if r.get("event") == "escapes"]
    placed = [place[n] for n in named if n in place]
    if not placed:
        return finished[-1:]
    latest = max(placed)
    return [pair for pair in finished if place[pair[1]["day"]] > latest]


def lower(args, in_force, escapes=None, evidence=None):
    # The lowering line, written before it is said; returns the level the run goes on at.
    level = in_force - 1
    switchlog.append(
        args.state, "level", level=level, escapes=escapes, evidence=evidence, **{"from": in_force}
    )
    if escapes is not None:
        once.say(f"level: lowered to {level} from {in_force} on an escape: {', '.join(escapes)}", 0)
    else:
        once.say(
            f"level: lowered to {level} from {in_force} on a failed evidence run of {evidence[:7]}",
            0,
        )
    return level


def read_escapes(args, config, drift, in_force):
    # Before each step, at driver.json's level 2 or 3: an escapes line for each finished Day not read
    # yet, then one lowering when they hold an escape. Returns (in_force, line); a line ends the run.
    if config.get("level", 1) not in (2, 3):
        return in_force, None
    switches, reason = switchlog.read(args.state)
    if reason:
        return in_force, f"cannot read the project: {reason}"
    pairs = unread_days(drift, switches)
    missing = no_found(pairs)
    if missing is not None:
        i, j = missing
        return (
            in_force,
            f"cannot read the project: spec-drift.py's JSON has no days[{i}].defects[{j}].found",
        )
    for i, day in pairs:
        for j, defect in enumerate(day.get("defects") or []):
            if escape_of(defect) and not isinstance(defect.get("id"), str):
                return (
                    in_force,
                    f"cannot read the project: spec-drift.py's JSON has no days[{i}].defects[{j}].id",
                )
    ids = []
    for _, day in pairs:
        found = [d["id"] for d in day.get("defects") or [] if escape_of(d)]
        switchlog.append(args.state, "escapes", day=day["day"], found=found)
        ids += found
    if ids and in_force in LOWERS_FROM:
        in_force = lower(args, in_force, escapes=ids)
    return in_force, None
