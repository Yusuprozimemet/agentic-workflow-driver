"""tooling/gates/code-size.py: no file or function grows past its limit, and the list of today's
exceptions only shrinks (#374 Z2).

python tooling/tests/gates/test_code_size.py
"""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(HERE, "gates", "code-size.py")
code_size = None
# Loaded only when it is there, so its absence is each test's failure, not an import error.
if os.path.isfile(SCRIPT):
    spec = importlib.util.spec_from_file_location("code_size", SCRIPT)
    code_size = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(code_size)

LIST = "tooling/gates/code-size.json"
PASSED = "{} files and {} functions over their limit, all on the list"
UPDATE = "the list differs from the tree ({}): run python tooling/gates/code-size.py --update"
MISSING = f"{LIST} is missing: restore it with git checkout main -- {LIST}"


def source(n, line=b"x = 1\n"):
    return line * n


def function(name, n, indent=b""):
    """A def of n lines, its header included."""
    return indent + b"def " + name + b"():\n" + (indent + b"    x = 1\n") * (n - 1)


def git(root, *args):
    subprocess.run(["git", "-C", root, *args], check=True, capture_output=True)


class CodeSizeTest(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(code_size, "tooling/gates/code-size.py is missing")
        scratch = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(scratch.cleanup)
        self.root = scratch.name
        git(self.root, "init", "-q", "-b", "main")
        for key, value in (("user.name", "Scratch"), ("user.email", "scratch@example.com"), ("core.autocrlf", "false")):
            git(self.root, "config", key, value)

    def write(self, path, data):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(data)

    def remove(self, path):
        os.remove(os.path.join(self.root, path))

    def list_bytes(self):
        with open(os.path.join(self.root, LIST), "rb") as f:
            return f.read()

    def listed(self, files=None, functions=None, newline=b"\n"):
        """Write the list by hand, in the script's own form, so a test reaches its own assertions."""
        text = json.dumps({"files": files or {}, "functions": functions or {}}, indent=2, sort_keys=True) + "\n"
        self.write(LIST, text.encode().replace(b"\n", newline))

    def commit(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "scratch")

    def branch(self):
        git(self.root, "checkout", "-q", "-b", "change")

    def run_check(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = code_size.main(["--root", self.root, *args])
        return code, out.getvalue().splitlines()

    def assertPrinted(self, got, expected):
        # Whole lines in the message: unittest's shortened "[N chars]" differs between machines.
        self.assertTrue(got == expected, f"exit {got[0]}, printed {got[1]}")

    def test_a_source_file_at_its_limit_passes_and_one_line_over_fails(self):
        self.write("a.py", source(400))
        self.listed()
        self.commit()
        self.assertPrinted(self.run_check(), (0, [PASSED.format(0, 0)]))
        self.write("a.py", source(401))
        self.assertPrinted(self.run_check(), (1, ["a.py: 401 lines, the limit is 400"]))

    def test_a_test_file_at_its_limit_passes_and_one_line_over_fails(self):
        # A tests folder, a name that starts with test_, and the page each have 800.
        for path in ("tests/test_a.py", "test_b.py", "dashboard/page/index.html"):
            self.write(path, source(800))
        self.listed()
        self.commit()
        self.assertPrinted(self.run_check(), (0, [PASSED.format(0, 0)]))
        for path in ("tests/test_a.py", "test_b.py", "dashboard/page/index.html"):
            self.write(path, source(801))
        self.assertPrinted(
            self.run_check(),
            (
                1,
                [
                    "dashboard/page/index.html: 801 lines, the limit is 800",
                    "test_b.py: 801 lines, the limit is 800",
                    "tests/test_a.py: 801 lines, the limit is 800",
                ],
            ),
        )

    def test_a_listed_file_that_grows_fails(self):
        self.write("a.py", source(450))
        self.listed(files={"a.py": 450})
        self.commit()
        self.assertPrinted(self.run_check(), (0, [PASSED.format(1, 0)]))
        self.write("a.py", source(451))
        self.assertPrinted(self.run_check(), (1, ["a.py: 451 lines, the list allows 450"]))

    def test_a_listed_file_that_shrinks_fails_until_update(self):
        self.write("a.py", source(450))
        self.listed(files={"a.py": 450})
        self.commit()
        self.write("a.py", source(420))
        self.assertPrinted(self.run_check(), (1, [UPDATE.format("a.py")]))
        self.assertEqual(self.run_check("--update")[0], 0)
        self.assertEqual(self.list_bytes(), b'{\n  "files": {\n    "a.py": 420\n  },\n  "functions": {}\n}\n')
        self.assertPrinted(self.run_check(), (0, [PASSED.format(1, 0)]))

    def test_a_function_of_60_passes_and_61_fails(self):
        self.write("a.py", b"class Box:\n" + function(b"run", 60, b"    "))
        self.listed()
        self.commit()
        self.assertPrinted(self.run_check(), (0, [PASSED.format(0, 0)]))
        self.write("a.py", b"class Box:\n" + function(b"run", 61, b"    "))
        self.assertPrinted(self.run_check(), (1, ["a.py::Box.run: 61 lines, the limit is 60"]))

    def test_a_listed_function_that_grows_fails(self):
        self.write("a.py", function(b"f", 70))
        self.listed(functions={"a.py::f": 70})
        self.commit()
        self.write("a.py", function(b"f", 71))
        self.assertPrinted(self.run_check(), (1, ["a.py::f: 71 lines, the list allows 70"]))

    def test_an_entry_raised_by_hand_is_refused_against_the_base(self):
        self.write("a.py", source(450))
        self.listed(files={"a.py": 450})
        self.commit()
        self.branch()
        self.write("a.py", source(460))
        # CRLF, as a Windows working tree holds it: the lists are compared parsed.
        self.listed(files={"a.py": 460}, newline=b"\r\n")
        self.assertPrinted(self.run_check("--base", "main"), (1, ["a.py: 460 lines, the list at the base allows 450"]))

    def test_an_entry_added_by_hand_is_refused_against_the_base(self):
        self.write("a.py", source(450))
        self.listed(files={"a.py": 450})
        self.commit()
        self.branch()
        self.write("b.py", source(500))
        self.listed(files={"a.py": 450, "b.py": 500})
        self.assertPrinted(self.run_check("--base", "main"), (1, ["b.py: 500 lines, not on the list at the base"]))

    def test_a_moved_file_passes(self):
        self.write("a.py", source(450))
        self.listed(files={"a.py": 450})
        self.commit()
        self.branch()
        self.remove("a.py")
        self.write("sub/a.py", source(450))
        self.assertEqual(self.run_check("--update")[0], 0)
        self.assertEqual(json.loads(self.list_bytes())["files"], {"sub/a.py": 450})
        self.assertPrinted(self.run_check("--base", "main"), (0, [PASSED.format(1, 0)]))

    def test_a_method_lifted_to_another_file_passes(self):
        self.write("a.py", b"class Box:\n" + function(b"run", 70, b"    "))
        self.listed(functions={"a.py::Box.run": 70})
        self.commit()
        self.branch()
        self.write("a.py", b"class Box:\n    pass\n")
        self.write("b.py", function(b"run", 70))
        self.assertEqual(self.run_check("--update")[0], 0)
        self.assertEqual(json.loads(self.list_bytes())["functions"], {"b.py::run": 70})
        self.assertPrinted(self.run_check("--base", "main"), (0, [PASSED.format(0, 1)]))

    def test_a_shortened_function_frees_no_place(self):
        self.write("a.py", function(b"f", 70))
        self.write("b.py", function(b"f", 30))
        self.listed(functions={"a.py::f": 70})
        self.commit()
        self.write("a.py", function(b"f", 50))
        self.write("b.py", function(b"f", 65))
        self.assertPrinted(self.run_check(), (1, ["b.py::f: 65 lines, the limit is 60"]))

    def test_update_refuses_growth_and_leaves_the_list_as_it_was(self):
        self.write("a.py", source(450))
        self.listed(files={"a.py": 450})
        self.commit()
        before = self.list_bytes()
        self.write("a.py", source(451))
        self.assertPrinted(self.run_check("--update"), (1, ["a.py: 451 lines, the list allows 450"]))
        self.assertEqual(self.list_bytes(), before)

    def test_two_mains_moved_at_once_each_take_the_place_that_fits(self):
        # The smaller comes first in path order, and the larger old entry first in key order: a
        # first fit in either order gives the 150 the 156's place and refuses the 156.
        self.write("a1.py", function(b"main", 156))
        self.write("a2.py", function(b"main", 150))
        self.listed(functions={"a1.py::main": 156, "a2.py::main": 150})
        self.commit()
        self.branch()
        self.remove("a1.py")
        self.remove("a2.py")
        self.write("b1.py", function(b"main", 150))
        self.write("b2.py", function(b"main", 156))
        self.assertEqual(self.run_check("--update")[0], 0)
        self.assertEqual(json.loads(self.list_bytes())["functions"], {"b1.py::main": 150, "b2.py::main": 156})
        self.assertPrinted(self.run_check("--base", "main"), (0, [PASSED.format(0, 2)]))

    def test_an_untracked_new_file_over_the_limit_is_refused(self):
        self.listed()
        self.commit()
        self.write("driver/new.py", source(412))
        self.assertPrinted(self.run_check(), (1, ["driver/new.py: 412 lines, the limit is 400"]))

    def test_a_missing_list_fails_and_update_does_not_rewrite_one_head_has(self):
        self.write("a.py", source(450))
        self.listed(files={"a.py": 450})
        self.commit()
        self.remove(LIST)
        self.assertPrinted(self.run_check(), (1, [MISSING]))
        self.assertPrinted(self.run_check("--update"), (1, [MISSING]))
        self.assertFalse(os.path.exists(os.path.join(self.root, LIST)), "--update wrote a list HEAD holds")

    def test_an_unknown_base_exits_2(self):
        self.listed()
        self.commit()
        self.assertEqual(self.run_check("--base", "no-such-ref")[0], 2)

    def test_each_form_of_import_from_the_driver_is_refused(self):
        self.write("dashboard/__init__.py", b"")
        self.write("dashboard/build/spec_drift_git.py", b"x = 1\n")
        self.write("tooling/gates/helper.py", b"x = 1\n")
        self.write(
            "driver/a.py",
            b"import os\nimport dashboard.build\nfrom tooling.gates import helper\nimport spec_drift_git\n"
            b"from helper import x\n",
        )
        self.write(
            "driver/b.py",
            b"import importlib\nimportlib.import_module('spec_drift_git')\n__import__('tooling')\n"
            b"from importlib import import_module\nimport_module('helper')\n",
        )
        self.listed()
        self.commit()
        refused = "{}: imports {}, which is not the driver's"
        self.assertPrinted(
            self.run_check(),
            (
                1,
                [
                    refused.format("driver/a.py:2", "dashboard.build"),
                    refused.format("driver/a.py:3", "tooling.gates"),
                    refused.format("driver/a.py:4", "spec_drift_git"),
                    refused.format("driver/a.py:5", "helper"),
                    refused.format("driver/b.py:2", "spec_drift_git"),
                    refused.format("driver/b.py:3", "tooling"),
                    refused.format("driver/b.py:5", "helper"),
                ],
            ),
        )

    def test_a_relative_import_init_and_a_script_loaded_by_path_are_allowed(self):
        self.write("dashboard/__init__.py", b"")
        self.write("tooling/gates/helper.py", b"x = 1\n")
        self.write("driver/__init__.py", b"")
        self.write(
            "driver/c.py",
            b"import importlib.util\nfrom . import helper\nimport __init__\n"
            b"spec = importlib.util.spec_from_file_location('helper', 'tooling/gates/helper.py')\n",
        )
        self.listed()
        self.commit()
        self.assertPrinted(self.run_check(), (0, [PASSED.format(0, 0)]))

    def test_a_crlf_file_counts_as_its_lf_twin(self):
        self.listed()
        self.commit()
        self.write("a.py", source(401, b"x = 1\r\n"))
        self.assertPrinted(self.run_check(), (1, ["a.py: 401 lines, the limit is 400"]))

    def test_update_writes_the_first_list_and_none_while_a_file_does_not_parse(self):
        self.write("driver/a.py", function(b"long", 61))
        self.commit()
        self.assertPrinted(self.run_check("--update"), (0, [f"wrote {LIST}: 0 files and 1 functions"]))
        before = self.list_bytes()
        self.write("driver/a.py", b"def long(:\n")
        unread = "driver/a.py: does not parse, so its functions are not measured"
        self.assertPrinted(self.run_check("--update"), (1, [unread]))
        self.assertEqual(self.list_bytes(), before, "the list was rewritten")

    def test_every_kind_of_def_is_measured_and_decorators_are_not(self):
        self.write("a.py", b"".join([
            b"@mark(\n" + b"    1,\n" * 80 + b")\n" + function(b"decorated", 60),
            b"async " + function(b"waits", 61),
            b"if x:\n" + function(b"under", 62, b"    "),
            b"def outer():\n" + function(b"inner", 63, b"    "),
            function(b"twice", 65), function(b"twice", 2)]))
        self.listed()
        self.assertPrinted(self.run_check(), (1, [
            "a.py::outer: 64 lines, the limit is 60", "a.py::outer.inner: 63 lines, the limit is 60",
            "a.py::twice: 65 lines, the limit is 60", "a.py::under: 62 lines, the limit is 60",
            "a.py::waits: 61 lines, the limit is 60"]))

    def test_every_kind_of_code_file_is_measured(self):
        for path in ("a.css", "a.html", "a.js", "a.md", "dashboard/page/index.html"):
            self.write(path, source(401))
        self.listed()
        self.assertPrinted(self.run_check(), (1, [f"a.{kind}: 401 lines, the limit is 400" for kind in ("css", "html", "js")]))

    def test_the_list_is_compared_with_the_merge_base_not_the_bases_head(self):
        self.write("a.py", source(500))
        self.listed({"a.py": 500})
        self.commit()
        self.branch()
        # main shrinks the file after the branch started: the branch, which left it alone, passes.
        git(self.root, "checkout", "-q", "main")
        self.write("a.py", source(450))
        self.listed({"a.py": 450})
        self.commit()
        git(self.root, "checkout", "-q", "change")
        self.assertPrinted(self.run_check("--base", "main"), (0, [PASSED.format(1, 0)]))

    def test_a_base_without_a_list_is_said_and_not_compared(self):
        self.write("a.py", source(500))
        self.commit()
        self.listed({"a.py": 500})
        self.assertPrinted(self.run_check("--base", "main"), (0, [
            f"no {LIST} at the base: the list is not compared with it", PASSED.format(1, 0)]))

    def test_a_list_left_in_conflict_is_a_problem_line(self):
        self.write(LIST, b"<<<<<<< HEAD\n{}\n")
        said = f"{LIST} is not JSON (a merge conflict?): restore it with git checkout main -- {LIST}, then run --update"
        self.assertPrinted(self.run_check(), (1, [said]))
        self.assertPrinted(self.run_check("--update"), (1, [said]))

    def test_a_script_named_as_a_standard_module_does_not_make_it_foreign(self):
        self.write("tooling/time.py", b"")
        self.write("driver/a.py", b"import time\n")
        self.listed()
        self.assertPrinted(self.run_check(), (0, [PASSED.format(0, 0)]))


if __name__ == "__main__":
    unittest.main()
