"""tooling/gates/test-parallel.py keeps what a failure printed, and --repeat counts a flaky file's failures.

Two flaky failures (D07.27, D08.81) were seen once, their output not kept, and their cause is still
unknown. Each test builds a scratch tests/ and points the runner's paths at it.

    python tooling/tests/gates/test_test_parallel.py
"""
import contextlib
import importlib.util
import io
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FAILS = "import unittest\n\nclass T(unittest.TestCase):\n    def test_it(self):\n        self.assertEqual(1, 2)\n"
PASSES = "import unittest\n\nclass T(unittest.TestCase):\n    def test_it(self):\n        pass\n"
# Fails on its second run only: a counter file beside it.
FLAKY = ("import pathlib, unittest\n\nN = pathlib.Path(__file__).with_name('runs')\n\n"
         "class T(unittest.TestCase):\n    def test_it(self):\n"
         "        n = int(N.read_text()) + 1 if N.exists() else 1\n        N.write_text(str(n))\n"
         "        self.assertNotEqual(n, 2, 'the second run')\n")


def load():
    spec = importlib.util.spec_from_file_location("test_parallel", os.path.join(HERE, "gates", "test-parallel.py"))
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    return script


class TestParallelTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "tests").mkdir()
        (self.root / "driver" / "tests").mkdir(parents=True)
        self.script = load()
        state = self.root / ".claude" / "state"
        for name, value in (("ROOT", self.root), ("TESTS", {"tests": self.root / "tests", "driver/tests": self.root / "driver" / "tests"}),
                            ("TIMES", state / "test-times.json"), ("FAILURES", state / "test-failures")):
            patch = mock.patch.object(self.script, name, value, create=True)
            patch.start()
            self.addCleanup(patch.stop)

    def write(self, name, text):
        (self.root / "tests" / name).write_text(text, encoding="utf-8")

    def main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.script.main(list(argv))
        return code, out.getvalue()

    def test_a_failing_file_s_output_is_kept_and_its_path_printed(self):
        self.write("test_fails.py", FAILS)
        self.write("test_passes.py", PASSES)
        code, out = self.main()
        self.assertEqual(code, 1)
        failures = self.root / ".claude" / "state" / "test-failures"
        kept = list(failures.iterdir()) if failures.exists() else []
        self.assertEqual(len(kept), 1, kept)
        self.assertIn("test_fails", kept[0].name)
        self.assertIn("AssertionError: 1 != 2", kept[0].read_text(encoding="utf-8"))
        self.assertIn(f"kept: {kept[0]}", out)

    def test_the_drivers_tests_run_from_their_own_folder(self):
        # The driver's tests sit in driver/tests/ (#336), a package under the root: each runs there.
        for folder in ("driver", "driver/tests"):
            (self.root / folder / "__init__.py").write_text("", encoding="utf-8")
        (self.root / "driver" / "tests" / "test_driver_fails.py").write_text(FAILS, encoding="utf-8")
        self.write("test_passes.py", PASSES)
        code, out = self.main()
        self.assertTrue("(exit 5)" not in out, "the driver's test was looked for in tests/ and not found")
        self.assertEqual(code, 1)
        self.assertIn("===== test_driver_fails.py (exit 1) =====", out)
        self.assertIn("FAILED (1: test_driver_fails.py)", out)

    def test_repeat_counts_how_often_each_file_failed(self):
        self.write("test_flaky.py", FLAKY)
        self.write("test_passes.py", PASSES)
        code, out = self.main("--repeat", "3", "-j", "1")
        self.assertEqual(code, 1)
        self.assertIn("test_flaky.py failed 1 of 3\n  T.test_it failed 1 of 3\n", out)
        self.assertNotIn("test_passes.py failed", out)
        self.assertIn("Ran 6 tests", out)

    def test_repeat_names_each_failing_test_with_its_count_not_only_the_first(self):
        # Two tests fail in one file: the second is named, though only the first is printed whole.
        also = "class U(unittest.TestCase):\n    def test_also(self):\n        self.fail('always')\n\n"
        self.write("test_two.py", FLAKY.replace("class T(", also + "class T(", 1))
        code, out = self.main("--repeat", "3", "-j", "1")
        self.assertEqual(code, 1)
        counts = [line for line in out.splitlines() if " failed " in line]
        self.assertIn("  U.test_also failed 3 of 3", counts, "U.test_also is not counted")
        self.assertIn("  T.test_it failed 1 of 3", counts, "T.test_it is not counted")
        self.assertIn("test_two.py failed 3 of 3", counts)

    def test_repeat_of_runs_the_named_files_again_and_the_rest_once_as_the_load(self):
        # D12.34: a test failed in a full run, and passed 25 of 25 alone under --repeat 5.
        self.write("test_flaky.py", FLAKY)
        self.write("test_fails.py", FAILS)
        self.write("test_passes.py", PASSES)
        try:
            code, out = self.main("--repeat", "3", "--of", "test_flaky.py", "-j", "1")
        except SystemExit as e:
            self.fail(f"--of is not an option: exit {e.code}")
        self.assertEqual(re.findall(r"^Ran \d+ tests(?= in .* workers; )", out, re.MULTILINE), ["Ran 5 tests"])
        counts = [line for line in out.splitlines() if line.startswith("test_") and " failed " in line]
        self.assertEqual(counts, ["test_fails.py failed 1 of 1", "test_flaky.py failed 1 of 3"])
        self.assertEqual(code, 1)

    def test_repeat_of_a_file_the_run_does_not_hold_is_refused(self):
        self.write("test_passes.py", PASSES)
        try:
            code, out = self.main("--repeat", "3", "--of", "test_gone.py")
        except SystemExit as e:
            self.fail(f"--of is not an option: exit {e.code}")
        self.assertEqual(code, 2, "a file the run does not hold was not refused")


if __name__ == "__main__":
    unittest.main()
