"""Day 22's merge wait reads a pull request's state before its paths (driver/loop.py, wait_merge): C22.6.
A merged pull request ends the wait and main is pulled, an open one is still path-checked, and a closed
one parks as closed, whatever paths each touches. Each case is MergeWaitTest's scratch project."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# The module, not the class: a class imported by name, or a subclass of it, would have its tests
# collected here again.
from driver.tests import test_merge_wait as waits
from driver.tests.test_merge_wait import view
from driver.tests.test_review_loop import same
from driver.tests.test_tree import MERGE, recorded


class StateBeforePathsTest(unittest.TestCase):
    # MergeWaitTest's set-up and wait, by assignment.
    setUp = waits.MergeWaitTest.setUp
    build = waits.MergeWaitTest.build
    wait = waits.MergeWaitTest.wait

    def test_state_before_paths(self):
        # C22.6: each view touches plan.md; only the open one is parked for it.
        found = []
        for state in ("MERGED", "OPEN", "CLOSED"):
            self.build([view(state, paths=["plan.md"])])
            found.append((self.wait(["plan.md"]), recorded(self.root) == MERGE))
        same(
            self,
            found,
            [
                ((None, 0), True),
                (("park: #12 touches plan.md", 1), False),
                (("park: #12 was closed without a merge", 1), False),
            ],
        )


if __name__ == "__main__":
    unittest.main()
