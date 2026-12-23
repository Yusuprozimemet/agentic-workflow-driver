"""Run the branch's tests on the code as it was before the day, and print the `seen red:` line.

    python tooling/breaks/seen-red.py [--base main] -- <command> [args...]

A `new` check must fail on the code before the change (specs/README.md). This makes that run
mechanical: it checks the base out into a scratch git worktree, copies in every test file that
differs from the base in the working tree (committed or not, untracked included): each file under a
tests/ folder (tests/, dashboard/tests/, driver/tests/, tooling/tests/), a tests.py at the root, and
a test_*.py beside its script under tooling/; except the paths the project file's
`code_under_tests` names (code a test checks that lives under tests/, such as a fixture builder).
It runs the command there, as an argument list with no shell. Nothing in the working tree is touched.

It exits 0 only when the command failed there, and prints the record for the PR:
`seen red: <command> on <base> → <what it reported>`. A command that passes on the base exits 1:
the tests do not see the change. So does one that failed having run no test (unittest's "NO TESTS
RAN" exits 5): it saw nothing. Read the reported line: `errors=` alone may be an import error,
not the behaviour the test asserts. `--expect <regex>` makes that mechanical: give it the spec's
Red today, and a failure whose output does not match it exits 1 (D08.67: a `.get` failed on
`None` where the spec's red was a `KeyError`, and only review saw it).

It exits 1, too, when a failure line holds what break.py refuses in a break's report: a uuid, a pid,
a commit hash, an absolute path, or a value unittest shortened to "[N chars]". The break comes
after the code is written, and ten of Days 9 to 12's late defects were a new test's report found
unfit there (D09.29 to D12.40); the rule refuses 9 of the 49 `seen red:` lines those Days' track
PRs recorded. It reads every assertion line, since one command may run several new tests, and the
line reported. It does not prove a break's report fit: the red shows the assertion `main`'s code
fails first, and a break may reach another. The scratch worktree's own path is written <tmp>.

The step was a Note, not a script, and did not carry: a pilot of the kit merged two tracks whose new
tests were never seen red on the code before them.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("break_", os.path.join(HERE, "break.py"))
break_ = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(break_)
# tests/, or one tests.py at the root as in python-json-pointer; and a test file beside its script under
# tooling/ (tooling/test_token_usage.py): a project with no tooling/ matches nothing there.
TESTS = ("tests", "tests.py", "dashboard/tests", "driver/tests", "tooling/tests", ":(glob)tooling/**/test_*.py")
CONFIG = "dashboard/config.json"  # the project file, read from the repository root


def git(*args, cwd="."):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout


def code_under_tests(path=CONFIG):
    """The project file's `code_under_tests` patterns: paths under tests/ that are the code a test
    checks, such as a fixture builder, not the test. Empty with no file or no field."""
    try:
        with open(path, encoding="utf-8") as f:
            return [re.compile(p) for p in json.load(f).get("code_under_tests", [])]
    except FileNotFoundError:
        return []


def changed_tests(base):
    """The test files that differ from base in the working tree, deletions left out, and the
    project's code under tests/ left out: copied in, the base would have the change too."""
    tracked = git("diff", "--name-only", "--diff-filter=d", base, "--", *TESTS).split()
    untracked = git("ls-files", "--others", "--exclude-standard", "--", *TESTS).split()
    skip = code_under_tests()
    return sorted(p for p in set(tracked + untracked) if not any(s.search(p) for s in skip))


# An editable install (pip install -e) puts a finder on sys.meta_path that serves the package from
# the working tree. The worktree's copy wins for the package itself, but a module or subpackage the
# change adds is missing there, so the finder served the working tree's: on bearing's D08 track A
# five tests passed "on main" that fail on its code. This runs at startup, before the command.
DROP_EDITABLE = """import sys
sys.meta_path[:] = [f for f in sys.meta_path
                    if not (f if isinstance(f, type) else type(f)).__module__.startswith("__editable__")]
"""


def base_path(scratch, tree):
    """PYTHONPATH for a run on the base: a sitecustomize that drops editable finders, then the
    worktree, so a subprocess started from another directory imports the base's code too."""
    boot = os.path.join(scratch, "boot")
    os.makedirs(boot, exist_ok=True)
    with open(os.path.join(boot, "sitecustomize.py"), "w", encoding="utf-8") as f:
        f.write(DROP_EDITABLE)
    return os.pathsep.join([boot, tree] + [p for p in [os.environ.get("PYTHONPATH")] if p])


def on_base(base, commands, files):
    """Run each command, in order, in one scratch worktree of base with files copied in from the
    working tree; their results. Run from the repository root. tooling/breaks/track-red.py calls it too."""
    scratch = tempfile.mkdtemp()
    tree = os.path.join(scratch, "base")
    try:
        git("worktree", "add", "--detach", tree, base)
        for path in files:
            os.makedirs(os.path.dirname(os.path.join(tree, path)), exist_ok=True)
            shutil.copyfile(path, os.path.join(tree, path))
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=base_path(scratch, tree))
        return [subprocess.run(break_.argv_for(command, tree), cwd=tree, env=env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace") for command in commands]
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", tree], capture_output=True)
        shutil.rmtree(scratch, ignore_errors=True)


ASSERTION = next(p for p in break_.REPORTED if "AssertionError" in p.pattern)
RAN = re.compile(r"^Ran (\d+) tests? in", re.M)
PYTEST_NONE = re.compile(r"^(=+ )?(no tests ran|\d+ deselected) in ", re.M)
NO_FILE = re.compile(r"^[^'\"\n]*python[\w.]*: can't open file", re.M | re.I)
# What says a test, or a class's set-up, failed: unittest's last line, or pytest's.
A_RED = re.compile(r"^FAILED \(|^(=+ )?\d+ (failed|errors?)\b", re.M)


def ran_no_test(returncode, output, expect=None):
    """Whether a failed run ran no test: unittest exits 5 on "NO TESTS RAN" (Python 3.12), and that is
    no red (#374 G7). A test that ran is a red whatever else is printed, since a real failure may quote
    the words read here; "Ran 0 tests" with FAILED is a class that failed in its setUpClass. A test file
    missing is let through when the red --expect gives names it: a spec's red may be a script not yet
    written."""
    counts = [int(n) for n in RAN.findall(output)]
    if any(counts) or A_RED.search(output):
        return False
    if counts or PYTEST_NONE.search(output) or break_.not_run(returncode, output):
        return True
    return bool(NO_FILE.search(output)) and not (expect and expect.search(output))


def unfit(output):
    """(what, its text, the line) for the first failure line that holds what break.py refuses in a
    break's report, or None: each assertion line, then the line reported."""
    hits = [m.group(0) for line in output.splitlines() if (m := ASSERTION.search(line))]
    for line in map(break_.untemp, hits + [break_.reported(output)]):
        if found := break_.unstable(line):
            return (*found, line)
    return None


def refuse(message):
    print(f"seen-red.py: {message}", file=sys.stderr)
    return 2


def main(args=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--base", default="main")
    p.add_argument("--expect", metavar="REGEX",
                   help="the red the spec gives (its Red today: line); a failure whose output does not match is "
                   "a red for another reason, and nothing is recorded")
    p.add_argument("command", nargs="+")
    a = p.parse_args(args)
    sys.stdout.reconfigure(encoding="utf-8")  # the arrow; a Windows console's default is cp1252
    try:
        expect = re.compile(a.expect) if a.expect is not None else None
    except re.error as e:
        return refuse(f"--expect is not a regex: {e}")

    root = git("rev-parse", "--show-toplevel").strip()
    os.chdir(root)
    try:
        files = changed_tests(a.base)
    except subprocess.CalledProcessError as e:
        return refuse(f"cannot compare with {a.base}: {e.stderr.strip()}")
    if not files:
        return refuse(f"no test file differs from {a.base} (under a tests/ folder, a tests.py at the root, or a "
                      "test_*.py under tooling/): there is no new test to see red")
    try:
        [run] = on_base(a.base, [a.command], files)
    except FileNotFoundError as e:
        return refuse(f"the command did not start: {e}")
    output = run.stdout + run.stderr
    command = " ".join(a.command)
    if run.returncode == 0:
        print(f"The check passed on {a.base}: it does not see the change.\n  last line: {break_.reported(output)}")
        return 1
    if ran_no_test(run.returncode, output, expect):
        print(f"The check failed on {a.base}, but it ran no test there, so it saw nothing.\n"
              f"  last line: {break_.reported(output)}")
        return 1
    if expect and not expect.search(output):
        print(f"The check failed on {a.base}, but not as --expect says: it is red for another reason "
              f"(an import, a fixture, a .get where the spec reads a key).\n  last line: {break_.reported(output)}")
        return 1
    if found := unfit(output):
        name, text, line = found
        print(f"The check failed on {a.base}, but a failure line holds {name} ({text}), which another run or "
              "machine prints differently: break.py refuses the same in a break's report, after the code is "
              "written. Have the test print a fixed word in its place (<uuid>, <head>, <pid>, a relative path), "
              f"or, for [N chars], compare something short and fixed.\n  line: {line}")
        return 1
    print(f"seen red: {command} on {a.base} → {break_.untemp(break_.reported(output))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
