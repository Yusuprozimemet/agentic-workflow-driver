"""Day 25 Track D: the time from a merge seen to the next step's start, counted from the run log
(C25.17). driver.runlog is imported inside each test and gaps read from it, so this file loads on
the code before it and each test fails for the missing function alone."""

import datetime
import importlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

T = datetime.datetime(2026, 12, 1, 9, 0, 0)


class GapsTest(unittest.TestCase):
    def test_gaps_from_a_planted_log(self):
        # C25.17: a review or audit start between does not end the gap, a park does, and a start
        # that names another issue than the last step's is another run's.
        runlog = importlib.import_module("driver.runlog")

        def line(event, seconds, prefix=None, issue=None):
            record = {
                "event": event,
                "at": (T + datetime.timedelta(seconds=seconds)).strftime(runlog.STAMP),
            }
            if prefix is not None:
                record["prefix"] = prefix
            if issue is not None:
                record["issue"] = issue
            return record

        records = [
            line("start", -600, "day-01/track-a", 3),
            line("merged", 0),
            line("start", 20, "review", 3),
            line("start", 95, "day-01/track-b", 3),
            line("merged", 1000),
            line("park", 1010),
            line("start", 1100, "day-01/track-c", 3),
            line("merged", 2000),
            line("start", 2050, "audit"),
            line("start", 2130, "day-01/track-d", 3),
            line("merged", 3000),
            line("start", 3060, "day-02/track-a", 4),
            line("merged", 4000),
        ]
        self.assertEqual(runlog.gaps(records), [95, 130])

    def test_day_24s_gaps(self):
        # C25.17: the trial's log of Day 24 gives its two gaps, 8 min 28 s and 8 min 32 s.
        runlog = importlib.import_module("driver.runlog")
        text = (ROOT / "docs" / "trial" / "run-24.jsonl").read_bytes().decode("utf-8")
        records = [json.loads(line) for line in text.splitlines() if line.strip()]
        self.assertEqual(runlog.gaps(records), [508, 512])


if __name__ == "__main__":
    unittest.main()
