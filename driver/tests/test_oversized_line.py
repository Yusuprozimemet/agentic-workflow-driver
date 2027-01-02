"""The driver reads an Oversized: line as CI's size check does, in any case and after spaces
(driver/loop.py, gated): specs/changes/oversized-any-case.md."""

import importlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_merge_settings as settings

LOWER = "text\n  oversized: 500 lines"


class OversizedLineTest(unittest.TestCase):
    def parks(self, body):
        return importlib.import_module("driver.loop").gated(["driver/once.py"], body, ["docs/"], 12)

    def test_any_case_parks(self):
        bodies = [
            "oversized: yes",
            "OVERSIZED: yes",
            "text\r\noversized: yes\r\n",
            "  Oversized: yes",
            "text\n\n\tOverSized: yes",
        ]
        parked = [self.parks(body) == settings.PARK_OVERSIZED for body in bodies]
        self.assertEqual(parked, [True] * 5)

    def test_other_lines_pass(self):
        bodies = [
            "this is not oversized: at all",
            "- oversized: in a list",
            "not-oversized: yes",
            "oversized, yes",
            "",
        ]
        parked = [self.parks(body) is not None for body in bodies]
        self.assertEqual(parked, [False] * 5)


class OversizedMergeTest(unittest.TestCase):
    # MergeSettingsTest's harness, without its tests: those run in their own file.
    direct = settings.MergeSettingsTest.direct
    check = settings.MergeSettingsTest.check

    def test_lower_case_parks_at_level_2(self):
        given = {"views": settings.opened(body=LOWER)}
        self.check({"lower": (given, ((settings.PARK_OVERSIZED, 1, settings.PARKED), [], []))})

    def test_setting_lifts_lower_case(self):
        on = {"merge_oversized": True}
        given = {"views": settings.opened(body=LOWER), "settings": {**on, "merge_protected": []}}
        want = ((None, 0, {}), [True], [{"by": "driver", "settings": on}])
        self.check({"lower": (given, want)})


if __name__ == "__main__":
    unittest.main()
