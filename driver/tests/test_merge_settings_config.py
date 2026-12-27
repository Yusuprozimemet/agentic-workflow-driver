"""Day 26's two merge settings in driver.json, merge_oversized and merge_protected: C26.1's check in
config.problems, C26.2's lines and switch log fields in `on`, and C26.3's silence when nothing is in
force. Each `on` case is LevelInForceTest's set-up with the keys added."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import config

# The module, not the class: a class imported by name would have its tests collected here again.
from driver.tests import test_level_in_force as level_in_force
from driver.tests.test_review_loop import ReviewCase, rewrite, same, without_at

PATH = "driver.json"
BASE = {"project": ".", "human_only": [], "budget_usd": 1, "steps_per_night": 1}
OVERSIZED = "cannot start: driver.json's merge_oversized must be true or false"
PROTECTED = (
    "cannot start: driver.json's merge_protected must be a list of files, each once and as git "
    "writes its path: no folder, no plan.md"
)
PATHS = ["docs/kit.md", ".github/workflows/ci.yml"]
SAID_OVERSIZED = "merge_oversized: a pull request that carries Oversized: is merged with no park"
SAID_KIT = "merge_protected: a change to `docs/kit.md` is merged with no park"
SAID_CI = "merge_protected: a change to `.github/workflows/ci.yml` is merged with no park"


class MergeSettingsConfigTest(unittest.TestCase):
    def test_oversized_true_or_false(self):
        values = {"1": 1, '"true"': "true", "null": None, "[]": [], "true": True, "false": False}
        found = {
            name: config.problems(PATH, {**BASE, "merge_oversized": value})
            for name, value in values.items()
        }
        found["absent"] = config.problems(PATH, BASE)
        expected = {
            "1": [OVERSIZED],
            '"true"': [OVERSIZED],
            "null": [OVERSIZED],
            "[]": [OVERSIZED],
            "true": [],
            "false": [],
            "absent": [],
        }
        same(self, found, expected)

    def test_protected_lists_files(self):
        # A project on disk that holds a folder docs; each key a short name, never the path itself, so a
        # break's report holds no path.
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        (folder / "docs").mkdir()
        base = {**BASE, "project": str(folder)}
        bad = {
            "a string": "docs/kit.md",
            "null": None,
            "a number": [1],
            "empty": [""],
            "a slash at the end": ["docs/"],
            "a folder on disk": ["docs"],
            "plan": ["plan.md"],
            "a dot first": ["./docs/kit.md"],
            "dot dot inside": ["docs/../plan.md"],
            "two slashes": ["docs//kit.md"],
            "dot dot first": ["../x"],
            "a dot": ["."],
            "a backslash": ["docs\\kit.md"],
            "a slash first": ["/docs/kit.md"],
            "twice": ["docs/kit.md", "docs/kit.md"],
        }
        good = {"none": [], "one": ["docs/kit.md"], "two": PATHS}
        found = {
            name: config.problems(PATH, {**base, "merge_protected": value})
            for name, value in {**bad, **good}.items()
        }
        found["absent"] = config.problems(PATH, base)
        no_project = {key: value for key, value in BASE.items() if key != "project"}
        found["no project"] = config.problems(PATH, {**no_project, "merge_protected": PATHS[:1]})
        found["project 3"] = config.problems(
            PATH, {**BASE, "project": 3, "merge_protected": PATHS[:1]}
        )
        # With no project on disk the folder check cannot refuse these two: their names must.
        gone = {**BASE, "project": str(folder / "gone")}
        for name, value in {"a dot, no folder": ["."], "two dots, no folder": [".."]}.items():
            bad[name] = value
            found[name] = config.problems(PATH, {**gone, "merge_protected": value})
        # The project read from the config's own folder: the line holds that path, so only its count.
        beside = str(folder / "driver.json")
        found["relative folder"] = len(
            config.problems(beside, {**BASE, "merge_protected": ["docs"]})
        )
        expected = {name: [PROTECTED] for name in bad}
        expected.update({name: [] for name in good})
        expected["absent"] = []
        expected["no project"] = ["cannot start: driver.json has no project"]
        expected["project 3"] = ["cannot start: driver.json's project must be a path"]
        expected["relative folder"] = 1
        same(self, found, expected)


class MergeSettingsSaidTest(ReviewCase, unittest.TestCase):
    # LevelInForceTest's helpers by assignment, as WaiveCountsLevel3Test takes them.
    box = level_in_force.LevelInForceTest.box
    hidden = level_in_force.LevelInForceTest.hidden
    run_steps = level_in_force.LevelInForceTest.run_steps
    holds = level_in_force.LevelInForceTest.holds
    seed = level_in_force.LevelInForceTest.seed
    starts = level_in_force.LevelInForceTest.starts
    case = level_in_force.LevelInForceTest.case
    on = level_in_force.LevelInForceTest.on
    switch_lines = level_in_force.LevelInForceTest.switch_lines

    def said(self, name, switches=b"", level=2, **keys):
        # One run of `on` with the keys in driver.json. Returns the lines said before the opened: line
        # that begin merge_ (all of them when nothing opened), the switch log's last on record without
        # its at, and whether an opened: line was there.
        self.case(name, switches, level=level)
        if keys:
            rewrite(self.folder / "driver.json", **keys)
        _, out, _ = self.on()
        lines = out.splitlines()
        opened = [i for i, line in enumerate(lines) if line.startswith("opened:")]
        before = lines[: opened[0]] if opened else lines
        ons = [without_at(r) for r in self.switch_lines() if r.get("event") == "on"]
        return (
            [line for line in before if line.startswith("merge_")],
            ons[-1] if ons else None,
            bool(opened),
        )

    def test_level_2(self):
        said, record, _ = self.said("merge_level_2", merge_oversized=True, merge_protected=PATHS)
        found = {"said": said, "on": record}
        expected = {
            "said": [SAID_OVERSIZED, SAID_KIT, SAID_CI],
            "on": {"event": "on", "merge_oversized": True, "merge_protected": PATHS},
        }
        same(self, found, expected)

    def test_level_3(self):
        said, record, _ = self.said(
            "merge_level_3",
            level=3,
            waive_earned_counts=True,
            merge_oversized=True,
            merge_protected=PATHS,
        )
        found = {"said": said, "on": record}
        expected = {
            "said": [SAID_OVERSIZED, SAID_KIT, SAID_CI],
            "on": {
                "event": "on",
                "waived_counts": True,
                "merge_oversized": True,
                "merge_protected": PATHS,
            },
        }
        same(self, found, expected)

    def test_one_setting(self):
        oversized = self.said("merge_oversized_alone", merge_oversized=True)[:2]
        protected = self.said("merge_protected_alone", merge_protected=PATHS)[:2]
        found = {"oversized": oversized, "protected": protected}
        expected = {
            "oversized": ([SAID_OVERSIZED], {"event": "on", "merge_oversized": True}),
            "protected": ([SAID_KIT, SAID_CI], {"event": "on", "merge_protected": PATHS}),
        }
        same(self, found, expected)

    def test_nothing_in_force(self):
        # C26.3: (a) both absent, (b) both off, (c) both on at level 1, (d) both on at driver.json's level
        # 2 while the switch log holds the level at 1. The run gets past the start each time.
        both = {"merge_oversized": True, "merge_protected": PATHS}
        lowered = level_in_force.lines_of(level_in_force.LOWERING)
        found = {
            "a": self.said("merge_absent"),
            "b": self.said("merge_off", merge_oversized=False, merge_protected=[]),
            "c": self.said("merge_level_1", level=1, **both),
            "d": self.said("merge_lowered", switches=lowered, **both),
        }
        nothing = ([], {"event": "on"}, True)
        same(self, found, {name: nothing for name in "abcd"})


if __name__ == "__main__":
    unittest.main()
