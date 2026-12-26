"""The short spec waive-earned-counts: driver.json's waive_earned_counts, true or false. At a level in force
of 2 or 3 it skips the three checks that read an earned count, says each count it went without before the
session, and marks the switch log's on line; every other level 2 check refuses as before. Each case is
LevelInForceTest's or Level3StartTest's set-up with the key added."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import config

# The modules, not the classes: a class imported by name would have its tests collected here again.
from driver.tests import test_escape as escape
from driver.tests import test_level_2_start as level_start
from driver.tests import test_level_in_force as level_in_force
from driver.tests.test_level_2_merge import PR_MERGE
from driver.tests.test_level_2_start import LINE_COUNT, LINE_REVIEW
from driver.tests.test_review_loop import ReviewCase, rewrite, same, without_at

PATH = "driver.json"
BASE = {"project": ".", "human_only": [], "budget_usd": 1, "steps_per_night": 1}
LINE = "cannot start: driver.json's waive_earned_counts must be true or false"
WAIVED_2 = "level 2: waived count: 14 of 15 pull requests in a row merged without a change asked"
WAIVED_2_MET = WAIVED_2.replace("14 of 15", "15 of 15")
WAIVED_3 = (
    "level 3: waived count: 1 of 2 phases in a row at level 2 with no escape, no merge by hand and "
    "no step at level 1"
)
FIELDS = ["code", "lines", "sessions", "issues", "api"]


def said(out):
    # The stdout lines that say a waiver, in the order they were said.
    return [
        line for line in out.splitlines() if line.startswith(("level 2: waived", "level 3: waived"))
    ]


class WaiveCountsConfigTest(unittest.TestCase):
    def test_true_or_false(self):
        values = {"1": 1, '"true"': "true", "null": None, "[]": [], "true": True, "false": False}
        found = {
            name: config.problems(PATH, {**BASE, "waive_earned_counts": value})
            for name, value in values.items()
        }
        found["absent"] = config.problems(PATH, BASE)
        expected = {
            "1": [LINE],
            '"true"': [LINE],
            "null": [LINE],
            "[]": [LINE],
            "true": [],
            "false": [],
            "absent": [],
        }
        same(self, found, expected)


class WaiveCountsTest(ReviewCase, unittest.TestCase):
    # LevelInForceTest's helpers, and LevelStartTest's refusal, by assignment.
    box = level_in_force.LevelInForceTest.box
    hidden = level_in_force.LevelInForceTest.hidden
    run_steps = level_in_force.LevelInForceTest.run_steps
    holds = level_in_force.LevelInForceTest.holds
    seed = level_in_force.LevelInForceTest.seed
    starts = level_in_force.LevelInForceTest.starts
    case = level_in_force.LevelInForceTest.case
    on = level_in_force.LevelInForceTest.on
    switch_lines = level_in_force.LevelInForceTest.switch_lines
    refused = level_start.LevelStartTest.refused
    held = level_start.LevelStartTest.held

    def below(self, name, level=2):
        # The case at the level, the counts waived and a run log that counts 14; one run of `on`. added is
        # the step's start records the run wrote, not the reviewer's.
        self.case(name, b"", level=level)
        rewrite(self.folder / "driver.json", waive_earned_counts=True)
        self.seed(14)
        before = len(self.starts())
        code, out, err = self.on()
        added = [r for r in self.starts()[before:] if r.get("prefix") != "review"]
        return code, out, err, added

    def first_on(self):
        # The switch log's first record without its at, in a list; none when the log is empty.
        return [without_at(r) for r in self.switch_lines()[:1]]

    def test_level_2_starts_below_the_count(self):
        code, out, err, added = self.below("level_2_below")
        found = {
            "code": code,
            "refused": [line for line in err.splitlines() if line.startswith("cannot start")],
            "said": said(out),
            "on": self.first_on(),
            "sessions": len(added),
        }
        expected = {
            "code": 0,
            "refused": [],
            "said": [WAIVED_2],
            "on": [{"event": "on", "waived_counts": True}],
            "sessions": 1,
        }
        same(self, found, expected)

    def test_merges_below_the_count(self):
        self.below("merge_below")
        found = {
            "merges": self.gh_of("pr", "merge"),
            "waits": [r.get("line") for r in self.run_log() if r.get("event") == "level"],
        }
        same(self, found, {"merges": [PR_MERGE], "waits": []})

    def test_the_other_checks_still_refuse(self):
        # LevelStartTest.test_needs_review's set-up, the counts waived and 14 counted: only the review's line.
        self.box("waived_needs_review", run=[])
        self.reviewed()
        path = self.folder / "driver.json"
        spec = json.loads(path.read_bytes())
        spec.pop("review")
        path.write_bytes(json.dumps(spec).encode("utf-8"))
        rewrite(path, level=2, waive_earned_counts=True)
        self.holds()
        self.seed(14)
        found = dict(zip(FIELDS, self.refused()))
        same(self, found, dict(zip(FIELDS, (2, [LINE_REVIEW], 0, [], []))))

    def test_false_waives_nothing(self):
        # LevelStartTest.test_needs_the_count's set-up with the key false: the count's line, as before.
        self.box("false_needs_count", run=[])
        self.reviewed()
        rewrite(self.folder / "driver.json", level=2, waive_earned_counts=False)
        self.holds()
        self.seed(14)
        found = dict(zip(FIELDS, self.refused()))
        same(self, found, dict(zip(FIELDS, (2, [LINE_COUNT], 0, [], []))))

    def test_level_1_waives_nothing(self):
        _, out, _, _ = self.below("level_1_waives_nothing", level=1)
        found = {
            "said": said(out),
            "on": self.first_on(),
            "merges": self.gh_of("pr", "merge"),
        }
        same(self, found, {"said": [], "on": [{"event": "on"}], "merges": []})


class WaiveCountsLevel3Test(ReviewCase, unittest.TestCase):
    # Level3StartTest's helpers, and LevelInForceTest's switch log, by assignment.
    box = level_in_force.LevelInForceTest.box
    hidden = level_in_force.LevelInForceTest.hidden
    run_steps = level_in_force.LevelInForceTest.run_steps
    holds = level_in_force.LevelInForceTest.holds
    seed = level_in_force.LevelInForceTest.seed
    starts = level_in_force.LevelInForceTest.starts
    case = level_in_force.LevelInForceTest.case
    on = level_in_force.LevelInForceTest.on
    switch_lines = level_in_force.LevelInForceTest.switch_lines

    def test_level_3_starts_below_two_phases(self):
        # Level3StartTest.test_needs_two_phases's run log, which counts 15 and 1, with the counts waived.
        self.case("level_3_below", b"", level=3)
        rewrite(self.folder / "driver.json", waive_earned_counts=True)
        spans = escape.phase_spans()
        del spans[0]["level"]
        escape.seed_phases(self.state, spans)
        before = len(self.starts())
        _, out, err = self.on()
        added = [r for r in self.starts()[before:] if r.get("prefix") != "review"]
        found = {
            "refused": [line for line in err.splitlines() if line.startswith("cannot start")],
            "said": said(out),
            "on": [without_at(r) for r in self.switch_lines()[:1]],
            "level": [r.get("level", "none") for r in added],
            "merges": len(self.gh_of("pr", "merge")),
        }
        expected = {
            "refused": [],
            "said": [WAIVED_2_MET, WAIVED_3],
            "on": [{"event": "on", "waived_counts": True}],
            "level": [3],
            "merges": 1,
        }
        same(self, found, expected)

    def test_no_run_log_starts_at_0(self):
        # A new project's state folder holds no run log: both counts are said as 0, and the run starts.
        self.case("level_3_no_log", b"", level=3)
        rewrite(self.folder / "driver.json", waive_earned_counts=True)
        (self.state / "run.jsonl").unlink()
        _, out, err = self.on()
        found = {
            "refused": [line for line in err.splitlines() if line.startswith("cannot start")],
            "said": said(out),
            "on": [without_at(r) for r in self.switch_lines()[:1]],
            "sessions": len([r for r in self.starts() if r.get("prefix") != "review"]),
        }
        expected = {
            "refused": [],
            "said": [WAIVED_2.replace("14 of 15", "0 of 15"), WAIVED_3.replace("1 of 2", "0 of 2")],
            "on": [{"event": "on", "waived_counts": True}],
            "sessions": 1,
        }
        same(self, found, expected)


if __name__ == "__main__":
    unittest.main()
