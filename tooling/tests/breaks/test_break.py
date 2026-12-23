"""tooling/breaks/break.py puts the code back as it was, and reports a break only when the check failed.

Each test writes a scratch file and runs break.py over it as a subprocess, with a short Python
command as the check: it fails when the file holds the broken text.

    python tooling/tests/breaks/test_break.py
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(HERE, "breaks", "break.py")
REPO_LOCK = os.path.join(HERE, "..", ".break-active")


def tests_lock(env):
    """The lock these tests take when the caller named none. Never the repository's own: it holds the only
    copy of the code a stopped break changed, and a test here writes and removes its lock."""
    return env.get("BREAK_LOCK") or os.path.join(tempfile.mkdtemp(), ".break-active")


LOCK = os.environ["BREAK_LOCK"] = tests_lock(os.environ)  # the runs of break.py below inherit it


def check(path):
    """A check that fails, with an assertion line, when the file says `broken`."""
    return [sys.executable, "-c",
            f"import sys; t = open({path!r}).read(); "
            "sys.exit('AssertionError: expected ok but was broken') if 'broken' in t else print('1 passed')"]


def load():
    """break.py as a module, for the functions a test calls without a run."""
    spec = importlib.util.spec_from_file_location("break_script", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    return script


class SummaryTest(unittest.TestCase):
    def test_javascript_summaries_precede_failure_details(self):
        script = load()
        for summary in ("Tests: 1 failed, 4 passed, 5 total", "Tests  1 failed | 4 passed (5)"):
            self.assertEqual(script.reported("FAIL detail\n" + summary + "\n"), summary)

    def test_a_plain_report_holds_nothing_unstable(self):
        script = load()
        for line in ("AssertionError: 3 != 4", "Tests: 1 failed, 4 passed, 5 total",
                     "AssertionError: '--resume' not found in ['-p', '--settings', '<tmp>/state/settings.json']",
                     "AssertionError: ['plan.md', 'driver/loop.py'] != []", "see https://github.com/a/b/pull/12",
                     "AssertionError: 1234567 != 7654321", "AssertionError: 'deadbeef' != 'defaced'",
                     "FAILED (failures=1)", "AssertionError: <uuid> on <head> != None"):
            self.assertIsNone(script.unstable(line), line)
        self.assertEqual(script.unstable("run on 1dc0f03 failed"), ("a commit hash", "1dc0f03"))


class BreakTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.file = os.path.join(self.dir, "Guard.java")
        # CRLF on purpose: a revert in text mode would write LF back.
        self.original = b"class Guard {\r\n    boolean ok = true; // ok\r\n}\r\n"
        with open(self.file, "wb") as f:
            f.write(self.original)
        # A lock of the test's own, for the tests that leave one behind on purpose.
        self.lock = os.path.join(self.dir, "lock")
        self.env = dict(os.environ, BREAK_LOCK=self.lock)
        self.marker, self.stop = os.path.join(self.dir, "waiting"), os.path.join(self.dir, "stop")

    def run_break(self, find, replace, command=None, extra=(), what="the guard removed", dash=("--",), env=None):
        return subprocess.run([sys.executable, SCRIPT, "--file", self.file, "--find", find, "--replace", replace,
                               "--what", what, *extra, *dash, *(command or check(self.file))],
                              capture_output=True, text=True, encoding="utf-8", env=env)

    def restore(self):
        return subprocess.run([sys.executable, SCRIPT, "--restore"], capture_output=True, text=True, encoding="utf-8",
                              env=self.env)

    def start(self, broken=True):
        """break.py under the test's own lock, its check waiting on the run with the break in (or, broken=False,
        on the first run, without it) until the stop file exists, 30 seconds at most."""
        waits = os.path.join(self.dir, "waits.py")
        with open(waits, "wb") as f:
            f.write((f"import os, sys, time\nt = open({self.file!r}).read()\n"
                     f"if ('broken' in t) == {broken!r}:\n    open({self.marker!r}, 'w').close()\n"
                     "    deadline = time.time() + 30\n"
                     f"    while not os.path.exists({self.stop!r}) and time.time() < deadline:\n"
                     "        time.sleep(0.05)\n"
                     "sys.exit('AssertionError: expected ok but was broken') if 'broken' in t else print('1 passed')\n"
                     ).encode())
        proc = subprocess.Popen([sys.executable, SCRIPT, "--file", self.file, "--find", "// ok", "--replace", "// broken",
                                 "--what", "the guard removed", "--", sys.executable, waits],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=self.env)
        self.addCleanup(self.finish, proc)
        deadline = time.time() + 30
        while not os.path.exists(self.marker) and proc.poll() is None and time.time() < deadline:
            time.sleep(0.05)
        self.assertTrue(os.path.exists(self.marker), "the check never reached its wait")
        return proc

    def finish(self, proc):
        """Let a waiting check go, and the break.py it runs under end, 60 seconds at most."""
        with open(self.stop, "wb"):
            pass
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

    def kill(self, proc):
        try:
            proc.kill()
            proc.wait()
        finally:
            with open(self.stop, "wb"):
                pass

    def contents(self):
        with open(self.file, "rb") as f:
            return f.read()

    def test_a_check_that_fails_gives_the_broken_line_and_the_file_comes_back_byte_for_byte(self):
        run = self.run_break("// ok", "// broken")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip().splitlines()[-1], "broken: the guard removed → AssertionError: expected ok but was broken")
        self.assertEqual(self.contents(), self.original)
        self.assertFalse(os.path.exists(LOCK))

    def test_a_command_with_options_needs_no_dashes_before_it(self):
        run = self.run_break("// ok", "// broken", dash=())
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip().splitlines()[-1], "broken: the guard removed → AssertionError: expected ok but was broken")

    def test_an_arrow_in_what_is_refused_before_anything_changes(self):
        # spec-drift.py reads <what> up to the first arrow: a pilot's "if not paths: → if False:".
        for what in ("if not paths: → if False:", "66 -> 67"):
            run = self.run_break("// ok", "// broken", what=what)
            self.assertEqual(run.returncode, 2, what)
            self.assertIn("--what holds an arrow", run.stderr)
            self.assertEqual(self.contents(), self.original)

    def test_a_git_warning_is_not_what_the_check_reported(self):
        # a pilot: git diff --exit-code on Windows ends with git's CRLF warning on stderr.
        diff = [sys.executable, "-c", f"import sys; t = open({self.file!r}).read(); "
                "print(' 1 file changed, 1 insertion(+)') if 'broken' in t else None; "
                "sys.exit(\"warning: in the working copy of 'a.py', LF will be replaced by CRLF\") if 'broken' in t else None"]
        run = self.run_break("// ok", "// broken", command=diff)
        self.assertEqual(run.stdout.strip().splitlines()[-1], "broken: the guard removed → 1 file changed, 1 insertion(+)")

    def test_a_temporary_path_in_the_report_is_written_tmp(self):
        # a pilot: unittest's repr of a path under the user's temp directory, its start cut.
        full = os.path.join(tempfile.gettempdir(), "tmp2ewplof6", "a.txt")
        said = f"AssertionError: {full!r} != '[27 chars]1\\\\AppData\\\\Local\\\\Temp\\\\tmp2ewplof6\\\\a.txt' in {full}"
        run = self.run_break("// ok", "// broken", command=[sys.executable, "-c",
                             f"import sys; t = open({self.file!r}).read(); sys.exit({said!r}) if 'broken' in t else None"])
        # Its "[27 chars]" is a temp path's length, which differs by machine: refused since #211 N4,
        # and the refusal quotes the report as untemp() wrote it.
        line = run.stderr.strip().splitlines()[-1]
        self.assertIn("the report holds a value unittest shortened ([27 chars])", line)
        self.assertNotIn(tempfile.gettempdir(), line)
        self.assertNotIn("tmp2ewplof6", line)
        self.assertEqual(line.count("<tmp>"), 3, line)
        # On Linux the directory is /tmp, which a tempfile name under it also starts with (CI on #20).
        spec = importlib.util.spec_from_file_location("break_script", SCRIPT)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        with mock.patch.object(script.tempfile, "gettempdir", return_value="/tmp"):
            self.assertEqual(script.untemp("'/tmp/tmp2ewplof6/a.txt' in /tmp/x, not /tmpfoo"),
                             "'<tmp>/a.txt' in <tmp>/x, not /tmpfoo")

    def test_a_check_that_passes_with_the_break_in_is_reported_as_blind(self):
        run = self.run_break("true", "false")
        self.assertEqual(run.returncode, 1)
        self.assertIn("cannot see this break", run.stdout)
        self.assertNotIn("broken:", run.stdout)
        self.assertEqual(self.contents(), self.original)

    def test_a_find_that_is_missing_or_ambiguous_changes_nothing(self):
        for find in ("absent", "o"):
            run = self.run_break(find, "broken")
            self.assertEqual(run.returncode, 2, find)
            self.assertIn("want exactly once", run.stderr)
            self.assertEqual(self.contents(), self.original)

    def test_an_ambiguous_find_names_the_lines_it_occurs_on(self):
        # D08.69: the refusal said "occurs 2 times" and the line had to be found by hand.
        run = self.run_break("a", "broken")
        self.assertEqual(run.returncode, 2)
        self.assertIn("(lines 1, 2)", run.stderr)

    def test_a_path_git_bash_rewrote_is_refused_with_the_cure(self):
        # D05.5, D10.17, D11.22: Git Bash turned "/state/sessions" into a Windows path, so a find
        # occurred 0 times or a replace put an absolute path in the report, three Days running.
        for find, replace, arg in (("C:/Program Files/Git/state", "x", "--find"),
                                   ("// ok", "// C:/Program Files/Git/state/sessions", "--replace"),
                                   ("F:/", "x", "--find")):
            run = self.run_break(find, replace)
            self.assertEqual(run.returncode, 2, (arg, run.stderr))
            # A fixed message: the refusal it replaces names the temporary file.
            self.assertTrue(f"{arg} holds" in run.stderr, f"{arg} not refused as a rewritten path")
            self.assertIn("MSYS_NO_PATHCONV=1", run.stderr)
            self.assertEqual(self.contents(), self.original)

    def test_a_windows_path_already_in_the_file_is_not_refused(self):
        with open(self.file, "wb") as f:
            f.write(b'String p = "C:/data"; // ok\r\n')
        run = self.run_break('"C:/data"; // ok', '"C:/data"; // broken')
        self.assertNotIn("MSYS_NO_PATHCONV", run.stderr)

    def test_a_multi_line_find_written_with_lf_breaks_a_crlf_file(self):
        # D08.68, D08.72: a two-line --find never matched a CRLF checkout, and was redone on one line.
        crlf = [sys.executable, "-c", f"import sys; t = open({self.file!r}, 'rb').read(); "
                "sys.exit('AssertionError: broken') if b'{\\r\\n    boolean ok = true; // broken' in t else None"]
        run = self.run_break("Guard {\n    boolean ok = true; // ok", "Guard {\n    boolean ok = true; // broken",
                             command=crlf)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip().splitlines()[-1], "broken: the guard removed → AssertionError: broken")
        self.assertEqual(self.contents(), self.original)

    def test_a_maven_check_without_clean_is_refused_before_anything_changes(self):
        run = self.run_break("// ok", "// broken", ["../../mvnw", "verify", "-Dtest=GuardIT"])
        self.assertEqual(run.returncode, 2)
        self.assertIn("must clean", run.stderr)
        self.assertEqual(self.contents(), self.original)

    def test_a_command_that_does_not_start_is_not_a_break(self):
        run = self.run_break("// ok", "// broken", ["no-such-command-here"])
        self.assertEqual(run.returncode, 2)
        self.assertIn("did not start", run.stderr)
        self.assertEqual(self.contents(), self.original)
        self.assertFalse(os.path.exists(LOCK))

    def test_a_command_that_starts_but_never_runs_the_check_is_known(self):
        # a pilot, Day 3: `bash` was WSL's, and break.py printed broken: lines for checks never run.
        script = load()
        wsl = "<3>WSL (9) ERROR: CreateProcessCommon:559: execvpe(/bin/bash) failed: No such file or directory\n"
        self.assertEqual(script.not_run(1, wsl), wsl.strip())
        self.assertEqual(script.not_run(127, "x\n"), "exit 127: the shell could not run the program")
        self.assertIsNone(script.not_run(1, "FAILED (failures=1)\n"))

    def test_a_command_that_starts_but_never_runs_the_check_is_refused(self):
        wsl = [sys.executable, "-c", "import sys; sys.exit('<3>WSL (9) ERROR: execvpe(/bin/bash) failed')"]
        run = self.run_break("// ok", "// broken", wsl)
        self.assertEqual((run.returncode, run.stdout), (2, ""))
        self.assertIn("the check did not run", run.stderr)
        self.assertEqual(self.contents(), self.original)

    def test_a_python_break_that_does_not_compile_is_refused_before_anything_runs(self):
        # Day 10's "run_session writes no pid line" left driver/once.py unparsable: its check failed at
        # loading the code, and break.py recorded the setup error as a caught break.
        source = os.path.join(self.dir, "guard.py")
        original = b"def ok():\r\n    return True  # ok\r\n"
        with open(source, "wb") as f:
            f.write(original)
        ran = os.path.join(self.dir, "ran")
        loads = [sys.executable, "-c", f"open({ran!r}, 'a').close(); import runpy; runpy.run_path({source!r})"]
        run = subprocess.run([sys.executable, SCRIPT, "--file", source, "--find", "return True", "--replace",
                              "return (", "--what", "the guard removed", "--", *loads],
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((run.returncode, run.stdout), (2, ""), run.stderr)
        self.assertIn("does not compile (SyntaxError, line 2)", run.stderr)
        self.assertFalse(os.path.exists(ran))
        with open(source, "rb") as f:
            self.assertEqual(f.read(), original)

    def test_a_python_break_that_compiles_is_run(self):
        script = load()
        self.assertIsNone(script.does_not_load("g.py", b"x = 1\n", b"x = 2\n"))
        self.assertIsNone(script.does_not_load("g.py", b"x = (\n", b"x = ((\n"))
        self.assertIsNone(script.does_not_load("Guard.java", b"class G {}\n", b"class G {\n"))

    def test_expect_stdout_judges_the_check_by_its_output(self):
        # a pilot, Days 4 and 5: `grep -c` prints 0 and exits 1 when no test was edited.
        script = load()
        self.assertFalse(script.caught(1, "0\n", "^0$"))
        self.assertTrue(script.caught(1, "3\n", "^0$"))
        self.assertTrue(script.caught(0, "removed=2\n", "removed=0"))
        self.assertEqual((script.caught(1, "", None), script.caught(0, "", None)), (True, False))

    def test_expect_stdout_records_a_count_check(self):
        count = [sys.executable, "-c", f"import sys; n = open({self.file!r}).read().count('broken'); "
                 "print(n); sys.exit(0 if n else 1)"]
        run = self.run_break("// ok", "// broken", count, extra=("--expect-stdout", "^0$"))
        self.assertEqual((run.returncode, run.stdout.strip().splitlines()[-1]), (0, "broken: the guard removed → 1"))
        by_exit = self.run_break("// ok", "// broken", count)
        self.assertEqual(by_exit.returncode, 2)  # by exit code, the unbroken check fails
        self.assertIn("fails without the break", by_exit.stderr)
        blind = [sys.executable, "-c", f"print(open({self.file!r}).read().count('broken'))"]
        self.assertEqual(self.run_break("// ok", "// broken", blind).returncode, 1)  # by exit code, blind

    def test_a_check_that_fails_without_the_break_is_refused_and_nothing_is_recorded(self):
        run = self.run_break("// ok", "// broken", [sys.executable, "-c", "raise RuntimeError('unrelated')"])
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("fails without the break", run.stderr)
        self.assertIn("RuntimeError: unrelated", run.stderr)
        self.assertNotIn("broken:", run.stdout)
        self.assertEqual(self.contents(), self.original)
        self.assertFalse(os.path.exists(LOCK))

    def test_expect_stdout_that_never_matches_without_the_break_is_refused(self):
        run = self.run_break("// ok", "// broken", extra=("--expect-stdout", "never matches"))
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("fails without the break", run.stderr)
        self.assertNotIn("broken:", run.stdout)
        self.assertEqual(self.contents(), self.original)
        self.assertFalse(os.path.exists(LOCK))

    def test_expect_stdout_that_matches_any_output_is_refused_before_anything_changes(self):
        # D11.21: `^$` under re.M matches the empty end of any output ending in a newline.
        prints = [sys.executable, "-c", f"print('1 broken') if 'broken' in open({self.file!r}).read() else None"]
        for regex in ("^$", ".*", "x?"):
            run = self.run_break("// ok", "// broken", prints, extra=("--expect-stdout", regex))
            self.assertEqual(run.returncode, 2, regex)
            self.assertIn("matches any output", run.stderr)
            self.assertNotIn("broken:", run.stdout)
            self.assertEqual(self.contents(), self.original)
        run = self.run_break("// ok", "// broken", prints, extra=("--expect-stdout", r"\A\Z"))
        self.assertEqual((run.returncode, run.stdout.strip().splitlines()[-1]), (0, "broken: the guard removed → 1 broken"))

    def test_the_lock_is_held_during_the_baseline_run(self):
        marker = os.path.join(self.dir, "baseline-ran")
        command = [sys.executable, "-c", f"import os, sys; t = open({self.file!r}).read(); "
                   f"sys.exit('AssertionError: broken') if 'broken' in t else "
                   f"open({marker!r}, 'w').write('locked') if os.path.exists({LOCK!r}) else sys.exit(1)"]
        run = self.run_break("// ok", "// broken", command)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("broken:", run.stdout)
        self.assertTrue(os.path.exists(marker))
        self.assertFalse(os.path.exists(LOCK))

    def test_a_relative_program_is_found_from_cwd(self):
        # `--cwd services/job-service -- ../../mvnw` names the root's mvnw; Windows would look for
        # it from the caller's directory. A bare name is left for PATH.
        spec = importlib.util.spec_from_file_location("break_script", SCRIPT)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        head = script.argv_for(["../../mvnw", "clean"], os.path.join(self.dir, "services", "job-service"))[0]
        self.assertEqual(head, os.path.join(self.dir, "mvnw") + (".cmd" if os.name == "nt" else ""))
        self.assertEqual(script.argv_for(["python", "-V"], self.dir), ["python", "-V"])

    def test_the_manifest_entry_comes_before_the_broken_line(self):
        # the comparison's run A: no track PR kept break.py's arguments, and the close rebuilt 15.
        command = [sys.executable, "-c", "import sys; t = open('Guard.java').read(); print(t.count('broken'))"]
        run = subprocess.run([sys.executable, SCRIPT, "--file", "Guard.java", "--find", "// ok", "--replace",
                              "// broken", "--what", "the guard removed", "--expect-stdout", "^0$", "--", *command],
                             capture_output=True, text=True, encoding="utf-8", cwd=self.dir)
        self.assertEqual(run.returncode, 0, run.stderr)
        manifest, broken = run.stdout.strip().splitlines()[-2:]
        self.assertTrue(broken.startswith("broken: the guard removed → "), broken)
        self.assertEqual(json.loads(manifest[len("manifest: "):]),
                         {"what": "the guard removed", "file": "Guard.java", "find": "// ok", "replace": "// broken",
                          "command": command, "expect_stdout": "^0$"})

    def test_a_break_run_from_another_directory_says_why_it_has_no_manifest_entry(self):
        run = self.run_break("// ok", "// broken", extra=("--cwd", self.dir))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("manifest: none → ", run.stdout.strip().splitlines()[-2])

    def test_a_file_outside_the_tree_cwd_runs_in_is_refused_before_anything_changes(self):
        # seen 2026-11-07: run from the root with --cwd <worktree>, the break went into the main
        # tree's file, the worktree's copy ran, and the check "passed with the break in".
        other = tempfile.mkdtemp()
        with open(os.path.join(other, "Guard.java"), "wb") as f:
            f.write(self.original)
        command = [sys.executable, "-c", "import sys; t = open('Guard.java').read(); "
                   "sys.exit('AssertionError: broken') if 'broken' in t else print('1 passed')"]
        run = self.run_break("// ok", "// broken", command=command, extra=("--cwd", other))
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
        self.assertIn("is outside the tree --cwd", run.stderr)
        self.assertEqual(self.contents(), self.original)

    def test_a_file_elsewhere_in_cwd_s_git_work_tree_is_broken(self):
        # a shared file at the root, its check run from a service directory of the same work tree.
        subprocess.run(["git", "init", "-q", self.dir], check=True)
        service = os.path.join(self.dir, "services", "job")
        os.makedirs(service)
        run = self.run_break("// ok", "// broken", extra=("--cwd", service))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("broken: the guard removed → ", run.stdout)
        self.assertEqual(self.contents(), self.original)

    def test_a_break_inside_a_break_s_check_takes_its_own_lock(self):
        # item 130: a break of break.py, or of what runs it, needed break.py run from a scratch copy.
        inner = [sys.executable, SCRIPT, "--file", self.file, "--find", "// ok", "--replace", "// broken",
                 "--what", "inner", "--", *check(self.file)]
        run = self.run_break("// ok", "// broken", command=inner)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("broken: the guard removed → ", run.stdout)
        self.assertEqual(self.contents(), self.original)

    def test_these_tests_leave_the_repository_s_own_lock_alone(self):
        same = os.path.realpath(tests_lock({})) == os.path.realpath(REPO_LOCK)
        self.assertFalse(same, "the tests use the repository's own lock")

    def test_a_second_break_while_one_is_active_is_refused(self):
        with open(LOCK, "w") as f:
            f.write("other")
        try:
            run = self.run_break("// ok", "// broken")
        finally:
            os.remove(LOCK)
        self.assertEqual(run.returncode, 2)
        self.assertIn("another break is active", run.stderr)
        self.assertEqual(self.contents(), self.original)

    # #374 G9: a break killed with the fault in left it there, and the next run said only "--find occurs 0 times".
    def test_a_killed_break_is_put_back_by_restore(self):
        self.kill(self.start())
        self.assertEqual(self.contents(), self.original.replace(b"// ok", b"// broken"))
        run = self.run_break("// ok", "// broken", env=self.env)
        self.assertTrue("--restore" in run.stderr, "the refusal names no way back")
        self.assertNotIn("--find occurs", run.stderr)
        self.assertEqual(run.returncode, 2)
        run = self.restore()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.contents(), self.original)
        self.assertFalse(os.path.exists(self.lock))
        self.assertEqual(self.run_break("// ok", "// broken", env=self.env).returncode, 0)

    def test_restore_leaves_a_running_break_alone(self):
        proc = self.start()
        run = self.restore()
        self.assertTrue("is running" in run.stderr, "the restore does not see the running break")
        self.assertEqual(run.returncode, 2)
        run = self.run_break("// ok", "// broken", env=self.env)
        self.assertTrue("let it finish" in run.stderr, "the refusal does not see the running break")
        self.assertNotIn("--restore", run.stderr)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(self.contents(), self.original.replace(b"// ok", b"// broken"))
        self.finish(proc)
        self.assertEqual(self.contents(), self.original)
        self.assertFalse(os.path.exists(self.lock))

    def test_restore_leaves_a_file_changed_since_the_kill(self):
        self.kill(self.start())
        with open(self.file, "ab") as f:
            f.write(b"// edited since\r\n")
        edited = self.contents()
        copy = self.lock + ".original"
        run = self.restore()
        self.assertTrue("changed since the break" in run.stderr, "the restore does not see the file changed")
        self.assertEqual(run.returncode, 2)
        self.assertIn(os.path.basename(copy), run.stderr)
        self.assertEqual(self.contents(), edited)
        self.assertTrue(os.path.exists(self.lock))
        with open(copy, "rb") as f:
            self.assertEqual(f.read(), self.original)
        with self.subTest("the file deleted"):
            os.remove(self.file)
            run = self.restore()
            self.assertTrue("changed since the break" in run.stderr, "the restore does not see the file gone")
            self.assertEqual(run.returncode, 2)
            self.assertFalse(os.path.exists(self.file))
            self.assertTrue(os.path.exists(self.lock))

    def test_restore_with_no_break_says_so(self):
        run = self.restore()
        self.assertTrue("no break to restore" in run.stderr, "the restore does not say there is no break")
        self.assertEqual(run.returncode, 2)

    def test_restore_of_a_lock_with_no_record_points_at_git_diff(self):
        with open(self.lock, "wb") as f:
            f.write(b"other")
        run = self.restore()
        self.assertTrue("holds no copy" in run.stderr, "the restore does not point at git diff")
        self.assertEqual(run.returncode, 2)
        self.assertTrue(os.path.exists(self.lock))

    def test_restore_when_the_file_is_whole_only_removes_the_lock(self):
        self.kill(self.start(broken=False))
        run = self.restore()
        self.assertTrue("as it was" in run.stdout, "the restore does not say the file is whole")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.contents(), self.original)
        self.assertFalse(os.path.exists(self.lock))

    def test_a_refused_restore_keeps_the_copy_an_earlier_one_left(self):
        copy = self.lock + ".original"
        with open(copy, "wb") as f:
            f.write(b"an earlier break's code")
        self.kill(self.start())
        with open(self.file, "ab") as f:
            f.write(b"// edited since\r\n")
        run = self.restore()
        with open(copy, "rb") as f:
            self.assertTrue(f.read() == b"an earlier break's code", "the earlier copy is written over")
        self.assertIn(os.path.basename(copy) + "-2", run.stderr)
        with open(copy + "-2", "rb") as f:
            self.assertEqual(f.read(), self.original)
        self.restore()  # the same copy again takes no third name
        self.assertFalse(os.path.exists(copy + "-3"))

    def test_a_restore_that_cannot_read_the_file_names_the_copy(self):
        self.kill(self.start())
        os.remove(self.file)
        os.mkdir(self.file)
        run = self.restore()
        self.assertTrue("cannot be read or written" in run.stderr, "the restore ends in a traceback")
        self.assertEqual(run.returncode, 2)
        with open(self.lock + ".original", "rb") as f:
            self.assertEqual(f.read(), self.original)
        self.assertTrue(os.path.exists(self.lock))

    def test_one_look_does_not_settle_whether_a_break_is_running(self):
        # A rival's look takes the lock for an instant, and a break makes its lock before it holds it.
        script = load()
        for name, looks, want in (("a rival looking", [False, True, False, True, True], "stopped"),
                                  ("a break that has just started", [False, False], "running"),
                                  ("a break that has just ended", [True, None], None)):
            then = {"stopped": False, "running": True, None: None}[want]
            with self.subTest(name), mock.patch.object(script, "held", side_effect=lambda _, n=list(looks), t=then: n.pop(0) if n else t):
                self.assertEqual(script.lock_state("lock"), want)

    def test_a_lock_a_rival_has_open_is_removed_once_it_lets_go(self):
        script = load()
        with mock.patch.object(script.os, "remove", side_effect=[PermissionError, PermissionError, None]) as removed:
            script.remove("lock")
        self.assertEqual(removed.call_count, 3)

    def test_the_check_runs_twice_with_the_break_in(self):
        # the baseline, then two runs with the break in: the count is what the replay on another machine repeats
        runs = os.path.join(self.dir, "runs.txt")
        command = [sys.executable, "-c", f"import sys; t = open({self.file!r}).read(); "
                   f"open({runs!r}, 'a').write('run\\n'); "
                   "sys.exit('AssertionError: expected ok but was broken') if 'broken' in t else print('1 passed')"]
        run = self.run_break("// ok", "// broken", command)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip().splitlines()[-1],
                         "broken: the guard removed → AssertionError: expected ok but was broken")
        with open(runs) as f:
            count = len(f.read().splitlines())
        self.assertEqual(count, 3)

    def test_a_report_that_differs_between_the_two_runs_is_refused(self):
        # a pid in the report: each run with the break in prints another one
        command = [sys.executable, "-c", f"import os, sys; t = open({self.file!r}).read(); "
                   "sys.exit(f'AssertionError: worker {os.getpid()} died') if 'broken' in t else print('1 passed')"]
        run = self.run_break("// ok", "// broken", command)
        self.assertEqual(run.returncode, 2)
        self.assertIn("the report differs between two runs", run.stderr)
        self.assertNotIn("broken:", run.stdout)
        self.assertEqual(self.contents(), self.original)

    def test_a_check_that_fails_once_and_passes_once_with_the_break_in_is_refused(self):
        # a flaky check: the first run with the break in creates the marker and fails, the second finds it
        marker = os.path.join(self.dir, "failed-once")
        command = [sys.executable, "-c", f"import os, sys; t = open({self.file!r}).read(); m = {marker!r}; "
                   "print('1 passed') if 'broken' not in t or os.path.exists(m) else "
                   "(open(m, 'w').close(), sys.exit('AssertionError: expected ok but was broken'))"]
        run = self.run_break("// ok", "// broken", command)
        self.assertEqual(run.returncode, 2)
        self.assertIn("failed in one run with the break in and passed in the other", run.stderr)
        self.assertNotIn("broken:", run.stdout)
        self.assertEqual(self.contents(), self.original)

    def test_a_report_that_holds_a_pid_uuid_commit_hash_absolute_path_or_n_chars_is_refused(self):
        cases = (
            ("a pid", "AssertionError: pid 4242 still holds the lock"),
            ("a uuid", "AssertionError: session 00000000-0000-4000-8000-000000000000 was not resumed"),
            ("a commit hash", "AssertionError: None != 'park: the evidence run on `1dc0f03` ended `failure`'"),
            ("an absolute path", "AssertionError: 'C:\\Users\\me\\repo\\plan.md' is missing"),
            ("an absolute path", "AssertionError: '/home/me/repo/plan.md' is missing"),
            ("a value unittest shortened", "AssertionError: 'park: the [707 chars]ult' != 'park: the [727 chars]ult'"),
        )
        for name, message in cases:
            with self.subTest(what=name, message=message):
                command = [sys.executable, "-c", f"import sys; t = open({self.file!r}).read(); "
                           f"sys.exit({message!r}) if 'broken' in t else print('1 passed')"]
                run = self.run_break("// ok", "// broken", command)
                self.assertEqual(run.returncode, 2)
                self.assertIn(f"the report holds {name}", run.stderr)
                self.assertNotIn("broken:", run.stdout)
                self.assertEqual(self.contents(), self.original)

    def test_replay_runs_the_break_once_and_leaves_the_report_to_its_caller(self):
        # evidence.py and replay-history.py pass --replay: a recorded uuid replays, one run only
        runs = os.path.join(self.dir, "runs.txt")
        message = "AssertionError: session 00000000-0000-4000-8000-000000000000 was not resumed"
        command = [sys.executable, "-c", f"import sys; t = open({self.file!r}).read(); "
                   f"open({runs!r}, 'a').write('run\\n'); "
                   f"sys.exit({message!r}) if 'broken' in t else print('1 passed')"]
        run = self.run_break("// ok", "// broken", command, extra=("--replay",))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip().splitlines()[-1],
                         "broken: the guard removed → AssertionError: session 00000000-0000-4000-8000-000000000000 was not resumed")
        with open(runs) as f:
            count = len(f.read().splitlines())
        self.assertEqual(count, 2)


class Repository(unittest.TestCase):
    """A scratch repository on a Day 12 track, with one committed file to break."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.git("init", "-q", "-b", "day-12/track-a-guard")
        self.original = b"class Guard {\r\n    boolean ok = true; // ok\r\n}\r\n"
        with open(os.path.join(self.dir, "Guard.java"), "wb") as f:
            f.write(self.original)
        self.git("add", "Guard.java")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "guard")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.dir, capture_output=True, text=True, check=True).stdout.strip()

    def run_break(self, *extra, what="the guard removed", find="// ok", replace="// broken"):
        command = [sys.executable, "-c", "import sys; t = open('Guard.java').read(); "
                   "sys.exit('AssertionError: expected ok but was broken') if 'broken' in t else print('1 passed')"]
        return subprocess.run([sys.executable, SCRIPT, "--file", "Guard.java", "--find", find, "--replace",
                               replace, "--what", what, *extra, "--", *command],
                              capture_output=True, text=True, encoding="utf-8", cwd=self.dir)

    def manifest(self, name="specs/breaks/day-12.json"):
        with open(os.path.join(self.dir, name), encoding="utf-8") as f:
            return json.load(f)


class RecordTest(Repository):
    """--record writes the entry into the break manifest, so the close copies nothing by hand."""

    def test_record_writes_the_entry_its_report_and_the_blob_into_the_day_s_manifest(self):
        run = self.run_break("--record")
        self.assertEqual(run.returncode, 0, run.stderr)
        [entry] = self.manifest()
        self.assertEqual(entry["what"], "the guard removed")
        self.assertEqual(entry["file"], "Guard.java")
        self.assertEqual(entry["report"], "AssertionError: expected ok but was broken")
        # the blob of the code the break ran on, as git holds it, not a commit that holds the record
        self.assertTrue(entry["blob"] == self.git("rev-parse", "HEAD:Guard.java"), "the blob is not the file's")
        self.assertIn("recorded: added in specs/breaks/day-12.json", run.stdout)

    def test_a_second_record_with_the_same_what_replaces_it_and_keeps_the_others(self):
        self.assertEqual(self.run_break("--record", what="another break", find="true").returncode, 0)
        self.assertEqual(self.run_break("--record").returncode, 0)
        with open(os.path.join(self.dir, "Guard.java"), "ab") as f:
            f.write(b"// later\r\n")
        run = self.run_break("--record")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("recorded: replaced in", run.stdout)
        entries = self.manifest()
        self.assertEqual([e["what"] for e in entries], ["another break", "the guard removed"])
        self.assertNotEqual(entries[1]["blob"], self.git("rev-parse", "HEAD:Guard.java"))

    def test_record_on_a_change_branch_writes_its_slug_s_manifest(self):
        self.git("checkout", "-q", "-b", "change/guard-fix")
        self.assertEqual(self.run_break("--record").returncode, 0)
        self.assertEqual(len(self.manifest("specs/breaks/guard-fix.json")), 1)

    def test_record_on_another_branch_needs_a_path_and_changes_nothing(self):
        self.git("checkout", "-q", "-b", "tooling/guard")
        run = self.run_break("--record")
        self.assertEqual(run.returncode, 2)
        self.assertIn("--record <path>", run.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "specs")))
        run = self.run_break("--record", "specs/breaks/day-03.json")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(self.manifest("specs/breaks/day-03.json")), 1)

    def test_record_with_no_entry_or_with_replay_is_refused_before_anything_runs(self):
        os.mkdir(os.path.join(self.dir, "sub"))
        for extra, why in ((("--record", "--cwd", "sub"), "--record has no entry to write"),
                           (("--record", "--replay"), "--record with --replay")):
            run = self.run_break(*extra)
            self.assertEqual(run.returncode, 2, extra)
            self.assertIn(why, run.stderr)
            self.assertNotIn("broken:", run.stdout)
            self.assertFalse(os.path.exists(os.path.join(self.dir, "specs")))

    def test_a_check_that_cannot_see_the_break_records_nothing(self):
        run = self.run_break("--record", find="class", replace="klass")
        self.assertEqual(run.returncode, 1)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "specs")))


class EarlierDayTest(Repository):
    """A later PR re-records or retires an earlier Day's break: the Day's replay runs it at its close."""

    def setUp(self):
        super().setUp()
        self.git("branch", "main")
        self.path = os.path.join(self.dir, "specs", "breaks", "day-03.json")
        os.makedirs(os.path.dirname(self.path))
        self.entries = [{"what": "another break", "file": "Guard.java", "find": "true", "replace": "false",
                         "command": ["x"], "report": "AssertionError: Windows wording", "blob": "b" * 40},
                        {"what": "the guard removed", "file": "Guard.java", "find": "// ok", "replace": "// broken",
                         "command": ["x"]}]
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.entries, f)

    def close_day_03(self):
        self.git("checkout", "-q", "-b", "side")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "close")
        self.git("checkout", "-q", "day-12/track-a-guard")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "merge", "-q", "--no-ff", "-m",
                 "Merge pull request #1 from me/day-03/close-the-day", "side")

    def change_guard(self):
        with open(os.path.join(self.dir, "Guard.java"), "wb") as f:
            f.write(b"class Guard {\r\n    boolean ok = true; // fine\r\n}\r\n")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "the guard's comment changed")

    def retire(self, *extra):
        return subprocess.run([sys.executable, SCRIPT, "--retire", "specs/breaks/day-03.json", *extra],
                              capture_output=True, text=True, encoding="utf-8", cwd=self.dir)

    def test_retire_pins_the_entry_where_main_still_holds_its_find(self):
        self.change_guard()
        run = self.retire("--what", "the guard removed")
        self.assertEqual(run.returncode, 0, run.stderr)
        main = self.git("rev-parse", "main")
        self.assertIn(f"retired: the guard removed in specs/breaks/day-03.json, pinned at {main[:7]}", run.stdout)
        self.assertEqual(self.manifest("specs/breaks/day-03.json"), [self.entries[0], {**self.entries[1], "at": main}])

    def test_retire_refuses_a_commit_where_the_find_is_gone_or_a_name_not_recorded(self):
        self.change_guard()
        for extra, why in ((("--what", "the guard removed", "--at", "HEAD"), "the find occurs 0 times in Guard.java at"),
                           (("--what", "no such break"), "'no such break' is recorded 0 times"),
                           ((), "--retire needs --what")):
            run = self.retire(*extra)
            self.assertEqual(run.returncode, 2, extra)
            self.assertIn(why, run.stderr)
            self.assertEqual(self.manifest("specs/breaks/day-03.json"), self.entries)

    def test_a_re_record_into_a_closed_day_needs_a_find_its_close_holds(self):
        self.close_day_03()
        with open(os.path.join(self.dir, "Guard.java"), "ab") as f:
            f.write(b"// new guard\r\n")
        run = self.run_break("--record", "specs/breaks/day-03.json", find="// new", replace="// broken")
        self.assertEqual(run.returncode, 2, "a find Day 03's close lacks was recorded")
        self.assertIn("Day 03 is closed and its replay runs this break at its close, where the find occurs 0 times "
                      "in Guard.java at", run.stderr)
        self.assertIn("break.py --retire specs/breaks/day-03.json", run.stderr)
        self.assertEqual(self.manifest("specs/breaks/day-03.json"), self.entries)
        run = self.run_break("--record", "specs/breaks/day-03.json")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("recorded: replaced in", run.stdout)

    def test_take_reports_writes_linux_s_report_into_the_entry_it_names(self):
        takes = os.path.join(self.dir, "linux-reports.json")
        with open(takes, "w", encoding="utf-8") as f:
            json.dump([{"manifest": "specs/breaks/day-03.json", "what": "another break",
                        "report": "AssertionError: Linux wording"}], f)
        run = subprocess.run([sys.executable, SCRIPT, "--take-reports", "linux-reports.json"],
                             capture_output=True, text=True, encoding="utf-8", cwd=self.dir)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.manifest("specs/breaks/day-03.json"),
                         [{**self.entries[0], "report": "AssertionError: Linux wording"}, self.entries[1]])
        with open(takes, "w", encoding="utf-8") as f:
            json.dump([{"manifest": "specs/breaks/day-03.json", "what": "another break", "report": "a"},
                       {"manifest": "specs/breaks/day-03.json", "what": "no such break", "report": "b"}], f)
        run = subprocess.run([sys.executable, SCRIPT, "--take-reports", "linux-reports.json"],
                             capture_output=True, text=True, encoding="utf-8", cwd=self.dir)
        self.assertEqual(run.returncode, 2)
        self.assertIn("nothing taken: 'no such break' is recorded 0 times", run.stderr)
        self.assertEqual(self.manifest("specs/breaks/day-03.json")[0]["report"], "AssertionError: Linux wording")


if __name__ == "__main__":
    unittest.main()
