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
# With --shard, a file's name and seconds as it ends. The names are compared, never the text: its seconds change.
NAMED = r"(?m)^(test_\w+\.py) \d+\.\ds$"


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

    def test_the_shards_together_hold_every_file_once(self):
        names = [f"test_{c}.py" for c in "jdahbfcige"]
        for n in range(1, 13):
            shards = [self.script.shard(names, i, n) for i in range(1, n + 1)]
            # The letters, not the names: a list this long is shortened in the failure's report.
            self.assertEqual("".join(sorted(f[5] for s in shards for f in s)), "abcdefghij", f"shards of {n}")
            sizes = [len(s) for s in shards]
            self.assertLessEqual(max(sizes) - min(sizes), 1, f"shards of {n}: {sizes}")
        self.assertEqual(self.script.shard(names, 1, 4), ["test_a.py", "test_e.py", "test_i.py"])

    def test_the_slowest_files_go_to_different_shards(self):
        # Split by name, a, e and i fell to one shard: the job that ran the slowest files neared its limit.
        heavy = {"test_a.py": 50, "test_e.py": 50, "test_i.py": 50, "test_b.py": 50}
        names = [f"test_{c}.py" for c in "abcdefghijkl"]
        with mock.patch.object(self.script, "SECONDS", heavy, create=True):
            held = [sum(name in heavy for name in self.script.shard(names, i, 4)) for i in range(1, 5)]
        self.assertEqual(held, [1, 1, 1, 1], "the slowest files held by each shard")

    def test_the_real_files_are_spread_evenly(self):
        # The real names, from this file's own path: setUp points the script's folders at a scratch one.
        real = Path(__file__).resolve().parents[3] / "driver" / "tests"
        names = sorted(p.name for p in real.glob("test*.py"))
        self.assertNotEqual(names, [], "no driver test file found")
        # A renamed file would count as OTHER without a word.
        self.assertEqual(sorted(set(self.script.SECONDS) - set(names)), [], "names in SECONDS with no file")
        weight = {name: self.script.SECONDS.get(name, self.script.OTHER) for name in names}
        sums = [sum(weight[name] for name in self.script.shard(names, i, 4)) for i in range(1, 5)]
        self.assertLessEqual(max(sums) - min(sums), self.script.OTHER, f"seconds of each shard: {sums}")

    def test_a_shard_runs_its_files_only_and_says_how_many(self):
        for name in ("test_a.py", "test_c.py", "test_d.py"):
            self.write(name, PASSES)
        self.write("test_b.py", FAILS)
        try:
            code, out = self.main("--shard", "1/2", "-j", "1")
        except SystemExit as e:
            self.fail(f"--shard is not an option: exit {e.code}")
        self.assertEqual(code, 0)
        self.assertIn("shard 1/2: 2 of 4 files", out)
        self.assertIn("Ran 2 tests", out)
        self.assertEqual(sorted(re.findall(NAMED, out)), ["test_a.py", "test_c.py"])
        self.assertNotIn("test_b.py", out)
        # Without --shard, each file's line is not printed.
        _, plain = self.main("-j", "1")
        self.assertEqual(re.findall(NAMED, plain), [])
        self.assertEqual([line for line in plain.splitlines() if line.startswith("shard ")], [])
        code, out = self.main("--shard", "2/2", "-j", "1")
        self.assertEqual(code, 1)
        self.assertIn("shard 2/2: 2 of 4 files", out)
        self.assertIn("Ran 2 tests", out)
        self.assertIn("FAILED (1: test_b.py)", out)

    def test_a_shard_outside_one_to_n_is_refused(self):
        self.write("test_a.py", PASSES)
        for value in ("0/4", "5/4", "4", "a/b", "1/0", ""):
            with self.subTest(value):
                err = io.StringIO()
                try:
                    with contextlib.redirect_stderr(err):
                        code, out = self.main("--shard", value)
                except SystemExit as e:
                    self.fail(f"--shard is not an option: exit {e.code}")
                self.assertEqual(code, 2)
                self.assertIn("--shard wants I/N", err.getvalue())
                self.assertNotIn("Ran ", out)

    def test_a_file_that_runs_alone_is_named_as_it_ends_too(self):
        # test_once_halt.py runs after the others, last in its shard, where a time limit would cut.
        self.write("test_a.py", PASSES)
        self.write("test_b.py", PASSES)
        try:
            with mock.patch.object(self.script, "SOLO", {"test_b.py"}):
                code, out = self.main("--shard", "1/1", "-j", "1")
        except SystemExit as e:
            self.fail(f"--shard is not an option: exit {e.code}")
        self.assertEqual(code, 0)
        self.assertEqual(sorted(re.findall(NAMED, out)), ["test_a.py", "test_b.py"])

    def test_a_shard_that_holds_no_file_fails(self):
        # A shard that ran nothing must not be green.
        self.write("test_a.py", PASSES)
        self.write("test_b.py", PASSES)
        try:
            code, out = self.main("--shard", "3/3")
        except SystemExit as e:
            self.fail(f"--shard is not an option: exit {e.code}")
        self.assertEqual(code, 2)
        self.assertNotIn("Ran ", out)


if __name__ == "__main__":
    unittest.main()
