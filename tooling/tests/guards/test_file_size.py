"""tooling/guards/file-size.py tells the agent, after an edit, that the file is over its size limit,
with the limits and the list of tooling/gates/code-size.py, and blocks nothing (#374 Z3).

    python tooling/tests/guards/test_file_size.py
"""

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
HERE = os.path.join(ROOT, "tooling", "guards")
GUARD = os.path.join(HERE, "file-size.py")
GATE = os.path.join(ROOT, "tooling", "gates", "code-size.py")
LIST = "tooling/gates/code-size.json"
fs = None
# Loaded only when it is there, so its absence is each test's failure, not an import error.
if os.path.isfile(GUARD):
    SPEC = importlib.util.spec_from_file_location("file_size", GUARD)
    fs = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(fs)

REFUSE = 'CI will refuse it ("Code size stays within limits")'


def source(n, end=b"\n"):
    return b"x = 1" + end + (b"x = 2" + end) * (n - 1)


def git(root, *args):
    subprocess.run(["git", "-C", root, *args], check=True, capture_output=True)


def scratch(case):
    """A temporary folder, removed after the test."""
    folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    case.addCleanup(folder.cleanup)
    return folder.name


def write(root, path, data):
    full = os.path.join(root, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as f:
        f.write(data)
    return full


def listed(root, files=None):
    """The list, written by hand in the gate's own form."""
    write(root, LIST, json.dumps({"files": files or {}, "functions": {}}, indent=2).encode() + b"\n")


class FileSizeTest(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(fs, "tooling/guards/file-size.py is missing")
        self.root = scratch(self)
        git(self.root, "init", "-q")
        listed(self.root)

    def edit(self, path, data, root=None):
        """Write the file in the scratch root and give the hook its edit."""
        full = write(root or self.root, path, data)
        return fs.handle({"tool_name": "Write", "tool_input": {"file_path": full}}, self.root)

    def assertTold(self, got, words):
        self.assertTrue(got is not None, "silent, should be told")
        self.assertIn("hookSpecificOutput", got, "no hookSpecificOutput")
        self.assertIn("additionalContext", got["hookSpecificOutput"], "no additionalContext")
        self.assertTrue(words in got["hookSpecificOutput"]["additionalContext"], f"the text lacks: {words}")

    def assertSilent(self, got):
        self.assertTrue(got is None, "told, should be silent")

    def test_1_a_new_file_one_line_over_is_told_and_at_its_limit_is_silent(self):
        text = (f"a.py is now 401 lines, over its limit of 400. {REFUSE}: split it or shorten it before you go on. "
                "A listed file you are moving is allowed: python tooling/gates/code-size.py says.")
        expected = {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}
        self.assertTrue(self.edit("a.py", source(401)) == expected, "the reply differs from the one expected")
        self.assertSilent(self.edit("a.py", source(400)))

    def test_2_a_test_file_has_800(self):
        self.assertSilent(self.edit("tests/test_a.py", source(800)))
        self.assertTold(self.edit("tests/test_a.py", source(801)), "over its limit of 800")

    def test_3_a_listed_file_at_its_number_is_silent_and_one_line_more_is_told(self):
        listed(self.root, {"tooling/big.py": 500})
        self.assertSilent(self.edit("tooling/big.py", source(500)))
        text = (f"tooling/big.py is now 501 lines, and {LIST}, which only shrinks, allows it 500. {REFUSE}: "
                "shorten it before you go on.")
        expected = {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}
        self.assertTrue(self.edit("tooling/big.py", source(501)) == expected, "the reply differs from the one expected")

    def test_4_a_listed_file_that_shrank_but_is_still_over_is_silent(self):
        listed(self.root, {"big.py": 500})
        self.assertSilent(self.edit("big.py", source(450)))
        listed(self.root, {"small.py": 300})  # a number under the limit takes nothing away from it
        self.assertSilent(self.edit("small.py", source(350)))

    def test_5_a_markdown_file_is_not_code(self):
        self.assertSilent(self.edit("notes.md", source(900)))

    def test_6_a_file_outside_the_root_is_silent(self):
        self.assertSilent(self.edit("far.py", source(900), root=scratch(self)))

    def test_7_a_file_git_ignores_is_silent(self):
        write(self.root, ".gitignore", b"ignored.py\n")
        self.assertSilent(self.edit("ignored.py", source(900)))

    def test_8_lines_are_counted_as_the_gate_counts_them(self):
        self.assertTold(self.edit("a.py", source(401)[:-1]), "is now 401 lines")  # no final newline
        self.assertSilent(self.edit("a.py", source(400, b"\r\n")))
        self.assertTold(self.edit("a.py", source(401, b"\r\n")), "is now 401 lines")

    def test_9_what_goes_wrong_prints_nothing_and_exits_0(self):
        for stdin in ("not json", "{}"):
            done = subprocess.run([sys.executable, GUARD], input=stdin, capture_output=True, text=True, timeout=60)
            self.assertTrue((done.returncode, done.stdout) == (0, ""), f"stdin {stdin}: an exit or a print")
        full = write(self.root, "a.py", source(900))
        write(self.root, LIST, b"<<<<")
        self.assertEqual(self.run_main(full), (0, ""), "a list that is not JSON")
        os.remove(os.path.join(self.root, LIST))
        self.assertEqual(self.run_main(full), (0, ""), "no list")

    def run_main(self, full):
        """(exit, output) of main on an edit of the file; the exit is "raised" when it raised."""
        out, stdin = io.StringIO(), io.StringIO(json.dumps({"tool_input": {"file_path": full}}))
        with contextlib.redirect_stdout(out), unittest.mock.patch("sys.stdin", stdin):
            try:
                code = fs.main(self.root)
            except Exception:
                code = "raised"
        return code, out.getvalue()


class SettingsTest(unittest.TestCase):
    """The hook as configured runs the guard where it sits, after the tools that edit."""

    def setUp(self):
        self.assertIsNotNone(fs, "tooling/guards/file-size.py is missing")

    def test_10_the_configured_command_warns(self):
        with open(os.path.join(ROOT, ".claude", "settings.json"), encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]
        entries = [(e.get("matcher", ""), h["command"]) for e in hooks["PostToolUse"] for h in e["hooks"]
                   if "file-size.py" in h["command"]]
        self.assertEqual(len(entries), 1, "one PostToolUse entry runs file-size.py")
        [(matcher, command)] = entries
        took = [tool for tool in ("Edit", "Write", "MultiEdit", "Read") if re.fullmatch(matcher, tool)]
        self.assertEqual(took, ["Edit", "Write", "MultiEdit"], "the matcher's tools")
        project = scratch(self)
        git(project, "init", "-q")
        for path in ("tooling/guards/file-size.py", "tooling/gates/code-size.py"):
            os.makedirs(os.path.dirname(os.path.join(project, path)), exist_ok=True)
            shutil.copy(os.path.join(ROOT, path), os.path.join(project, path))
        listed(project)
        full = write(project, "a.py", source(401))
        env = dict(os.environ, CLAUDE_PROJECT_DIR=project)
        done = subprocess.run(command, shell=True, cwd=project, env=env, capture_output=True, text=True, timeout=60,
                              input=json.dumps({"tool_name": "Edit", "tool_input": {"file_path": full}}))
        self.assertEqual(done.returncode, 0, "the command's exit")
        self.assertTrue("a.py is now 401 lines, over its limit of 400" in done.stdout, "the warning is not printed")


if __name__ == "__main__":
    unittest.main()
