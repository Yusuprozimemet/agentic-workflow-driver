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

    def github(self, firsts, remotes="origin\n"):
        """github() where `gh repo view` gives `firsts` in turn, `git remote` lists `remotes`, each
        count call gives 1 and each list one pull request of the owner's: ("refused" for a stopped
        build, "no remote" for the page from git alone, or "read"; what it returned or the refusal;
        repo view calls; stderr)."""
        firsts, views, err = list(firsts), [], io.StringIO()

        def gh(args, **kw):
            if args[0] == "git":
                return answered(remotes)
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
        refused, no_remote = isinstance(got, SystemExit), got == ([], [], spec_drift_git.NO_REMOTE)
        note = "refused" if refused else "no remote" if no_remote else "read"
        return note, got, len(views), err.getvalue()

    def test_a_call_that_fails_twice_stops_the_build_with_what_gh_said(self):
        note, got, views, _ = self.github([failed("HTTP 401: Bad credentials")] * 2)
        self.assertEqual(
            (note, views), ("refused", 2), "a failed call was read as no GitHub remote"
        )
        self.assertIn("HTTP 401: Bad credentials", str(got))
        self.sleep.assert_called_once_with(spec_drift_git.RETRY_PAUSE)
        note, got, _, err = self.github([failed("")] * 2)
        self.assertEqual(note, "refused")
        self.assertIn("gh repo view failed twice (no message)", str(got))
        self.assertIn("gh repo view failed (no message); trying again", err)

    def test_one_failure_then_an_answer_reads_the_pull_requests(self):
        note, got, views, err = self.github([failed(), answered("me\n")])
        self.assertEqual((note, views), ("read", 2), "a failed call was read as no GitHub remote")
        self.assertEqual(([p["number"] for p in got[0]], got[1:]), ([1], ([], None)))
        self.assertIn("gh repo view failed (HTTP 502: Bad Gateway); trying again", err)

    def test_ghs_two_no_remote_answers_give_the_note_and_no_second_call(self):
        other_host = (
            "none of the git remotes configured for this repository point to a known GitHub host. "
            "To tell gh about a new GitHub host, please use `gh auth login`"
        )
        for said in ("no git remotes found", other_host):
            note, _, views, _ = self.github([failed(said)] * 2)
            self.assertEqual((note, views), ("no remote", 1), said[:20])
        self.sleep.assert_not_called()

    def test_without_a_login_git_says_whether_there_is_a_remote(self):
        # gh asks for a login before it looks at the remotes (gh 2.93.0), so its words do not say
        # which it is: a checkout git lists no remote for still gets its page from git alone.
        login = "To get started with GitHub CLI, please run:  gh auth login"
        note, _, views, _ = self.github([failed(login)] * 2, remotes="")
        self.assertEqual((note, views), ("no remote", 1))
        note, _, views, _ = self.github([failed(login)] * 2)
        self.assertEqual((note, views), ("refused", 2))


if __name__ == "__main__":
    unittest.main()
