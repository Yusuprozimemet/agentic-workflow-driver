"""tooling/breaks/seen-red.py runs the branch's tests on the base's code, and reports red only when they fail.

Each test builds a scratch repository with a one-line module and a test of it on main, then
changes the test or the module in the working tree and runs seen-red.py there as a subprocess.

    python tooling/tests/breaks/test_seen_red.py
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "breaks", "seen-red.py")
CHECK = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."]
TEST = """import unittest
from app import double

class T(unittest.TestCase):
    def test_double(self):
        self.assertEqual(double(2), 4)
"""
NEW_TEST = TEST + """
    def test_double_a_string(self):
        self.assertEqual(double("ab"), "abab")
"""


class SeenRedTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.write("app.py", "def double(x):\n    return x * 2 if isinstance(x, int) else x\n")
        self.write("tests/__init__.py", "")
        self.write("tests/test_app.py", TEST)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "base")

    def tearDown(self):
        subprocess.run(["git", "worktree", "prune"], cwd=self.dir)
        shutil.rmtree(self.dir, ignore_errors=True)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.dir, check=True, capture_output=True)

    def write(self, path, text):
        os.makedirs(os.path.dirname(os.path.join(self.dir, path)), exist_ok=True)
        with open(os.path.join(self.dir, path), "w", newline="\n") as f:
            f.write(text)

    def seen_red(self, *extra, check=CHECK):
        return subprocess.run([sys.executable, SCRIPT, *extra, "--", *check], cwd=self.dir,
                              capture_output=True, text=True, encoding="utf-8")

    def test_a_new_test_that_fails_on_the_base_is_seen_red_though_it_passes_here(self):
        self.write("app.py", "def double(x):\n    return x * 2\n")
        self.write("tests/test_app.py", NEW_TEST)
        here = subprocess.run(CHECK, cwd=self.dir, capture_output=True, text=True)
        self.assertEqual(here.returncode, 0, here.stderr)
        run = self.seen_red()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(run.stdout.startswith("seen red: "), run.stdout)
        self.assertIn(" on main → AssertionError: 'ab' != 'abab'", run.stdout)

    def test_a_red_for_another_reason_than_the_spec_gives_is_refused(self):
        # D08.67: the spec's red was a KeyError; the test read the key with .get and failed on None.
        self.write("app.py", "def double(x):\n    return x * 2\n")
        self.write("tests/test_app.py", NEW_TEST)
        run = self.seen_red("--expect", "KeyError")
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("failed on main, but not as --expect says", run.stdout)
        self.assertNotIn("seen red:", run.stdout)
        run = self.seen_red("--expect", r"'ab' != 'abab'")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn(" on main → AssertionError: 'ab' != 'abab'", run.stdout)

    def test_an_untracked_test_file_is_copied_in(self):
        self.write("tests/test_more.py", "import unittest\nfrom app import triple\n\n"
                                         "class M(unittest.TestCase):\n    def test_it(self):\n        triple(1)\n")
        run = self.seen_red()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("seen red: ", run.stdout)

    def test_a_root_tests_py_is_copied_in(self):
        # python-json-pointer keeps its tests in one tests.py at the root, not under tests/
        self.git("rm", "-q", "-r", "tests")
        self.write("tests.py", TEST)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "tests at the root")
        self.write("app.py", "def double(x):\n    return x * 2\n")
        self.write("tests.py", NEW_TEST)
        run = self.seen_red(check=[sys.executable, "-m", "unittest", "tests"])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn(" on main → AssertionError: 'ab' != 'abab'", run.stdout)

    def test_code_under_tests_named_in_the_project_file_is_not_copied_in(self):
        # A fixture builder under tests/ is the code under test: copied in, the base has it too.
        self.write("tests/fixtures/build.py", "")
        self.write("tests/test_build.py", "import subprocess, sys, unittest\n\n"
                                          "class B(unittest.TestCase):\n    def test_it(self):\n"
                                          "        run = subprocess.run([sys.executable, 'tests/fixtures/build.py'])\n"
                                          "        self.assertEqual(run.returncode, 0)\n")
        self.assertEqual(self.seen_red().returncode, 1)
        self.write("dashboard/config.json", '{"code_under_tests": ["^tests/fixtures/"]}\n')
        run = self.seen_red()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn(" on main → AssertionError: 2 != 0", run.stdout)

    def test_a_red_whose_report_a_break_could_not_record_is_refused(self):
        # D12.37, D12.40: the tests compared long values, so their breaks reported "[N chars]", which
        # break.py refuses; that was found at the break, after the code was written.
        self.write("app.py", "def double(x):\n    return x * 2\n")
        self.write("tests/test_app.py", TEST + "\n    def test_a_long_value(self):\n"
                   "        self.assertEqual(['x' * 200, double('ab')], ['x' * 200, 'abab'])\n")
        run = self.seen_red()
        self.assertEqual(run.returncode, 1, "a red that holds [N chars] is not refused")
        self.assertIn("holds a value unittest shortened ([", run.stdout)
        self.assertIn("break.py refuses", run.stdout)
        self.assertNotIn("seen red:", run.stdout)

    def test_every_failing_test_s_line_is_read_not_only_the_last(self):
        # One command runs several new tests; the line reported is the last one's.
        self.write("app.py", "def double(x):\n    return x * 2\n")
        self.write("tests/test_app.py", NEW_TEST + "\n    def test_a_session(self):\n        self.assertEqual("
                   "double('ab'), 'session 0b5d8a52-7c1e-4f6a-9d3b-2e8f1a4c6b7d')\n")
        run = self.seen_red()
        self.assertEqual(run.returncode, 1, "the first failing test's line was not read")
        self.assertIn("holds a uuid (0b5d8a52-7c1e-4f6a-9d3b-2e8f1a4c6b7d)", run.stdout)
        self.assertNotIn("seen red:", run.stdout)

    def test_the_scratch_worktree_s_own_path_in_a_report_is_written_tmp(self):
        # The run is in a temporary directory: its path is not the test's doing, and reaches no PR.
        self.write("app.py", "def double(x):\n    return x * 2\n")
        self.write("tests/test_app.py", "import os\n" + TEST + "\n    def test_where(self):\n"
                   "        self.assertEqual(os.getcwd(), double('ab'))\n")
        run = self.seen_red()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(run.stdout.count(" on main → AssertionError: '<tmp>"), 1, "the report's path is not <tmp>")

    def test_a_new_test_that_passes_on_the_base_is_refused(self):
        self.write("tests/test_app.py", TEST + "\n    def test_zero(self):\n        self.assertEqual(double(0), 0)\n")
        run = self.seen_red()
        self.assertEqual(run.returncode, 1)
        self.assertIn("does not see the change", run.stdout)
        self.assertNotIn("seen red:", run.stdout)

    def test_no_changed_test_is_refused_and_the_worktree_is_left_alone(self):
        self.write("app.py", "def double(x):\n    raise SystemExit(1)\n")
        run = self.seen_red()
        self.assertEqual(run.returncode, 2)
        self.assertIn("no new test to see red", run.stderr)
        with open(os.path.join(self.dir, "app.py")) as f:
            self.assertIn("SystemExit", f.read())

    def test_a_module_the_change_adds_is_not_served_by_an_editable_install(self):
        # pip install -e serves the package from the working tree through a finder on sys.meta_path;
        # the base must not import the module the change adds from there (bearing, D08 track A).
        self.write("pyproject.toml", '[build-system]\nrequires = ["setuptools>=64"]\n'
                                     'build-backend = "setuptools.build_meta"\n\n'
                                     '[project]\nname = "pkg"\nversion = "0"\n\n'
                                     '[tool.setuptools.packages.find]\ninclude = ["pkg*"]\n')
        self.write("pkg/__init__.py", "")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "a package")
        venv = os.path.realpath(tempfile.mkdtemp())  # venv warns on a Windows short (8.3) path
        self.addCleanup(shutil.rmtree, venv, True)
        subprocess.run([sys.executable, "-m", "venv", "--system-site-packages", venv], check=True)
        python = os.path.join(venv, "Scripts" if os.name == "nt" else "bin", "python")
        # Offline when setuptools is at hand; a runner's bare Python has none, and pip fetches it.
        isolation = ["--no-build-isolation"] if importlib.util.find_spec("setuptools") else []
        installed = subprocess.run([python, "-m", "pip", "install", "-q", "--no-deps", *isolation, "-e", self.dir],
                                   capture_output=True, text=True)
        self.assertEqual(installed.returncode, 0, installed.stdout + installed.stderr)
        self.write("pkg/extra/__init__.py", "def triple(x):\n    return x * 3\n")
        self.write("tests/test_extra.py", "import unittest\n\nclass E(unittest.TestCase):\n"
                                          "    def test_it(self):\n        from pkg.extra import triple\n"
                                          "        self.assertEqual(triple(2), 6)\n")
        served = subprocess.run([python, "-c", "import pkg.extra"], cwd=venv, capture_output=True, text=True)
        self.assertEqual(served.returncode, 0, served.stderr)  # the finder serves pkg.extra from anywhere
        run = self.seen_red(check=[python, "-m", "unittest", "tests.test_extra"])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn(" on main → FAILED (errors=1)", run.stdout)  # the ImportError of pkg.extra

    def test_a_run_of_no_test_is_not_a_red(self):
        # #374 G7: unittest exits 5 on "NO TESTS RAN", and any non-zero exit was recorded as a red.
        self.write("tests/test_app.py", NEW_TEST)
        run = self.seen_red(check=[sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", ".",
                                   "-p", "nothing*.py"])
        self.assertEqual(run.returncode, 1)
        self.assertNotIn("seen red:", run.stdout)
        self.assertIn("ran no test", run.stdout)

    def test_a_class_whose_set_up_fails_on_the_base_is_still_seen_red(self):
        # "Ran 0 tests" with "FAILED (errors=1)": the class ran, and failed before its tests.
        self.write("app.py", "def double(x):\n    return x * 2\n")
        self.write("tests/test_new.py", "import unittest\nfrom app import double\n\n"
                                        "class N(unittest.TestCase):\n    @classmethod\n    def setUpClass(cls):\n"
                                        "        assert double('ab') == 'abab', 'a string is not doubled'\n\n"
                                        "    def test_it(self):\n        pass\n")
        run = self.seen_red(check=[sys.executable, "-m", "unittest", "tests.test_new"])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("seen red: ", run.stdout)

    def test_a_test_file_beside_its_script_under_tooling_is_copied_in(self):
        # #374 G8: tooling/test_token_usage.py and tooling/start/test_setup_check.py sit beside their scripts.
        self.write("tooling/start/test_x.py", "import unittest\nfrom app import double\n\n"
                                              "class X(unittest.TestCase):\n    def test_it(self):\n"
                                              "        self.assertEqual(double('ab'), 'abab')\n\n\n"
                                              "if __name__ == '__main__':\n    unittest.main()\n")
        run = self.seen_red(check=[sys.executable, "tooling/start/test_x.py"])
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn(" on main → AssertionError: 'ab' != 'abab'", run.stdout)

    def test_what_counts_as_no_test_run(self):
        spec = importlib.util.spec_from_file_location("seen_red", SCRIPT)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        quoted = "AssertionError: 'bash: x: command not found' != ''\n"
        cases = (
            ("tests ran, a red quoting a shell", 1, "F\n" + quoted + "Ran 3 tests in 0.1s\n\nFAILED (failures=1)\n", None, False),
            ("unittest found none", 5, "\nRan 0 tests in 0.000s\n\nNO TESTS RAN\n", None, True),
            ("a class failed in its setUpClass", 1, "E\nRan 0 tests in 0.000s\n\nFAILED (errors=1)\n", None, False),
            ("pytest found none", 5, "===== no tests ran in 0.01s =====\n", None, True),
            ("pytest deselected all", 5, "===== 3 deselected in 0.01s =====\n", None, True),
            ("pytest failed", 1, "===== 1 failed in 0.10s =====\n", None, False),
            ("pytest failed, quoting a shell", 1, "E  " + quoted + "===== 1 failed in 0.10s =====\n", None, False),
            ("pytest failed, quoting pytest", 1, "no tests ran in 0.1s\n1 failed, 2 passed in 0.10s\n", None, False),
            ("a setUpClass quoting a shell", 1, quoted + "Ran 0 tests in 0.0s\n\nFAILED (errors=1)\n", None, False),
            ("the shell found no program", 127, "bash: pytest: command not found\n", None, True),
            ("the test file is missing", 2, "Python.exe: can't open file 'x/test_y.py': [Errno 2]\n", None, True),
            ("missing, a Python with a space in its path", 2,
             "C:\\Program Files\\Python312\\python.exe: can't open file 'x.py': [Errno 2]\n", None, True),
            ("the missing script is the red", 2, "python3: can't open file 'x/y.py': [Errno 2]\n", "can't open", False),
            ("a missing file the red did not expect", 2, "python: can't open file 'x/y.py': [Errno 2]\n", "KeyError", True),
        )
        for name, code, output, expect, none_ran in cases:
            with self.subTest(name):
                self.assertEqual(script.ran_no_test(code, output, expect and re.compile(expect)), none_ran)

    def test_the_scratch_worktree_is_removed(self):
        self.write("tests/test_app.py", NEW_TEST)
        self.seen_red()
        listed = subprocess.run(["git", "worktree", "list"], cwd=self.dir, capture_output=True, text=True).stdout
        self.assertEqual(len(listed.strip().splitlines()), 1, listed)


if __name__ == "__main__":
    unittest.main()
