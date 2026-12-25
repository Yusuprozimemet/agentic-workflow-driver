"""A pull request that removes a test or an assert from a test file already on the base is named.

Each test builds a scratch git repository whose base holds three test files and a README, changes it
on a branch, and runs tooling/gates/lost-asserts.py over the branch as a subprocess. Every case
exits 0: it warns, and never refuses. The output is compared piece by piece, split at newlines,
"; " and "::", so a failure shows a short line and not unittest's shortened one.

    python tooling/tests/gates/test_lost_asserts.py
"""
import itertools
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(HERE, "gates", "lost-asserts.py")

TEST_A = "tests/test_a.py"
TEST_B = "tests/test_b.py"
TEST_C = "tests/test_c.py"
TEST_D = "tests/test_d.py"
HELPER = "tests/helper.py"

ONE = """    def test_one(self):
        self.assertEqual(1, 1)
        self.assertTrue(True)
"""
TWO = """    def test_two(self):
        with self.assertRaises(ValueError):
            int("x")
"""
CHECK = """    def check(self, x):
        assert x
"""
HEADER = "import unittest\n\n\nclass ATest(unittest.TestCase):\n"
A = HEADER + ONE + "\n" + TWO + "\n" + CHECK
C = """import unittest


class CTest(unittest.TestCase):
    def test_call(self):
        self.holds(1)
        self.holds(2)

    def holds(self, x):
        self.assertTrue(x)
"""
D_TEST = """class DTest(unittest.TestCase):
    def test_same(self):
        self.assertTrue(1)
        pool.holds()
"""
E_TEST = """class ETest(unittest.TestCase):
    def test_same(self):
        self.assertTrue(1)
        self.assertTrue(2)
"""
IMPORT = "import unittest\n\n\n"
OK_ONE = "OK: no test and no assert was removed (1 changed test file compared)."
OK_NONE = "OK: no test and no assert was removed (0 changed test files compared)."


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def write(repo, path, text):
    full = os.path.join(repo, *path.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as f:
        f.write(text.encode("utf-8"))


def pieces(text):
    return re.split(r"\n|; |::", text.rstrip("\n"))


class LostAssertsTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.repo = self.folder.name
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "core.autocrlf", "false")
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.com")
        git(self.repo, "config", "commit.gpgsign", "false")
        write(self.repo, TEST_A, A)
        write(self.repo, TEST_C, C)
        write(self.repo, TEST_D, IMPORT + D_TEST + "\n\n" + E_TEST)
        write(self.repo, HELPER, "def holds(x):\n    assert x\n")
        write(self.repo, "README.md", "# scratch\n")
        self.commit("base")
        git(self.repo, "checkout", "-q", "-b", "change")

    def tearDown(self):
        self.folder.cleanup()

    def commit(self, message):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", message)

    def remove(self, path):
        os.remove(os.path.join(self.repo, *path.split("/")))

    def run_script(self, base="main", github=False):
        env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
        if github:
            env["GITHUB_ACTIONS"] = "true"
        return subprocess.run(
            [sys.executable, SCRIPT, base, "change"],
            cwd=self.repo, env=env, capture_output=True, text=True, encoding="utf-8",
        )

    def assertPrints(self, expected, **args):
        result = self.run_script(**args)
        for got, want in itertools.zip_longest(pieces(result.stdout), pieces(expected), fillvalue=""):
            self.assertEqual(got, want)
        self.assertEqual(result.returncode, 0)

    def test_a_removed_test_is_named_though_another_is_added(self):
        three = "    def test_three(self):\n        self.assertIn(1, [1])\n"
        write(self.repo, TEST_A, HEADER + ONE + "\n" + three + "\n" + CHECK)
        self.commit("test_two gone, test_three added")
        self.assertPrints("WARN tests/test_a.py: ATest.test_two removed (1 assert)")

    def test_a_removed_assert_is_named(self):
        write(self.repo, TEST_A, A.replace("        self.assertTrue(True)\n", ""))
        self.commit("an assert gone")
        self.assertPrints("WARN tests/test_a.py: ATest.test_one had 2 asserts, now 1")

    def test_a_removed_helper_with_asserts_is_named(self):
        write(self.repo, TEST_A, HEADER + ONE + "\n" + TWO)
        self.commit("check gone")
        self.assertPrints("WARN tests/test_a.py: ATest.check removed (1 assert)")

    def test_a_removed_call_to_an_asserting_helper_is_named(self):
        write(self.repo, TEST_C, C.replace("        self.holds(2)\n", ""))
        self.commit("a call to holds gone")
        self.assertPrints("WARN tests/test_c.py: CTest.test_call had 2 asserts, now 1")

    def test_a_helper_that_lost_its_assert_is_named_once(self):
        write(self.repo, TEST_C, C.replace("self.assertTrue(x)", "pass"))
        self.commit("holds asserts nothing")
        self.assertPrints("WARN tests/test_c.py: CTest.holds had 1 assert, now 0")

    def test_a_deleted_file_is_named_in_one_line(self):
        self.remove(TEST_A)
        self.commit("test_a gone")
        self.assertPrints("WARN tests/test_a.py: ATest.test_one removed (2 asserts); "
                          "ATest.test_two removed (1 assert); ATest.check removed (1 assert)")

    def test_an_edit_that_removes_nothing_is_silent(self):
        added = "\n    def test_four(self):\n        self.assertFalse(False)\n"
        write(self.repo, TEST_A, A.replace("assertEqual(1, 1)", "assertEqual(2, 2)") + added)
        self.commit("an assert changed, a test added")
        self.assertPrints(OK_ONE)

    def test_a_moved_or_renamed_test_is_silent(self):
        write(self.repo, TEST_A, HEADER + ONE.replace("test_one", "test_first") + "\n" + CHECK)
        write(self.repo, TEST_B, "import unittest\n\n\nclass BTest(unittest.TestCase):\n" + TWO.replace('"x"', '"y"'))
        self.commit("split, the moved test edited too")
        self.assertPrints(OK_ONE)

    def test_a_moved_test_that_lost_an_assert_is_named(self):
        write(self.repo, TEST_A, HEADER + TWO + "\n" + CHECK)
        moved = ONE.replace("        self.assertTrue(True)\n", "")
        write(self.repo, TEST_B, "import unittest\n\n\nclass ATest(unittest.TestCase):\n" + moved)
        self.commit("test_one moved with one assert")
        self.assertPrints("WARN tests/test_a.py: ATest.test_one had 2 asserts, now 1")

    def test_a_test_renamed_so_that_it_never_runs_is_named(self):
        write(self.repo, TEST_A, A.replace("test_one", "skip_test_one"))
        self.commit("test_one switched off")
        self.assertPrints("WARN tests/test_a.py: ATest.test_one removed (2 asserts)")

    def test_of_two_tests_of_one_name_the_one_not_moved_is_named(self):
        # test_d.py stays: gone, git would call test_b.py its rename, and no test would have moved.
        write(self.repo, TEST_D, IMPORT)
        write(self.repo, TEST_B, IMPORT + E_TEST)
        self.commit("ETest moved, DTest gone")
        self.assertPrints("WARN tests/test_d.py: DTest.test_same removed (1 assert)")

    def test_a_call_of_another_object_named_as_a_helper_is_no_assert(self):
        write(self.repo, TEST_C, C + "\n    # edited\n")
        write(self.repo, TEST_D, IMPORT + D_TEST.replace("        pool.holds()\n", "") + "\n\n" + E_TEST)
        self.commit("pool.holds() gone beside the file with the helper")
        self.assertPrints("OK: no test and no assert was removed (2 changed test files compared).")

    def test_a_file_that_is_no_test_file_is_silent(self):
        write(self.repo, HELPER, "def holds(x):\n    pass\n")
        self.commit("the helper asserts nothing")
        self.assertPrints(OK_NONE)

    def test_a_file_that_does_not_parse_is_named(self):
        write(self.repo, TEST_A, "def (\n")
        self.commit("broken")
        self.assertPrints("WARN tests/test_a.py: cannot be parsed, not compared")

    def test_on_github_it_is_an_annotation(self):
        write(self.repo, TEST_A, A.replace("        self.assertTrue(True)\n", ""))
        self.commit("an assert gone")
        self.assertPrints("::warning file=tests/test_a.py,title=A test or an assert was removed::"
                          "ATest.test_one had 2 asserts, now 1", github=True)

    def test_an_annotation_escapes_what_github_reads_in_a_path(self):
        path = "tests/test_a,1%.py"
        write(self.repo, path, C)
        self.commit("a path with a comma and a percent sign")
        git(self.repo, "branch", "-f", "main", "change")
        write(self.repo, path, C.replace("        self.holds(2)\n", ""))
        self.commit("a call to holds gone")
        self.assertPrints("::warning file=tests/test_a%2C1%25.py,title=A test or an assert was removed::"
                          "CTest.test_call had 2 asserts, now 1", github=True)

    def test_what_main_gained_since_is_not_the_branchs(self):
        git(self.repo, "checkout", "-q", "main")
        write(self.repo, TEST_A, A + "\n    def test_five(self):\n        self.assertTrue(1)\n")
        self.commit("main gains a test")
        git(self.repo, "checkout", "-q", "change")
        write(self.repo, "README.md", "# scratch, edited\n")
        self.commit("README only")
        self.assertPrints(OK_NONE)

    def test_an_unknown_base_exits_2(self):
        result = self.run_script(base="nowhere")
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
