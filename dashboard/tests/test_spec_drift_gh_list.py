"""gh_list survives one failed gh call, and when gh fails twice it says what gh said.

The Dashboard build on #342's merge stopped on a `gh run list` that exited 1 once and passed on
the re-run; the log held only "returned non-zero exit status 1", because gh's stderr was dropped.
"""

import os
import subprocess
import sys
import unittest
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "dashboard", "build"))
import pipeline  # noqa: F401  importing it puts the pipeline's three folders on the path
import spec_drift_git


def failed():
    return subprocess.CalledProcessError(1, ["gh"], output="", stderr="HTTP 502: Bad Gateway")


def answered(stdout):
    return subprocess.CompletedProcess(["gh"], 0, stdout=stdout, stderr="")


class GhListRetryTest(unittest.TestCase):
    def setUp(self):
        sleep = mock.patch("time.sleep")
        self.sleep = sleep.start()
        self.addCleanup(sleep.stop)

    def test_one_failure_is_retried(self):
        with mock.patch.object(
            spec_drift_git.subprocess, "run", side_effect=[failed(), answered('[{"a": 1}]')]
        ) as run:
            items = spec_drift_git.gh_list(10, "run", "list")
        self.assertEqual(items, [{"a": 1}])
        self.assertEqual(run.call_count, 2)

    def test_two_failures_name_what_gh_said(self):
        with (
            mock.patch.object(
                spec_drift_git.subprocess, "run", side_effect=[failed(), failed()]
            ) as run,
            self.assertRaises(SystemExit) as stop,
        ):
            spec_drift_git.gh_list(10, "run", "list")
        self.assertEqual(run.call_count, 2)
        self.assertIn("HTTP 502: Bad Gateway", str(stop.exception.code))
        self.assertIn("gh run list", str(stop.exception.code))


if __name__ == "__main__":
    unittest.main()
