"""A pull request that leaves fewer tests than its base had is refused (S-checks-that-refuse.2, .3).

Each test builds a scratch git repository whose base commit holds this checkout's
dashboard/config.json and one test file of two tests in each of three test folders, changes it on a
branch, and runs this checkout's tooling/gates/invariants.py over the branch as a subprocess. The
rule it reads is the config's `test_count`: a deleted test fails "Frozen files stay unedited", a
moved file or an edited test does not.
"""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / "tooling" / "gates" / "invariants.py"
CONFIG = "dashboard/config.json"
DRIVER = "driver/tests/test_one.py"
DASHBOARD = "dashboard/tests/dashboard_page/test_two.py"
TOOLING = "tooling/tests/gates/test_three.py"
TWO_TESTS = (
    b"import unittest\n\n\n"
    b"class SomeTest(unittest.TestCase):\n"
    b"    def test_first(self):\n"
    b"        self.assertTrue(True)\n\n"
    b"    def test_second(self):\n"
    b"        self.assertTrue(True)\n"
)
DROPPED = "test count dropped: 6 where the branch left the base, 5 at head"


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def write(repo, path, data):
    full = os.path.join(repo, *path.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as f:
        f.write(data)


class LostTestsTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.repo = self.folder.name
        git(self.repo, "init", "-q", "-b", "main")
        # Renames are only 100 when git does not rewrite line endings on checkout (Windows).
        git(self.repo, "config", "core.autocrlf", "false")
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.com")
        git(self.repo, "config", "commit.gpgsign", "false")
        config = (ROOT / CONFIG).read_bytes().replace(b"\r\n", b"\n")
        write(self.repo, CONFIG, config)
        for path in (DRIVER, DASHBOARD, TOOLING):
            write(self.repo, path, TWO_TESTS)
        self.commit("base")

    def tearDown(self):
        self.folder.cleanup()

    def commit(self, message):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", message)

    def run_script(self):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "main", "change"],
            cwd=self.repo,
            capture_output=True,
            check=False,
            text=True,
            encoding="utf-8",
        )

    def test_a_deleted_test_is_refused(self):
        # S-checks-that-refuse.2: a plain loop, which stops at the first folder that fails, with
        # driver/tests last: a rule narrowed to it fails on another folder's exit code, not its line.
        for path in (DASHBOARD, TOOLING, DRIVER):
            git(self.repo, "checkout", "-q", "-B", "change", "main")
            write(self.repo, path, TWO_TESTS.split(b"\n\n    def test_second")[0] + b"\n")
            self.commit(f"delete a test of {path}")
            result = self.run_script()
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertIn(DROPPED, result.stdout)

    def test_a_moved_or_edited_test_passes(self):
        # S-checks-that-refuse.3: the count is the same after a move and an edit.
        git(self.repo, "checkout", "-q", "-b", "change")
        git(self.repo, "mv", DRIVER, "tooling/tests/gates/test_moved.py")
        write(self.repo, TOOLING, TWO_TESTS.replace(b"assertTrue(True)", b"assertEqual(1, 1)", 1))
        self.commit("move a test file, edit a test")
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()
