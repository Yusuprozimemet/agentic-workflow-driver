"""The pull request's head is in the project's checkout before its review (S-review-head-fetched,
#399 item 7): the reviewer's own `git fetch` was refused on every review. The case is the
reviewer's own run, from tests/test_review_loop.py; its remote is the bare repository beside the
project, given a refs/pull/12/head as GitHub has one."""

import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import containers, review
from driver.tests import test_box_preflight as preflight
from driver.tests.test_dry_run import git
from driver.tests.test_merge_wait import view
from driver.tests.test_review_loop import HEAD, NONE_ONLY, ReviewCase


class ReviewHeadTest(ReviewCase, unittest.TestCase):
    # The same in-process driver run as ReviewLoopTest, in case on needs them.
    run_steps = preflight.BoxPreflightTest.run_steps
    hidden = preflight.BoxPreflightTest.hidden

    def told(self, head):
        # The run's exit code, the first words of what the prompt says of the head, and whether it
        # names the head for `git show`. Short and fixed, so a break's report replays the same.
        code, _, _ = self.on()
        prompts = [
            bytes.fromhex(call["stdin"]).decode("utf-8")
            for call in self.sessions()
            if "--agent" in call["args"]
        ]
        lines = [line for text in prompts for line in text.splitlines() if "checkout" in line]
        return code, [line.split(":")[0] for line in lines], f"git show {head}:" in "".join(lines)

    def test_head_is_fetched_before_the_review(self):
        self.review("head-fetched", [{"text": NONE_ONLY}])
        project, remote = self.folder / "project", self.folder / "remote.git"
        # A commit only the remote has, under the pull ref alone, and a tag on it.
        head = git(remote, "commit-tree", "main^{tree}", "-p", "main", "-m", "x").stdout.strip()
        git(remote, "update-ref", "refs/pull/12/head", head)
        git(remote, "tag", "on-the-head", head)
        # The project keeps a ref for each pull request, so the fetch moves one: a fetch after the
        # first snapshot would park the run as the reviewer's change.
        kept = "+refs/pull/*/head:refs/remotes/origin/pr/*"
        git(project, "config", "--add", "remote.origin.fetch", kept)
        self.reviewed(views=[view("OPEN", head=head), view("MERGED", head=head)])
        code, told, shown = self.told(head)
        self.assertEqual(["The commit is in this checkout"], told)
        self.assertEqual((0, True), (code, shown))
        self.assertEqual("commit", git(project, "cat-file", "-t", head).stdout.strip())
        self.assertEqual("", git(project, "tag", "--list").stdout.strip())

    def test_head_not_found_is_told_and_the_review_runs(self):
        # HEAD is no commit anywhere, and the remote has no pull ref: the fetch fails.
        self.review("head-absent", [{"text": NONE_ONLY}])
        code, told, shown = self.told(HEAD)
        self.assertEqual(["The commit is not in this checkout"], told)
        self.assertEqual((0, False), (code, shown))

    def test_a_fetch_that_hangs_is_stopped(self):
        # A git that finds no commit and never ends its fetch.
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder) / "git.py"
            program.write_bytes(
                b"import sys, time\ntime.sleep(20 if sys.argv[1] == 'fetch' else 0)\nsys.exit(1)\n"
            )
            fake = (sys.executable, str(program))
            with mock.patch.object(containers, "BOUND_SECONDS", 1):
                began = time.monotonic()
                here = review.fetched(folder, 12, HEAD, git=fake)
                took = time.monotonic() - began
        self.assertEqual((False, True), (here, took < 15))


if __name__ == "__main__":
    unittest.main()
