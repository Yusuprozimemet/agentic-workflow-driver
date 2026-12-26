"""What nobody found: an estimate from what each checking agent misses on its known cases (`never_found`), each
catch read with the count that was in force when it was made. The counts are the `recorded` of
specs/agent-cases/<agent>.json, at each merge that changed them. spec-drift.py and demo-data.py import it."""

import collections
import json

from spec_drift_git import at_commits, moment
from spec_drift_metrics import EARLY, LAYER_RANK, found_stage, found_tag

CASE_AGENTS = (("spec-auditor", "auditor"), ("track-reviewer", "track-reviewer"))  # the agent, and its stage
CASES_DIR = "specs/agent-cases/"
TRACK_REVIEWER_FROM = 13
CATCHABLE_FROM = 16


def wilson(k, n, z=1.96):
    """The 95% Wilson interval of k of n, as (low, high), unrounded; (0.0, 1.0) when n is 0."""
    if not n:
        return 0.0, 1.0
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / den
    return max(0.0, mid - half), min(1.0, mid + half)


def case_counts(texts):
    """{agent: dict(named, of, clean, clean_of, runs, brief)} from {agent: the text of its case set, or None}:
    `named` is recorded.named, `of` the known faults over all its cases; `clean` is recorded.clean, the cases with
    no known fault it raised nothing on, `clean_of` how many there are. An agent whose set is missing, is not JSON,
    or has no recorded count is left out."""
    out = {}
    for agent, text in texts.items():
        try:
            data = json.loads(text) if text else None
        except ValueError:
            continue
        rec = (data or {}).get("recorded") if isinstance(data, dict) else None
        if not rec:
            continue
        known = [len(c.get("known") or []) for c in data.get("cases") or []]
        out[agent] = dict(named=rec.get("named"), of=sum(known), clean=rec.get("clean"), clean_of=known.count(0),
                          runs=rec.get("runs"), brief=rec.get("brief"))
    return out


def case_history(head, blobs):
    """{agent: [count, ...]} for each agent of CASE_AGENTS, oldest first: case_counts' figures at each merge up to
    `head` that recorded another count, and `since`, when it merged. A merge that changed the cases and not the
    recorded count adds none: the count was not taken on those cases."""
    out = {}
    for agent, _ in CASE_AGENTS:
        path, kept, last = CASES_DIR + agent + ".json", [], None
        for line in at_commits("log", "--first-parent", "--reverse", "--format=%H %cI", head, "--", path).splitlines():
            sha, since = line.split()
            text = blobs.read(sha, path) or None
            c = case_counts({agent: text}).get(agent)
            if c and json.loads(text)["recorded"] != last:
                last = json.loads(text)["recorded"]
                kept.append(dict(c, since=since))
        out[agent] = kept
    return out


def days_closed(days, prs):
    """{day: when its closing pull request merged}. A Defect line has no date, so a Day's catches take this one."""
    return {d["day"]: prs[p["number"]]["mergedAt"] for d in days for p in d["prs"]
            if p["kind"] == "close" and prs[p["number"]].get("mergedAt")}


def _in_force(history, closed):
    """(the count in force at the time `closed`, whether that was before any count): the first count for a time
    before it, the newest for a Day that is still open."""
    if closed is None:
        return history[-1], False
    was = [c for c in history if moment(c["since"]) <= moment(closed)]
    return (was[-1], False) if was else (history[0], True)


def _whose_misses(days):
    """(caught, later, found, exact): each agent's catches by Day, how many defects a later check found that were
    the agent's to find, the lines read, and how many of them name their earliest layer (catchable:)."""
    stage_of = {s: a for a, s in CASE_AGENTS}
    caught, later = {a: collections.Counter() for a, _ in CASE_AGENTS}, collections.Counter()
    found = exact = 0
    for d in days:
        for x in d.get("defects", []):
            s = found_stage(x.get("found"), d["day"])
            if s is None:
                continue
            found += 1
            if s in stage_of:
                caught[stage_of[s]][d["day"]] += 1
            whose = None
            if x.get("catchable"):
                could = found_stage(x["catchable"], d["day"])
                agent = stage_of.get(could)  # matched first: a value off the list is nobody's, and no look-up
                if agent and LAYER_RANK[could] < LAYER_RANK[s]:
                    whose = agent
                    exact += 1
            elif s in EARLY:
                pass
            elif found_tag(x.get("cause")) == "spec":
                whose = "spec-auditor"
            elif d["day"] >= TRACK_REVIEWER_FROM and s != "track-reviewer":
                whose = "track-reviewer"
            later[whose] += 1
    return caught, later, found, exact


def _half(x):
    return int(x + 0.5)


def _counts_used(caught, history, closed):
    """The counts the agent's catches are read with, oldest first, each with its `days`, the `caught` on them, and
    `early`, those caught before any count; the newest count is always there, with no Day when no catch is its."""
    used = []
    for c in history:
        days = sorted(d for d in caught if _in_force(history, closed.get(d))[0] is c)
        if days or c is history[-1]:
            early = sum(caught[d] for d in days if _in_force(history, closed.get(d))[1])
            used.append(dict(c, since=c["since"][:10], days=days, caught=sum(caught[d] for d in days), early=early,
                             hit_pct=_half(100 * (c["named"] or 0) / c["of"]) if c["of"] else 0))
    return used


def _estimate(counts, later):
    """What the agent missed over its catches, each at its own count's rate, and what is left of it (with a range)
    once the later checks' finds are taken off."""
    scaled = lambda rate: sum(c["caught"] * (1 - rate(c)) / rate(c) for c in counts if c["caught"])  # noqa: E731
    missed = scaled(lambda c: c["named"] / c["of"])
    low, high = (scaled(lambda c, i=i: wilson(c["named"], c["of"])[i]) for i in (1, 0))
    return dict(missed=_half(missed), left=_half(max(0, missed - later)), low=_half(max(0, low - later)),
                high=_half(max(0, high - later)))


def never_found(days, history, closed):
    """An estimate of the defects nobody found, from what each agent of CASE_AGENTS misses on its known cases: its
    catches of a Day at the rate in force when the Day closed (`history` from case_history, `closed` from
    days_closed), so a new count changes no earlier Day's estimate."""
    caught, later, found, exact = _whose_misses(days)
    agents = []
    for agent, stage in CASE_AGENTS:
        counts = _counts_used(caught[agent], history[agent], closed) if history.get(agent) else []
        bad = [c for c in counts if c["caught"] or len(counts) == 1]
        why = ("no recorded count on known cases" if not counts else "it has no known fault" if any(not c["of"] for c in bad)
               else "it names none of its known faults" if any(not c["named"] for c in bad) else None)
        part = dict.fromkeys(("missed", "left", "low", "high")) if why else _estimate(counts, later[agent])
        agents.append(dict(agent=agent, stage=stage, caught=sum(caught[agent].values()), later=later[agent],
                           estimated=not why, why=why, counts=counts, **part))
    est = [a for a in agents if a["estimated"]]
    total = {k: sum(a[k] for a in est) if est else None for k in ("left", "low", "high")}
    return dict(agents=agents, found=found, exact=exact, **total, estimated=len(est),
                catchable_from=CATCHABLE_FROM, reviewer_from=TRACK_REVIEWER_FROM)


def never_found_line(n):
    """The estimate's line on the console: the total, its range, and each estimated agent's part."""
    if n["left"] is None:
        return "never found: not estimated (" + "; ".join(f"{a['agent']}: {a['why']}" for a in n["agents"]) + ")"
    return (f"never found: about {n['left']} ({n['low']} to {n['high']}), "
            + ", ".join(f"{a['agent']} {a['left']}" for a in n["agents"] if a["estimated"]))
