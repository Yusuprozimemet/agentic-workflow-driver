"""gh_list survives one failed gh call, and when gh fails for good it says what gh said.

The Dashboard build on #342's merge stopped on a `gh run list` that exited 1 once and passed on
the re-run; the log held only "returned non-zero exit status 1", because gh's stderr was dropped.
"""

import contextlib
import io
import os
import subprocess
import sys
import unittest
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "dashboard", "build"))
import pipeline  # noqa: F401  importing it puts the pipeline's three folders on the path
import spec_drift_git


def failed(stderr="HTTP 502: Bad Gateway"):
    return subprocess.CalledProcessError(1, ["gh"], output="", stderr=stderr)


def answered(stdout):
    return subprocess.CompletedProcess(["gh"], 0, stdout=stdout, stderr="")


class GhListRetryTest(unittest.TestCase):
    def setUp(self):
        sleep = mock.patch("time.sleep")
        self.sleep = sleep.start()
        self.addCleanup(sleep.stop)

    def gh_list(self, outcomes, **kw):
        """gh_list over gh calls that give `outcomes` in turn: (items or the error, calls, stderr)."""
        err = io.StringIO()
        with (
            mock.patch.object(spec_drift_git.subprocess, "run", side_effect=outcomes) as run,
            contextlib.redirect_stderr(err),
        ):
            try:
                got = spec_drift_git.gh_list(10, "run", "list", **kw)
            except subprocess.CalledProcessError as e:
                got = e
        return got, run.call_count, err.getvalue()

    def test_one_failure_is_retried_after_the_pause(self):
        got, calls, err = self.gh_list([failed(), answered('[{"a": 1}]')])
        self.assertEqual(got, [{"a": 1}])
        self.assertEqual(calls, 2)
        self.sleep.assert_called_once_with(spec_drift_git.RETRY_PAUSE)
        self.assertIn("gh run list failed (HTTP 502: Bad Gateway); trying again", err)

    def test_two_failures_raise_and_name_what_gh_said(self):
        got, calls, err = self.gh_list([failed(), failed()])
        self.assertIsInstance(got, subprocess.CalledProcessError)
        self.assertEqual(calls, 2)
        self.assertEqual(err.count("gh run list failed (HTTP 502: Bad Gateway)"), 2)

    def test_one_try_is_one_call_and_no_pause(self):
        got, calls, err = self.gh_list([failed(stderr="")], tries=1)
        self.assertIsInstance(got, subprocess.CalledProcessError)
        self.assertEqual(calls, 1)
        self.sleep.assert_not_called()
        self.assertIn("gh run list failed (no message)", err)


if __name__ == "__main__":
    unittest.main()
