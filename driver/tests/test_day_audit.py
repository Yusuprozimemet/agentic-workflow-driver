"""Day 17 Track A, P37: a spec step whose audit found nothing parks with a fixed line (C17.2), and
`status` counts those parks (C17.3)."""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.test_dry_run import START, drift_of
from driver.tests.test_github import fake_gh
from driver.tests.test_once import driver_copy, once
from driver.tests.test_once_park_issues import CLOSE, build, created_bodies, parked_issues
from driver.tests.test_review_loop import same
from driver.tests.test_status import T1, T2, T3, encode, end, start

RULE = '- On a spec step, when your audit of the spec against the code found nothing to fix, open no pull request and end the last reply with exactly "PARK: the audit found nothing".'
AFTER_PR = "- After you open the step's pull request"
FOUND = "park: the session parked: the audit found nothing"
COUNT = "audits with no findings"


def found_park(session, at):
    return {
        "event": "park",
        "at": at,
        "step": START,
        "line": f"{FOUND} (session `{session}`)",
    }


class DayAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        cls.copy = driver_copy(cls.root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def folder_of(self, name):
        folder = Path(self.root) / name
        folder.mkdir()
        return folder

    def test_session_rule(self):
        # C17.2: the rules tell a spec step's session to park with a fixed line when its audit found
        # nothing, right after the after-PR line; once already parks on that line, with an issue
        # that names the same spec step as the next one.
        lines = (ROOT / "driver" / "rules" / "session.md").read_bytes().decode("utf-8").splitlines()
        rule = [i for i, line in enumerate(lines) if line == RULE]
        after_pr = [i for i, line in enumerate(lines) if line.startswith(AFTER_PR)]
        rule_index_is_after_pr = (
            len(rule) == 1 and len(after_pr) == 1 and rule[0] == after_pr[0] + 1
        )

        folder = self.folder_of("session_rule")
        result = {
            "type": "result",
            "is_error": False,
            "result": "Read the spec against the code.\n\nPARK: the audit found nothing\n",
        }
        flags = build(folder, drift=drift_of(START), result=result)
        code, out, err = once(self.copy, *flags)
        line = out.strip()
        # The session id is a uuid: matched by its shape, never printed.
        line_matches = (
            re.fullmatch(
                r"park: the session parked: the audit found nothing \(session `[0-9a-f-]{36}`\)",
                line,
            )
            is not None
        )
        bodies = [body for body in created_bodies(folder) if CLOSE in body]
        body = bodies[0] if bodies else ""
        same(
            self,
            (
                len(rule),
                rule_index_is_after_pr,
                line_matches,
                [(issue["title"] == line, issue["labels"]) for issue in parked_issues(folder)],
                ("step: " + START) in body.splitlines(),
                code,
                err,
            ),
            (1, True, True, [(True, ["parked"])], True, 1, ""),
        )

    def status(self, folder, records):
        # run-steps.py status on a run log of the given records, with a fake gh that holds no issue.
        project, state, gh_dir = folder / "project", folder / "state", folder / "gh"
        for path in (project, state, gh_dir):
            path.mkdir()
        (state / "run.jsonl").write_bytes(b"".join(encode(record) for record in records))
        gh = fake_gh(gh_dir, issues=[])
        return subprocess.run(
            [
                sys.executable,
                str(ROOT / "run-steps.py"),
                "status",
                "--project",
                str(project),
                "--state",
                str(state),
                "--gh",
                gh,
            ],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )

    def test_status_counts_found_nothing(self):
        # C17.3: status counts the parks of an audit that found nothing, after the parks block, and
        # prints no line when there are none.
        done_a = self.status(
            self.folder_of("status_a"),
            [
                start("s1", START, T1),
                found_park("s1", T1),
                start("s2", START, T2),
                found_park("s2", T2),
                start("s3", START, T3),
                {
                    "event": "park",
                    "at": T3,
                    "step": START,
                    "line": "park: the session parked: needs a decision (session `s3`)",
                },
            ],
        )
        done_b = self.status(
            self.folder_of("status_b"),
            [start("s1", START, T1), end("s1", "opened: #20", 0.25, 0)],
        )
        found_a = [line for line in done_a.stdout.splitlines() if line.startswith(COUNT)]
        found_b = [line for line in done_b.stdout.splitlines() if line.startswith(COUNT)]
        lines = done_a.stdout.splitlines()
        self.assertIn("parks by reason:", lines)
        # Right after the parks block: the header, then its indented "  <n> <reason>" lines. True when
        # the count line is missing, so the base's red is field 0 alone.
        block_end = lines.index("parks by reason:") + 1
        while block_end < len(lines) and lines[block_end].startswith("  "):
            block_end += 1
        after = all(i == block_end for i, line in enumerate(lines) if line.startswith(COUNT))
        same(
            self,
            (found_a, found_b, after, (done_a.returncode, done_b.returncode)),
            (["audits with no findings: 2 of a Day's spec"], [], True, (0, 0)),
        )


if __name__ == "__main__":
    unittest.main()
