"""Day 22, C22.19 (driver/lock.py release): on Windows os.remove raises PermissionError while
`status --watch` has the lock open, so release retries as replace does, and after the last try
leaves the lock for the next start's takeover."""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import lock
from driver.tests.test_once import write_lock
from driver.tests.test_review_loop import same


class ReleaseRetryTest(unittest.TestCase):
    def setUp(self):
        self.state = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.state, ignore_errors=True)

    def release(self, refusals):
        # One case: this process's lock, and an os.remove that raises PermissionError on its first
        # `refusals` calls. Returns (what release raised, the lock file left, the calls).
        write_lock(self.state, os.getpid())
        real_remove = os.remove
        calls = []

        def remove(target, *a, **k):
            calls.append(target)
            if len(calls) <= refusals:
                raise PermissionError(13, "in use")
            return real_remove(target, *a, **k)

        raised = None
        with (
            mock.patch("driver.lock.time.sleep"),
            mock.patch("driver.lock.os.remove", side_effect=remove),
        ):
            try:
                lock.release(str(self.state))
            except OSError as error:
                raised = type(error).__name__
        return raised, os.path.exists(lock.path(str(self.state))), len(calls)

    def test_release_retries_while_the_lock_is_open(self):
        once = self.release(1)
        always = self.release(10**6)
        same(self, (once, always), ((None, False, 2), (None, True, lock.REPLACE_TRIES)))


if __name__ == "__main__":
    unittest.main()
