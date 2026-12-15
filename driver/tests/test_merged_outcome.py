"""Day 22's merged pull request (driver/github.py step_prs, driver/once.py outcome, driver/loop.py steps):
C22.4 and C22.5. A pull request of the step merged at or after its session's start is the session's,
and `on` takes it to the merge wait with no check wait and no review; one merged during a fix too."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import once
from driver.tests.fake_review import fake_review
from driver.tests.test_dry_run import clone, commit_file, git
from driver.tests.test_github import JOB, fake_gh, read_calls
from driver.tests.test_merge_wait import view
from driver.tests.test_on import GREEN, RED, OnCase
from driver.tests.test_once import DASHED, STEP_PR
from driver.tests.test_review_loop import BLOCKER_ONLY, HEAD, NIGHT, rewrite, same, value_of

SINCE = "2026-12-14T10:00:00Z"
RESULT = json.dumps({"type": "result", "is_error": False, "result": "done"})
NO_PR = "park: the session ended with no pull request and no PARK line (session `S`)"
OPENED = "opened: #5 from `day-01/track-a-x`"
PENDING = {"code": 8, "out": [{"name": "tests", "bucket": "pending", "link": JOB}]}
LATER = "2999-01-01T00:00:00Z"
# The resumed session's do: #5 merged, the only state the fake gh gives it from then on.
MERGED_IN_FIX = (
    'if "--resume" in args:\n'
    '    gh_file = folder.parent / "gh" / "fake.json"\n'
    "    gh_spec = json.loads(gh_file.read_bytes())\n"
    '    gh_spec["prs"] = [{**pr, "state": "MERGED", "mergedAt": "' + LATER + '"}'
    ' for pr in gh_spec["prs"]]\n'
    '    gh_spec["views"] = [' + json.dumps(view("MERGED", head=HEAD)) + "]\n"
    '    gh_file.write_bytes(json.dumps(gh_spec).encode("utf-8"))\n'
)


class OutcomeMergedTest(unittest.TestCase):
    def test_merged_before_end(self):
        # C22.4: #5 merged at the start's at, open, closed, then merged a second before the start.
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        gh = fake_gh(folder, prs=[STEP_PR])
        cases = [
            {"state": "MERGED", "mergedAt": SINCE},
            {"state": "OPEN"},
            {"state": "CLOSED"},
            {"state": "MERGED", "mergedAt": "2026-12-14T09:59:59Z"},
        ]
        found = []
        for case in cases:
            rewrite(folder / "fake.json", prs=[{**STEP_PR, **case}])
            found.append(once.outcome(RESULT, 0, "S", str(folder), gh, DASHED, since=SINCE))
        same(self, found, [(OPENED, 0), (OPENED, 0), (NO_PR, 1), (NO_PR, 1)])
        # The merged read is made only when no open pull request is the step's.
        states = [
            value_of(call, "--state") for call in read_calls(folder) if call[:2] == ["pr", "list"]
        ]
        same(self, states, ["open", "merged", "open", "open", "merged", "open", "merged"])


class MergedLoopTest(OnCase, unittest.TestCase):
    def run_on(self, timeout=120):
        # One `on`, bounded: a run that polls for ever gives ("timed out", "", 0), not a hung test.
        try:
            done = subprocess.run(
                [sys.executable, str(self.copy / "run-steps.py"), "on", *self.flags],
                capture_output=True,
                check=False,
                timeout=timeout,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
        except subprocess.TimeoutExpired:
            return "timed out", "", 0
        lines = done.stdout.decode("utf-8").splitlines()
        return done.returncode, lines[-1] if lines else "", len(self.gh_of("pr", "checks"))

    def test_merged_goes_to_wait_merge(self):
        # C22.5: the session leaves #5 merged, the checkout on its branch and main moved on the origin.
        self.build("merged", steps=1)
        project = self.folder / "project"
        ahead = clone(project, "ahead")
        commit_file(ahead, "merged.txt")
        do = (
            "import subprocess\n"
            f"subprocess.run(['git', 'push', 'origin', 'main'], cwd={str(ahead)!r}, check=True, "
            "capture_output=True)\n"
            "subprocess.run(['git', 'switch', '-c', 'day-01/track-a-x'], "
            f"cwd={str(project)!r}, check=True, capture_output=True)\n"
        )
        rewrite(self.folder / "claude" / "fake.json", do=do)
        rewrite(self.folder / "driver.json", review=True)
        merged = {**STEP_PR, "state": "MERGED", "mergedAt": LATER}
        rewrite(self.folder / "gh" / "fake.json", prs=[merged], views=[view("MERGED")])
        code, last, checks = self.run_on()
        reviewers = [c for c in self.sessions() if value_of(c["args"], "--agent") == "reviewer"]
        local = git(project, "rev-parse", "main").stdout.strip()
        origin = git(self.folder, "--git-dir", "remote.git", "rev-parse", "main").stdout.strip()
        same(self, (code, last, checks, len(reviewers), local == origin), (0, NIGHT, 0, 0, True))

    def test_merged_in_a_fix(self):
        # Red checks, then a reviewer's blocker: each resumed session leaves #5 merged, and the checks
        # answer pending from then on, so only the merge wait ends the run.
        found = []
        self.build("fix_red", steps=1, checks=[RED, PENDING], do=MERGED_IN_FIX)
        found.append(self.run_on(timeout=60))
        self.build("fix_blocker", steps=1, checks=[GREEN, PENDING])
        fake_review(self.folder / "claude", [{"text": BLOCKER_ONLY}], do=MERGED_IN_FIX)
        rewrite(self.folder / "driver.json", review=True)
        rewrite(self.folder / "gh" / "fake.json", views=[view("OPEN", head=HEAD)])
        found.append(self.run_on(timeout=60))
        same(self, found, [(0, NIGHT, 1), (0, NIGHT, 1)])


if __name__ == "__main__":
    unittest.main()
