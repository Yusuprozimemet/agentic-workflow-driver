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


class GithubFirstCallTest(unittest.TestCase):
    """github(): only gh's own "no GitHub remote" answers give a page from git alone. Any other
    failure of `gh repo view` (a bad token, a rate limit, a server error) was read the same way,
    and the build published a page with no pull requests (D2, #374)."""

    def setUp(self):
        sleep = mock.patch("time.sleep")
        self.sleep = sleep.start()
        self.addCleanup(sleep.stop)

    def github(self, firsts):
        """github() where `gh repo view` gives `firsts` in turn, each count call 1 and each list
        one pull request of the owner's: (what it returned or the refusal, repo view calls, stderr)."""
        firsts, views, err = list(firsts), [], io.StringIO()

        def gh(args, **kw):
            if tuple(args[1:3]) == ("repo", "view"):
                views.append(args)
                out = firsts.pop(0)
                if isinstance(out, Exception):
                    raise out
                return out
            if tuple(args[1:]) in (spec_drift_git.NEWEST_PR, spec_drift_git.TOTAL_RUNS):
                return answered("1")
            return answered(
                '[{"number": 1, "author": {"login": "me"}}]' if args[1] == "pr" else "[]"
            )

        with (
            mock.patch.object(spec_drift_git.subprocess, "run", side_effect=gh),
            contextlib.redirect_stderr(err),
        ):
            try:
                got = spec_drift_git.github()
            except SystemExit as e:
                got = e
        return got, len(views), err.getvalue()

    def test_a_call_that_fails_twice_stops_the_build_with_what_gh_said(self):
        got, views, _ = self.github([failed("HTTP 401: Bad credentials")] * 2)
        self.assertIsInstance(got, SystemExit, "a failed call was read as no GitHub remote")
        self.assertIn("HTTP 401: Bad credentials", str(got))
        self.assertEqual(views, 2)
        self.sleep.assert_called_once_with(spec_drift_git.RETRY_PAUSE)

    def test_one_failure_then_an_answer_reads_the_pull_requests(self):
        got, views, err = self.github([failed(), answered("me\n")])
        self.assertEqual(views, 2, "a failed call was read as no GitHub remote")
        self.assertEqual(([p["number"] for p in got[0]], got[1:]), ([1], ([], None)))
        self.assertIn("gh repo view failed (HTTP 502: Bad Gateway); trying again", err)

    def test_ghs_two_no_remote_answers_give_the_note_and_no_second_call(self):
        other_host = (
            "none of the git remotes configured for this repository point to a known GitHub host. "
            "To tell gh about a new GitHub host, please use `gh auth login`"
        )
        for said in ("no git remotes found", other_host):
            got, views, _ = self.github([failed(said)])
            note = got[2] if isinstance(got, tuple) else "refused"
            self.assertEqual((note == spec_drift_git.NO_REMOTE, views), (True, 1), said[:20])
        self.sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
