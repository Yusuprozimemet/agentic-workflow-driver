"""Day 22, C22.18 (driver/review.py run): a pull request found open at a run's start goes to the
reviewer with no step session, so no step's start has made the folders the container mounts; the
reviewer's run makes them. The class inherits ReviewBoxTest's test_reviewer_in_the_container."""

import json
import os
import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import once
from driver.tests import test_review_loop
from driver.tests.test_dry_run import drift_of
from driver.tests.test_once import DASHED
from driver.tests.test_review_loop import BLOCKER_ONLY, R, same


# Imported by its module, so unittest does not collect ReviewBoxTest here a second time.
class ReviewFoundBoxTest(test_review_loop.ReviewBoxTest):
    def test_reviewer_folders_exist_at_start(self):
        # #12 is open at the start, so `on` waits on it and sends it to the reviewer: no step runs.
        build = self.build
        self.build = lambda name, **kw: build(name, drift=drift_of(DASHED, open_prs=(12,)), **kw)
        answer = json.dumps(
            {"type": "result", "is_error": False, "result": BLOCKER_ONLY, "session_id": R}
        )
        self.box("found", run=[{"tail": ["--session-id", R], "stdout": answer}], steps=1)
        self.reviewed()
        refusals, claude = self.state / "refusals", self.state / "claude"
        self.assertFalse(refusals.exists() or claude.exists())
        seen = []
        real = once.run_session

        def spy(*a, **k):
            seen.append((os.path.isdir(refusals), os.path.isdir(claude)))
            return real(*a, **k)

        with (
            mock.patch("uuid.uuid4", return_value=uuid.UUID(R)),
            mock.patch("driver.once.run_session", side_effect=spy),
        ):
            self.run_steps("on")
        same(self, seen, [(True, True)])


if __name__ == "__main__":
    unittest.main()
