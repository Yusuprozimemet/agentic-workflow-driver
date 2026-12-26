"""Under graph 10: every merged pull request timed step by step, with medians and red flags (`pr_times`).
spec_drift_views.py imports it for spec-drift.py, demo-data.py and the tests. The rows are the dashboard-data
branch's pr-times.json, as tooling/counts/pr-times.py writes them; the flags only report."""

import re
import statistics

# The maintainer's decisions of 25 and 26 Dec 2026: red at over TIMES the median of up to LAST earlier pull requests of
# the kind, in time and in time per changed line (CI in time alone), and at least OVER seconds over it, from FROM on (the full local test run ended there), once there are NEED.
FROM, LAST, NEED, TIMES, OVER = 437, 10, 3, 1.5, 60
# These hold from the first row: CI in all, and one of the jobs tests.yml stops at JOB_STOP seconds.
CI_LIMIT, JOB_LIMIT, JOB_STOP = 300, 240, 300
LISTED = 5  # the pull requests whose flags are written out above the table
JOB = re.compile(r"Driver tests, (shard \d+)$")
OPEN, CI, SLOWEST = "CI, open to green", "CI, last push", "slowest test job"
# The steps a flag can be raised on, each by its own time.
STEPS = ("brief", "track-reviewer", "implementer", "spec-auditor", "other agent", "breaks and seen-red",
         "pre-push.py", "agent cases", "related tests")
MERGE = ("green to merged", "open to merged, no CI seen")
# What is left when no step above covers a moment, by the name its column has.
REST = {"between sessions": "between sessions", "waiting for the maintainer": "waiting for the maintainer",
        "other command": "other commands", "session's own work": "the session itself",
        "not accounted for": "not accounted for"}
TOTALS = {"start to merge": "total", "start to open": "to_open"}
HOW = (
    ("Where the times come from.", "A step on this computer is read from the sessions' transcripts, a check from GitHub. "
     "A pull request belongs to the session that created it or committed to it. The rows start at #435, the first one timed this way."),
    ("Start and total.", "The clock starts when the session that made the pull request starts on it, and stops at the merge."),
    ("Steps can overlap.", "Each step shows its own time, from its start to its end, also while another ran beside it; so a row can "
     "add up to more than its total. The last columns are what is left when no step was running."),
    ("CI.", "Open to green runs from the opening until every check of the last push had passed or finished, a fix pushed in between "
     "included. Last push is that push's checks alone, and is the one judged. Editing the text afterwards starts the checks again; "
     "that is not counted."),
    ("Red.", f"A step is red when it took over {TIMES} times the median of up to {LAST} earlier pull requests of its kind, and at least a "
     f"minute over it, and also over {TIMES} times their median in seconds for each changed line: a large change may take longer, "
     f"and a small one may cost more for each line, without a flag. CI is judged on its time alone. The medians start at #{FROM}, where the full test run on this computer ended, and a step needs {NEED} earlier "
     "times. CI is also red over 5 minutes, and a driver's test job over 4 of the 5 minutes it is stopped at. \"Too few yet\" means the steps had nothing to be compared with."),
    ("Never red.", "From green to merged and the wait for the maintainer are the maintainer's own time. The two totals, open to green, other "
     "commands, the session's own reading and writing and what is not accounted for are shown, not judged. A flag only reports: nothing acts on it."),
    ("What cannot be measured.", "The maintainer's reading and thinking, why a session's own time was long, steps joined in one command, "
     "and planning done in another session. A command whose end was never seen has no time; its row then says \"incomplete\"."),
    ("The file.", "It is public, like this page: step names, times and pull request numbers and titles, no commands and no messages."),
)


def _clock(seconds):
    """Minutes and seconds; an hour and more stays in minutes, so that a column compares."""
    return None if seconds is None else f"{round(seconds) // 60}:{round(seconds) % 60:02d}"


def _job(row):
    """(seconds, its name) of the slowest of the driver's test jobs, or None."""
    return max(((s, name) for name, s in (row.get("jobs") or {}).items() if JOB.match(name)), default=None)


def _value(row, column):
    """A row's seconds in a column, or None."""
    if column == CI:
        return row.get("ci")
    if column == SLOWEST:
        return (_job(row) or (None,))[0]
    if column in TOTALS:
        return row.get(TOTALS[column])
    if column in REST.values():
        return next((v for k, v in (row.get("steps") or {}).items() if REST.get(k) == column), None)
    return (row.get("own") or {}).get(column)


def _earlier(rows, kind, before=None):
    """The last pull requests of the kind that a median is taken over, those before number `before`."""
    return [r for r in rows if r["kind"] == kind and r["number"] >= FROM and (before is None or r["number"] < before)][-LAST:]


def _per_line(row, column):
    """A row's seconds in a column for each line it changed, or None; one that changed none counts as one line."""
    took = _value(row, column)
    return None if took is None or row.get("lines") is None else took / max(1, row["lines"])


def _median(past, column, value=_value):
    """(the median, over how many) of a column; no median under NEED times."""
    seen = [v for v in (value(r, column) for r in past) if v is not None]
    return (statistics.median(seen) if len(seen) >= NEED else None), len(seen)


def _flags(row, past):
    """{column: why it is red}, the limits first; a column over its limit is not measured against its median too."""
    out, job = {}, _job(row)
    if (row.get("ci") or 0) > CI_LIMIT:
        out[CI] = f"CI took {_clock(row['ci'])}, over its limit of {_clock(CI_LIMIT)}"
    if job and job[0] > JOB_LIMIT:
        out[SLOWEST] = f"{job[1]} took {_clock(job[0])}, over {_clock(JOB_LIMIT)} of the {_clock(JOB_STOP)} it is stopped at"
    for step in (*STEPS, CI):
        took, (usual, n) = _value(row, step), _median(past, step)
        if step in out or took is None or usual is None or took <= TIMES * usual or took - usual < OVER:
            continue
        said = f"{step} took {_clock(took)}; usual for {row['kind']} is {_clock(usual)} (the median of {n} earlier)"
        each, (rate, _) = _per_line(row, step), _median(past, step, _per_line)
        if step == CI or each is None or rate is None:  # CI's time does not follow the size of the change
            out[step] = said
        elif each > TIMES * rate:
            out[step] = f"{said}, and {each:.1f} seconds a changed line against {rate:.1f}"
    return out


def _none(row, past):
    """[in short, in full] what is said when nothing is red: whether the steps were compared at all."""
    if row.get("lost"):
        return ["incomplete", f"no flag, but the end of {row['lost']} background commands was never seen, so a step may be missing or short"]
    if not row.get("sessions"):
        return ["no session", "none on GitHub; no session was found for it"]
    if len(past) < NEED:
        return ["too few yet", f"none on GitHub; its steps are not compared yet ({len(past)} of {NEED} earlier)"]
    alone = [s for s in STEPS if _value(row, s) is not None and _median(past, s)[0] is None]
    return ["none so far", f"none; not compared yet: {', '.join(alone)}"] if alone else ["none", "none"]


def _said(rows):
    flagged = [r["number"] for r in rows if r["flags"]]
    count = sum(len(r["flags"]) for r in rows)
    if not count:
        return f"No red flag on the {len(rows)} pull requests timed so far." if len(rows) > 1 else "No red flag on the one pull request timed so far."
    return (f"{count} red {'flag' if count == 1 else 'flags'} on {len(flagged)} of {len(rows)} pull requests; "
            f"the latest is on #{flagged[0]}." + (f" The last {LISTED} with one are listed here." if len(flagged) > LISTED else ""))


def pr_times(rows):
    """The table: a row for each merged pull request, newest first, its cells as [text, why it is red], and
    under them the median of each kind, which the next pull request of that kind is held to."""
    if not rows:
        return dict(missing="the dashboard-data branch is missing or has no pr-times.json, so no pull request is timed.")
    rows = sorted(rows, key=lambda r: r["number"])
    columns = [c for c in (*TOTALS, *STEPS, OPEN, CI, SLOWEST, *MERGE, *REST.values()) if any(_value(r, c) is not None for r in rows)]
    out = []
    for row in reversed(rows):
        past = _earlier(rows, row["kind"], row["number"])
        why, job, cells = _flags(row, past), _job(row), []
        for c in columns:
            text = _clock(_value(row, c))
            cells.append([f"{text} ({JOB.match(job[1]).group(1)})" if c == SLOWEST and job else text, why.get(c)])
        out.append(dict(number=row["number"], title=row["title"], kind=row["kind"], lines=row.get("lines"), cells=cells,
                        flags=list(why.values()), none=_none(row, past)))
    usual = []
    for kind in sorted({r["kind"] for r in rows if r["number"] >= FROM}):
        past = _earlier(rows, kind)
        usual.append(dict(kind=kind, count=len(past), cells=[_clock(_median(past, c)[0]) for c in columns]))
    return dict(head=columns, rows=out, usual=usual, say=_said(out), need=NEED, listed=[[r["number"], r["flags"]] for r in out if r["flags"]][:LISTED], how=[list(x) for x in HOW],
                file="docs/dashboard/pr-times.json", branch="dashboard-data")
