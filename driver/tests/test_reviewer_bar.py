"""The driver's reviewer meets its bar on the brief as it is (Day 16, Track D; C16.18).

specs/agent-cases/reviewer.json's recorded count must be of today's driver/rules/reviewer.md, of 3 runs,
with a worst `verdict` not lower than the record at 2561efb (brief 401eb39), and its per-case
record must give the two clean bearing pull requests (#153, #154) `none` in at least 2 of the
3 runs: a brief that reads the callers must not cost a clean PR its `none`. The baseline is a
constant, since CI's Tests job checks out one commit and cannot read 2561efb; every later brief
is held to the same 2, the bar of C16.18's own test. `named` carries no bar in that test (that
record's is 0). The floors above it are the cases file's own (S-checks-that-refuse.1): the record's
worst `verdict` and `named` may not fall below `floors`, and the floors not below 11 and 6.
The test sits in tests/ so that every pull request runs it, one that edits only
driver/rules/reviewer.md included: the next edit to the brief fails it until a new
`agent-cases.py reviewer --record` meets the bar.
"""

import json
import pathlib
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
VERDICT_BAR = 2  # recorded.verdict at 2561efb, brief 401eb39
CLEAN = ["bearing#153", "bearing#154"]
# The maintainer's choice of 2026-12-24, one below the record of that day (12 and 7, over 16 cases): the
# cases file may raise its floors, never lower them below these.
VERDICT_FLOOR = 11
FAULT_FLOOR = 6


def shortfall(data, sha):
    """None when the recorded count meets the bar on the brief at `sha`, else the first shortfall
    in fixed words."""
    recorded = data.get("recorded")
    if not recorded or "cases" not in recorded:
        return "no per-case record"
    if recorded.get("brief") != sha:
        return f"recorded on brief {recorded.get('brief')}, driver/rules/reviewer.md is {sha}"
    if recorded.get("runs") != 3:
        return f"recorded on {recorded.get('runs')} runs, the bar is of 3"
    if recorded.get("verdict", 0) < VERDICT_BAR:
        return f"worst verdict {recorded.get('verdict')}, the bar is {VERDICT_BAR}"
    entries = {e.get("case"): e for e in recorded["cases"]}
    for name in CLEAN:
        if name not in entries:
            return f"{name}: no entry"
        said = entries[name]["said"]
        if said.count("none") < 2:
            return f"{name}: none in {said.count('none')} of {len(said)} runs, the bar is 2"
    return None


def floor_shortfall(data):
    """None when the recorded count meets the cases file's floors, else the first shortfall in
    fixed words."""
    floors = data.get("floors")
    if not floors:
        return "no floors"
    recorded = data.get("recorded", {})
    if recorded.get("verdict", 0) < floors["verdicts"]:
        return f"worst verdict {recorded.get('verdict')}, the floor is {floors['verdicts']}"
    if recorded.get("named", 0) < floors["faults"]:
        return f"worst named {recorded.get('named')}, the floor is {floors['faults']}"
    return None


class ReviewerBarTest(unittest.TestCase):
    def test_brief_meets_the_bar(self):
        # C16.18: the recorded count is of today's brief and meets the bar.
        data = json.loads((ROOT / "specs" / "agent-cases" / "reviewer.json").read_bytes())
        done = subprocess.run(
            ["git", "hash-object", "driver/rules/reviewer.md"],
            cwd=ROOT,
            capture_output=True,
            check=True,
        )
        sha = done.stdout.decode().strip()[:7]
        got = shortfall(data, sha)
        self.assertIsNone(got, got)


class ReviewerFloorTest(unittest.TestCase):
    def test_record_meets_the_floors(self):
        # S-checks-that-refuse.1: the record meets the floors, and the floors are not lowered.
        data = json.loads((ROOT / "specs" / "agent-cases" / "reviewer.json").read_bytes())
        got = floor_shortfall(data)
        self.assertIsNone(got, got)
        self.assertGreaterEqual(data["floors"]["verdicts"], VERDICT_FLOOR)
        self.assertGreaterEqual(data["floors"]["faults"], FAULT_FLOOR)


def good():
    """A record that meets the bar, for ShortfallTest to spoil one way at a time."""
    each = [{"case": n, "said": ["none"] * 3, "named": 0} for n in CLEAN]
    return {"recorded": {"verdict": 2, "named": 0, "runs": 3, "brief": "abc1234", "cases": each}}


class ShortfallTest(unittest.TestCase):
    """Each way the record can fall short gives its own line; the good record gives none."""

    def test_each_shortfall(self):
        self.assertIsNone(shortfall(good(), "abc1234"))
        self.assertEqual("no per-case record", shortfall({}, "abc1234"))
        spoil = {
            "no cases": (lambda r: r.pop("cases"), "no per-case record"),
            "brief": (
                lambda r: r.update(brief="def5678"),
                "recorded on brief def5678, driver/rules/reviewer.md is abc1234",
            ),
            "runs": (lambda r: r.update(runs=2), "recorded on 2 runs, the bar is of 3"),
            "verdict": (lambda r: r.update(verdict=1), "worst verdict 1, the bar is 2"),
            "no clean entry": (lambda r: r["cases"].pop(0), "bearing#153: no entry"),
            "none": (
                lambda r: r["cases"][1].update(said=["none", "blocker", "unreadable"]),
                "bearing#154: none in 1 of 3 runs, the bar is 2",
            ),
        }
        for what, (change, line) in spoil.items():
            with self.subTest(what=what):
                data = good()
                change(data["recorded"])
                self.assertEqual(line, shortfall(data, "abc1234"))

    def test_each_floor_shortfall(self):
        # S-checks-that-refuse.1: at the floors passes, one below either has its own line.
        cases = [
            (11, 6, None),
            (10, 6, "worst verdict 10, the floor is 11"),
            (11, 5, "worst named 5, the floor is 6"),
        ]
        self.assertEqual("no floors", floor_shortfall(good()))
        for verdict, named, line in cases:
            with self.subTest(verdict=verdict, named=named):
                data = {**good(), "floors": {"verdicts": 11, "faults": 6}}
                data["recorded"].update(verdict=verdict, named=named)
                self.assertEqual(line, floor_shortfall(data))


if __name__ == "__main__":
    unittest.main()
