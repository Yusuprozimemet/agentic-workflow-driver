"""Run every pull-request check that has a local command, one line per check; exit 1 on any failure.

    python tooling/gates/pre-push.py [--base main] [--title "Day 13 track A: ..."] [--body pr-body.md] [--skip-tests]

Each line is `ok`, `FAIL` or `skip`, then the check's name as CI shows it, then, for a check that
ran a command, its seconds (`[2.5s]`), then why for a FAIL or a skip. The seconds come right after
the name, since one name holds a colon; tooling/counts/pr-times.py reads them from the sessions'
transcripts. The last line carries the whole run's seconds. A FAIL's whole output is kept in
.claude/state/pre-push/ (gitignored) and its path printed. The checks run from the branch's merge
base with --base, on the commit at HEAD: commit first.

Three need what only a pull request has: the title (`--title`, for the names check), the body
(`--body`, for the template and an `Oversized:` line), and Linux for "A track's breaks replay",
which CI replays on the merge commit and this script only names: rehearse it with
`break-lines.py` and `break.py`, as CLAUDE.md says.

Why: of the checks that failed on a first push, "Frozen files stay unedited" had a local command
that "Before pushing" did not name (#212 S23, #213 B12). This list is every check CI runs, so a
check added to CI and not here fails `tooling/tests/gates/test_pre_push.py`.

"Tests" does one thing CI does not: the test files the branch changes run 5 times each inside the
whole run (`test-parallel.py --repeat 5 --of`), the suite being the load. Nine of Days 9 to 12's
late defects were a test that fails on and off under load, each met in a later track's full run;
alone, one passed 25 of 25 (D12.34). The scripts' own tests (tooling/tests/test_*.py,
tooling/tests/*/test_*.py and the two held beside their scripts in tooling/ and tooling/start/) are not repeated.
Its `ok` line carries the run's "Ran N tests" line. No pull request takes this run (the maintainer,
2026-12-25): with --skip-tests, what every PR passes, it, the scripts' own tests, "Track tests seen
red" and "A closed day's evidence replays" are left to CI; on a spec branch "Track tests seen red" still
runs, since there it runs no test, only reads the spec's Tracks table. On #448 the last two took 191 s and 533 s
of the run's 787.2 s here, and 51 s and 1 min 31 s in CI.

Two lines are this script's alone, each part of the CI check PART_OF names, and run first in every
mode. "Break lines read as text" is the close's rehearsal with --text-only: the broken: lines against
the break manifest, nothing replayed (#448: a run failed after 497.6 s on seven lines that were a
fault of the text alone). "Rule tests on the driver's source" runs RULE_TESTS, whatever the branch
changes (#448: CI was the first to run one).
"""

import argparse
import importlib.util
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KEPT = os.path.join(ROOT, ".claude", "state", "pre-push")
PY = sys.executable
LIMIT = 400
REPEAT = 5  # under load D12.36 failed 3 of 5 and D12.39 4 of 10
SECTIONS = ("## User story", "## What I built", "## Why this approach", "## Contract impact", "## How to run",
            "## Self-check")
# spec-drift-tests.yml runs the scripts' tests only when the change touches one of these.
DRIFT_PATHS = re.compile(r"^(tooling/(tests/)?([^/]+/)?[^/]+\.py$|tooling/README\.md$|dashboard/build/pipeline/contract\.json$|"
                         r"\.claude/agents/.*\.md$|"
                         r"\.claude/settings\.json$|"
                         r"dashboard/config\.json$|dashboard/(page/(js/[^/]+\.js|css/[^/]+\.css|index\.html)|build/[^/]+\.py|build/pipeline/([^/]+/)?[^/]+\.py|tests/(dashboard_page/)?[^/]+\.py|README\.md)$|"
                         r"\.github/workflows/[^/]+\.yml$|docs/kit\.md$|specs/_template\.md$|\.flake8$|"
                         r"tooling/path-map\.json$|requirements\.txt$)")
EXCLUDED = (":(exclude)**/uv.lock", ":(exclude)**/package-lock.json", ":(exclude)**/poetry.lock",
            ":(exclude)**/*.lock", ":(exclude)**/target/**", ":(exclude)**/dbt_packages/**",
            ":(exclude)**/node_modules/**")
# The driver's tests that read its source for a command it may not hold: every branch runs them (#448).
RULE_TESTS = ("driver.tests.test_recovery_holds.RecoveryRulesTest",)
# A line of this script alone, and the CI check that runs the same and more.
PART_OF = {"Break lines read as text": "A closed day's evidence replays", "Rule tests on the driver's source": "Tests"}
clock = time.monotonic  # a test replaces it
_spec = importlib.util.spec_from_file_location("track_red", os.path.join(ROOT, "tooling", "breaks", "track-red.py"))
track_red = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(track_red)


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def changed_lines(base):
    total = 0
    for line in git("diff", "--numstat", f"{base}...HEAD", "--", ".", *EXCLUDED).splitlines():
        added, deleted = line.split("\t")[:2]
        total += sum(int(n) for n in (added, deleted) if n != "-")
    return total


def has(path):
    """CI's hashFiles() conditions: a project with no services/ skips those steps."""
    return os.path.exists(os.path.join(ROOT, path))


def changed_tests(files):
    """The changed files test-parallel.py runs: driver/tests/test*.py (tests/test*.py before #338), still there."""
    return sorted(f.rsplit("/", 1)[1] for f in files if re.fullmatch(r"(driver/)?tests/test[^/]*\.py", f) and has(f))


def checks(a, base, branch, files):
    """(CI's name, commands to run in order, or a str: why it is skipped or failed without a run)."""
    body = open(a.body, encoding="utf-8").read() if a.body else None
    again = changed_tests(files)
    size = changed_lines(base)
    oversized = body is not None and re.search(r"(?mi)^\s*Oversized:\s*\S", body)
    md = [f for f in files if f.endswith(".md") and os.path.exists(os.path.join(ROOT, f))]
    # spec-drift-tests.yml runs them all: the tests in tooling/tests/, the two held beside their scripts
    # (tooling/ and tooling/start/, #339), and those in each tooling/tests/<folder>/.
    tooling = sorted(f"tooling/tests/{d}" for d in os.listdir(os.path.join(ROOT, "tooling", "tests"))
                     if os.path.isdir(os.path.join(ROOT, "tooling", "tests", d)))
    scripts_tests = sorted(f"{d}/{n}" for d in ("tooling", "tooling/start", "tooling/tests", *tooling) for n in os.listdir(os.path.join(ROOT, d))
                           if n.startswith("test_") and n.endswith(".py"))
    scripts = any(DRIFT_PATHS.match(f) for f in files)
    return [
        ("Break lines read as text", [[PY, "tooling/close/close-evidence.py", "--rehearse", branch, "--base", base,
                                       "--head", "HEAD", "--text-only"]]),
        ("Rule tests on the driver's source", [[PY, "-m", "unittest", *RULE_TESTS]]),
        ("Style check", [["ruff", "check", "."], ["ruff", "format", "--check", "."]]),
        ("Tests", "skip: --skip-tests" if a.skip_tests else
         [[PY, "tooling/gates/test-parallel.py"] + (["--repeat", str(REPEAT), "--of", *again] if again else []),
          [PY, "-m", "unittest", "discover", "-s", "dashboard/tests", "-t", "."]]),
        ("Description uses the template",
         "skip: pass --body <file>" if body is None else
         [] if all(s.lower() in body.lower() for s in SECTIONS) else
         "FAIL: missing " + ", ".join(s for s in SECTIONS if s.lower() not in body.lower())),
        ("Diff stays reviewable", [] if size <= LIMIT or oversized else
         f"FAIL: {size} changed lines, over {LIMIT}" + ("" if body else "; with an Oversized: line in "
                                                                       "the body (--body) it is a warning")),
        ("Frozen files stay unedited",
         [[PY, "tooling/gates/invariants.py", base, "HEAD"], [PY, "tooling/gates/lost-asserts.py", base, "HEAD"]]),
        ("Every service is wired into compose and Prometheus",
         [[PY, "tooling/tests/gates/test_service_wiring.py"]] + ([[PY, "tooling/gates/service-wiring.py"]] if has("services") else [])),
        ('"Replaces: lines name real earlier criteria"',
         [[PY, "tooling/tests/start/test_behaviour_index.py"], [PY, "tooling/start/behaviour-index.py"]]),
        ("A changed brief shows its case count", "skip: pass --body <file>" if body is None else
         [[PY, "tooling/tests/gates/test_case_count.py"], [PY, "tooling/gates/case-count.py", base, "HEAD", "--body", a.body]]),
        ('"Plan links quote the plan\'s words"', [[PY, "tooling/tests/gates/test_plan_links.py"], [PY, "tooling/gates/plan-links.py"]]),
        ("Branch, title, commits and Jira keys agree",
         "skip: pass --title" if not a.title else [[PY, "tooling/gates/pr-names.py", base, "HEAD"]]),
        # On a spec PR it runs no test, only reads the spec's Tracks table: --skip-tests leaves it on.
        ("Track tests seen red", "skip: --skip-tests, CI runs it" if a.skip_tests and not
         track_red.SPEC_BRANCH.fullmatch(branch) else
         [[PY, "tooling/breaks/track-red.py", "--branch", branch, "--runner", "unittest", "--base", base]]),
        ("Criteria keep their wording", [[PY, "tooling/gates/criteria-wording.py", "--branch", branch, "--base", base,
                                          "--head", "HEAD"]]),
        ("Drift and gap move when they should", [] if not scripts else
         "skip: --skip-tests, CI runs the scripts' own tests" if a.skip_tests else [[PY, t] for t in scripts_tests]),
        ("Token counts on Windows", [] if not scripts else
         "skip: --skip-tests, CI runs it" if a.skip_tests else "skip: in the line above"),
        ("A closed day's evidence replays", "skip: --skip-tests, CI replays it" if a.skip_tests else
         [[PY, "tooling/close/close-evidence.py", "--rehearse", branch, "--base", base, "--head", "HEAD"]]),
        ("A track's breaks replay", "skip: needs Linux, CI replays it on the merge commit; rehearse with "
                                    "break-lines.py and break.py"),
        ("Links in the Markdown touched", [[PY, "tooling/gates/check-links.py", f] for f in md]),
        ("Code size stays within limits",
         [[PY, "tooling/tests/gates/test_code_size.py"], [PY, "tooling/gates/code-size.py", "--base", base]]),
    ]


def run(commands, env):
    """(exit status, the output of the commands, run until one fails)."""
    out = []
    for command in commands:
        proc = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8",
                              errors="replace")
        out.append(f"$ {' '.join(command)}\n{proc.stdout}{proc.stderr}")
        if proc.returncode:
            return proc.returncode, "\n".join(out)
    return 0, "\n".join(out)


def ran_line(output):
    """test-parallel.py's "Ran N tests in ..." line, or "" when the output has none."""
    return next((line.strip() for line in output.splitlines() if re.match(r"Ran \d+ tests", line.strip())), "")


def last_line(output):
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return lines[-1] if lines else "no output"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="main")
    ap.add_argument("--title", help="the PR title, for the names check")
    ap.add_argument("--body", help="a file with the PR body, for the template and the size checks")
    ap.add_argument("--skip-tests", action="store_true", help="leave the long test runs to CI: the tests, the scripts' "
                    "own, the seen-red run (off a spec branch, where it runs no test) and the close's replay")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    branch = git("branch", "--show-current")
    base = git("merge-base", a.base, "HEAD")
    if not base:
        print(f"pre-push.py: no merge base with {a.base}", file=sys.stderr)
        return 2
    files = git("diff", "--name-only", f"{base}...HEAD").splitlines()
    env = dict(os.environ, PR_BRANCH=branch, PR_TITLE=a.title or "", PYTHONDONTWRITEBYTECODE="1")
    if a.body:
        env["PR_BODY"] = open(a.body, encoding="utf-8").read()
    failed = 0
    began = clock()
    for name, what in checks(a, base, branch, files):
        if isinstance(what, str):
            state, why = what.split(": ", 1)
            failed += state == "FAIL"
            print(f"{state:<4} {name}: {why}")
            continue
        # A check with nothing to run reads no clock: its line stays as it was.
        before = clock() if what else None
        code, output = run(what, env)
        seconds = f" [{clock() - before:.1f}s]" if what else ""
        if not code:
            again = changed_tests(files) if name == "Tests" else []
            ran = ran_line(output) if name == "Tests" else ""
            print(f"ok   {name}{seconds}" + ("" if what else ": nothing to run") + (f": {ran}" if ran else "")
                  + (f"; {', '.join(again)} run {REPEAT} times in it" if again and ran else
                     f": {', '.join(again)} run {REPEAT} times in it" if again else ""))
            # A check that passes may still warn: lost-asserts.py names a test or an assert removed.
            for line in (line for line in output.splitlines() if line.startswith("WARN ")):
                print(line)
            continue
        failed += 1
        os.makedirs(KEPT, exist_ok=True)
        path = os.path.join(KEPT, re.sub(r"\W+", "-", name).strip("-").lower() + ".txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(output)
        print(f"FAIL {name}{seconds}: {last_line(output)} (kept: {os.path.relpath(path, ROOT)})")
    total = f" [{clock() - began:.1f}s]"
    print((f"pre-push: {failed} check(s) failed" if failed else "pre-push: every local check passed") + total)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
