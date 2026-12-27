"""The PR checks against their local runner (tooling/gates/pre-push.py), and each CI job's time limit."""

import argparse
import contextlib
import glob
import importlib.util
import io
import os
import re
import tempfile
import unittest
from unittest import mock

import yaml

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORKFLOWS = sorted(glob.glob(os.path.join(HERE, "..", ".github", "workflows", "*.yml")))
SPEC = importlib.util.spec_from_file_location("pre_push", os.path.join(HERE, "gates", "pre-push.py"))
pp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pp)
# A job that runs nothing of its own: it sums up the jobs it needs, or decides whether they run.
NOT_A_CHECK = {"Dashboard metric tests gate"}
# The jobs the required "Tests" check sums up: the "Tests" and "Style check" lines of
# tooling/gates/pre-push.py run what they run.
PARTS_OF_TESTS = {"Driver tests, shard ${{ matrix.shard }}", "Dashboard tests and style"}


def workflows():
    for path in WORKFLOWS:
        with open(path, encoding="utf-8") as f:
            flow = yaml.safe_load(f)
        yield os.path.basename(path), flow.get("on", flow.get(True)) or {}, flow["jobs"]


class PrePushTest(unittest.TestCase):
    def names(self, files=("scripts/x.py", "README.md"), branch="tooling/x", **args):
        a = argparse.Namespace(**{"body": None, "title": None, "skip_tests": False, **args})
        return {name: what for name, what in pp.checks(a, "HEAD", branch, list(files))}

    def test_changed_test_files_run_several_times_inside_the_whole_run(self):
        # Nine tests failed on and off under load on Days 9 to 12, and one of them passed 25 of 25
        # alone (D12.34): the files a branch changes are repeated with the whole suite as the load.
        [plain, dashboard] = self.names()["Tests"]
        self.assertEqual(plain[1:], ["tooling/gates/test-parallel.py"])
        # The dashboard's tests run beside them, as tests.yml runs them (#335).
        self.assertEqual(dashboard[1:], ["-m", "unittest", "discover", "-s", "dashboard/tests", "-t", "."])
        # A deleted file, a file in a folder under tests/ and the scripts' own tests are not repeated;
        # the driver's tests in driver/tests/ are, by name, as test-parallel.py runs them (#336).
        files = ["driver/tests/test_on.py", "tooling/tests/test_picker_gone.py", "tests/test_gone.py", "tests/fakes/test_x.py",
                 "tooling/tests/gates/test_pre_push.py"]
        [again, _] = self.names(files=files)["Tests"]
        self.assertEqual(again[2:], ["--repeat", "5", "--of", "test_on.py"])
        self.assertEqual(self.names(files=files, skip_tests=True)["Tests"], "skip: --skip-tests")

    def test_the_scripts_tests_of_both_places_run_when_one_of_either_changes(self):
        # The scripts' tests sit in tooling/tests/ and two are held beside their scripts: a change to a
        # test in either place starts the run, here and in CI, and the run holds the tests of both.
        both = ("tooling/tests/gates/test_pre_push.py", "tooling/start/test_setup_check.py")
        for changed in both:
            ran = [command[1] for command in self.names(files=(changed,))["Drift and gap move when they should"]]
            for test in both:
                self.assertIn(test, ran, changed)
        # A change to the index alone runs the test that holds it to the folder.
        index = [command[1] for command in self.names(files=("tooling/README.md",))["Drift and gap move when they should"]]
        self.assertIn("tooling/tests/test_scripts_layout.py", index)
        # The page's data builder sits in dashboard/build/pipeline/, a folder deeper: a change to one of its modules alone,
        # or to the package that puts them on the path, starts the run too (skipped, the gate would pass unrun).
        # So does a change to the data contract alone, which its test holds to the code.
        for changed in ("dashboard/build/pipeline/counts/spec_drift_views.py", "dashboard/build/pipeline/__init__.py",
                        "dashboard/build/pipeline/contract.json"):
            ran = [command[1] for command in self.names(files=(changed,))["Drift and gap move when they should"]]
            # the scripts' tests that read the build run; the dashboard's own run in Tests (#335)
            self.assertIn("tooling/tests/start/test_behaviour_index.py", ran, changed)
        self.assertIsNone(pp.DRIFT_PATHS.match("dashboard/build/pipeline/sources/deeper/x.py"))
        # The page's tests sit a folder deeper too, run by dashboard/tests/test_dashboard_page.py: a change to one of
        # them, or to their harness, alone starts the run.
        for changed in ("dashboard/tests/dashboard_page/test_page_cell.py", "dashboard/tests/dashboard_page/page_harness.py"):
            self.assertTrue(pp.DRIFT_PATHS.match(changed), changed)
        # The page's script is parts in dashboard/page/js/, listed by index.html: a change to one part alone starts it.
        self.assertTrue(pp.DRIFT_PATHS.match("dashboard/page/js/cell.js"))
        # And its stylesheet is parts in dashboard/page/css/, listed the same way.
        self.assertTrue(pp.DRIFT_PATHS.match("dashboard/page/css/cell.css"), "a stylesheet part does not start the run")
        [(_, _, jobs)] = [w for w in workflows() if w[0] == "spec-drift-tests.yml"]
        steps = [s for job in jobs.values() for s in job.get("steps", [])]
        [paths] = [s["env"]["PATHS"] for s in steps if "PATHS" in (s.get("env") or {})]
        self.assertEqual(paths == pp.DRIFT_PATHS.pattern, True, "CI's PATHS filter is not pre-push's DRIFT_PATHS")
        loops = [s for s in steps if "for t in tooling/test_*.py tooling/start/test_*.py tooling/tests/test_*.py tooling/tests/*/test_*.py;"
                 in s.get("run", "")]
        self.assertEqual(len(loops), 1, "steps of spec-drift-tests.yml that loop over the tests of every place")

    def test_the_guards_tests_run_when_a_guard_or_its_test_changes(self):
        # The guards sit in tooling/guards/ and their tests in tooling/tests/guards/ since #337: a change to
        # either starts the run, here and in CI, and the run holds them.
        for changed in ("tooling/guards/step-guard.py", "tooling/tests/guards/test_step_guard.py"):
            self.assertTrue(pp.DRIFT_PATHS.match(changed), changed)
            ran = [command[1] for command in self.names(files=(changed,))["Drift and gap move when they should"]]
            self.assertIn("tooling/tests/guards/test_step_guard.py", ran, changed)
            self.assertIn("tooling/tests/gates/test_pre_push.py", ran, changed)

    def test_skip_tests_leaves_the_scripts_own_tests_to_ci(self):
        # They took 7 min 38 s here and 1 min 10 s in CI (2026-12-25), which runs them on the same files.
        # A list is reduced to a word: its commands hold this machine's paths.
        lines = self.names(files=("tooling/gates/pre-push.py",), skip_tests=True)
        for name, said in (("Drift and gap move when they should", "skip: --skip-tests, CI runs the scripts' own tests"),
                           ("Token counts on Windows", "skip: --skip-tests, CI runs it")):
            self.assertIn(name, lines)
            what = lines[name]
            self.assertEqual(what if isinstance(what, str) else "runs", said, name)
        # Without the flag they run; a branch that changes none of the scripts has nothing to skip.
        plain = self.names(files=("tooling/gates/pre-push.py",))["Drift and gap move when they should"]
        self.assertIsInstance(plain, list)
        self.assertEqual(self.names(files=("tooling/gates/pre-push.py",))["Token counts on Windows"], "skip: in the line above")
        self.assertIn("tooling/tests/gates/test_pre_push.py", [command[1] for command in plain])
        lines = self.names(files=("README.md",), skip_tests=True)
        self.assertEqual(lines["Drift and gap move when they should"], [])
        self.assertEqual(lines["Token counts on Windows"], [])

    def test_skip_tests_leaves_the_seen_red_run_and_the_replay_to_ci(self):
        # On #448 they took 191 s and 533 s here, and 51 s and 1 min 31 s in CI, which runs both.
        lines = self.names(skip_tests=True)
        for name, said in (("Track tests seen red", "skip: --skip-tests, CI runs it"),
                           ("A closed day's evidence replays", "skip: --skip-tests, CI replays it")):
            self.assertIn(name, lines)
            what = lines[name]
            self.assertEqual(what if isinstance(what, str) else "runs", said, name)
        # Without the flag both run, the replay in full.
        lines = self.names()
        self.assertEqual([c[1] for c in lines["Track tests seen red"]], ["tooling/breaks/track-red.py"])
        replay = lines["A closed day's evidence replays"]
        self.assertEqual([c[1] for c in replay], ["tooling/close/close-evidence.py"])
        self.assertIn("--rehearse", replay[0])
        self.assertNotIn("--text-only", replay[0])

    def test_skip_tests_still_checks_a_spec_prs_tracks_rows(self):
        # On a spec branch the line runs no test, only reads the spec: it is not left to CI.
        for branch, said in (("day-01/spec-x", ["tooling/breaks/track-red.py"]),
                             ("day-01/track-a-x", "skip: --skip-tests, CI runs it")):
            what = self.names(skip_tests=True, branch=branch)["Track tests seen red"]
            self.assertEqual([c[1] for c in what] if isinstance(what, list) else what, said, branch)

    def test_the_break_lines_are_read_as_text_before_anything_else(self):
        # #448: seven lines that were a fault of the text alone were reported 497.6 s into the run.
        for skip in (False, True):
            a = argparse.Namespace(body=None, title=None, skip_tests=skip)
            found = pp.checks(a, "HEAD", "day-01/close-the-day", ["README.md"])
            self.assertTrue(found, "pre-push.py lists no check")
            name, what = found[0]
            self.assertEqual(name, "Break lines read as text", skip)
            self.assertEqual([c[1:] for c in what], [["tooling/close/close-evidence.py", "--rehearse", "day-01/close-the-day",
                                                      "--base", "HEAD", "--head", "HEAD", "--text-only"]], skip)

    def test_the_rule_tests_run_whatever_the_branch_changes(self):
        # #448: a test that reads the driver's source for a forbidden command was first run by CI.
        for files in (["README.md"], ["driver/tree.py"], ["dashboard/page/js/x.js"]):
            for skip in (False, True):
                what = self.names(files=files, skip_tests=skip).get("Rule tests on the driver's source", "no line")
                self.assertEqual([c[1:] for c in what] if isinstance(what, list) else what,
                                 [["-m", "unittest", "driver.tests.test_recovery_holds.RecoveryRulesTest"]], (files, skip))
        order = list(self.names())
        self.assertLess(order.index("Rule tests on the driver's source"), order.index("Tests"))
        # Each name is a class that is there: a renamed one would make the line run nothing.
        for name in pp.RULE_TESTS:
            *path, cls = name.split(".")
            with open(os.path.join(HERE, "..", *path[:-1], path[-1] + ".py"), encoding="utf-8") as f:
                self.assertIn(f"class {cls}(", f.read(), name)

    def test_a_line_of_this_script_alone_names_the_ci_check_it_is_part_of(self):
        local = {name.strip('"') for name in self.names()}
        ci = {job["name"] for flow, on, jobs in workflows() if "pull_request" in on
              for job in jobs.values() if job.get("name")}
        part_of = getattr(pp, "PART_OF", {})
        self.assertEqual(sorted(part_of), ["Break lines read as text", "Rule tests on the driver's source"])
        for line, check in part_of.items():
            self.assertIn(line, local)
            self.assertNotIn(line, ci)
            self.assertIn(check, ci)
            self.assertIn(check, local)

    # The tooling tests read these real files, so a change to one alone must start the run (#374 G6).
    def test_every_real_file_the_tests_read_starts_the_run(self):
        self.assertNotEqual(WORKFLOWS, [], "no workflow file found")
        root = os.path.join(HERE, "..")
        for path in [os.path.relpath(w, root).replace(os.sep, "/") for w in WORKFLOWS] + [
                "docs/kit.md", "specs/_template.md", ".flake8", "tooling/path-map.json", "requirements.txt"]:
            with self.subTest(path):
                self.assertTrue(pp.DRIFT_PATHS.match(path), path)
        # The root file only: a service's own list starts nothing.
        self.assertFalse(pp.DRIFT_PATHS.match("services/x/requirements.txt"))

    def test_the_tests_job_installs_the_projects_requirements(self):
        # A run started by a change to requirements.txt has to read it, or it tests the old list (#374 G6).
        with open(os.path.join(HERE, "..", ".github", "workflows", "spec-drift-tests.yml"), encoding="utf-8") as f:
            steps = yaml.safe_load(f)["jobs"]["test"]["steps"]
        self.assertEqual([s["run"] for s in steps if s.get("run", "").startswith("pip install")],
                         ["pip install -r requirements.txt pyyaml"])

    def test_the_tests_line_carries_the_runs_count(self):
        # Without --skip-tests the line says how many tests ran. No pull request takes that run
        # (CLAUDE.md, "Before pushing"); its count is read from CI.
        output = "$ py tooling/gates/test-parallel.py\nRan 738 tests in 401.2s (8 workers; slowest test_on.py 190.0s)\nOK\n"
        self.assertEqual(pp.ran_line(output), "Ran 738 tests in 401.2s (8 workers; slowest test_on.py 190.0s)")
        self.assertEqual(pp.ran_line("$ ruff check .\nAll checks passed!\n"), "")

    def test_every_check_ci_runs_on_a_pull_request_has_a_line(self):
        # A check added to CI and not to pre-push.py is the one a first push meets (#212 S23, #213 B12).
        local = {name.strip('"') for name in self.names()}
        missing = [f"{flow}: {job['name']}" for flow, on, jobs in workflows() if "pull_request" in on
                   for job in jobs.values() if job.get("name") and job["name"] not in NOT_A_CHECK | PARTS_OF_TESTS | local]
        self.assertFalse(missing, "CI checks with no line in pre-push.py")

    # A check only pre-push.py runs binds only those who run it (#374 G12).
    # A line of this script alone is allowed only when PART_OF names the CI check that runs it.
    def test_every_line_has_a_ci_check_on_a_pull_request(self):
        local = {name.strip('"') for name in self.names()}
        ci = {job["name"] for flow, on, jobs in workflows() if "pull_request" in on
              for job in jobs.values() if job.get("name")}
        self.assertFalse(sorted(local - ci - set(getattr(pp, "PART_OF", {}))),
                         "pre-push.py lines with no CI job on a pull request")
        # The name alone could be a job that runs nothing.
        links = [job for flow, _, jobs in workflows() if flow == "pr-checks.yml"
                 for job in jobs.values() if job.get("name") == "Links in the Markdown touched"]
        self.assertEqual(len(links), 1, "jobs of pr-checks.yml named Links in the Markdown touched")
        run = "\n".join(s.get("run", "") for s in links[0].get("steps", []))
        self.assertIn("tooling/gates/check-links.py", run)
        self.assertIn("'*.md'", run)

    # #374 Z2: the size check compares the list with the base's, so both places pass it --base.
    def test_the_code_size_check_runs_against_the_base_in_both_places(self):
        jobs = [job for flow, _, jobs in workflows() if flow == "pr-checks.yml"
                for job in jobs.values() if job.get("name") == "Code size stays within limits"]
        self.assertEqual(len(jobs), 1, "jobs of pr-checks.yml named Code size stays within limits")
        run = "\n".join(s.get("run", "") for s in jobs[0].get("steps", []))
        self.assertIn("tooling/tests/gates/test_code_size.py", run)
        self.assertIn('tooling/gates/code-size.py --base "$BASE_SHA"', run)
        checks = self.names()
        self.assertIn("Code size stays within limits", checks)
        # Without the interpreter's path, which differs between machines.
        commands = [c[1:] for c in checks["Code size stays within limits"] if c[:1] == [pp.PY]]
        self.assertEqual(len(commands), 2, "Python commands of the code size check")
        self.assertIn(["tooling/tests/gates/test_code_size.py"], commands)
        self.assertIn(["tooling/gates/code-size.py", "--base", "HEAD"], commands)

    # A step behind hashFiles() for a file that is gone passes on every pull request and checks
    # nothing (#374 T8).
    def test_every_script_a_workflow_runs_is_there(self):
        root = os.path.join(HERE, "..")
        missing = sorted(
            f"{flow}: {path}"
            for flow, _, jobs in workflows()
            for job in jobs.values()
            for step in job.get("steps", [])
            for path in re.findall(r"python3? +([\w./-]+\.py)\b", step.get("run", ""))
            if not os.path.isfile(os.path.join(root, path))
        )
        self.assertFalse(missing, "scripts a workflow runs that are not in the repository")

    def test_what_only_a_pull_request_has_is_a_skip_that_names_it(self):
        checks = self.names()
        self.assertEqual(checks["Branch, title, commits and Jira keys agree"], "skip: pass --title")
        self.assertEqual(checks["Description uses the template"], "skip: pass --body <file>")
        self.assertTrue(checks["A track's breaks replay"].startswith("skip: needs Linux"))
        # Without the interpreter's path, which differs between machines.
        frozen = [c[1:] for c in checks["Frozen files stay unedited"] if c[:1] == [pp.PY]]
        self.assertEqual(len(frozen), 2, "Python commands of the frozen files check")
        self.assertEqual(frozen[0], ["tooling/gates/invariants.py", "HEAD", "HEAD"])
        # A test or an assert removed is a warning there, after the refusals (#374 Q3).
        self.assertEqual(frozen[1], ["tooling/gates/lost-asserts.py", "HEAD", "HEAD"])
        self.assertEqual(checks["Links in the Markdown touched"], [[pp.PY, "tooling/gates/check-links.py", "README.md"]])

    def test_every_ci_job_has_a_time_limit(self):
        # One run on 11 Nov took about 40 minutes (#212, S16).
        for flow, _, jobs in workflows():
            for key, job in jobs.items():
                self.assertIsInstance(job.get("timeout-minutes"), int, f"{flow}: job {key} has no timeout-minutes")

    def shard_job(self):
        """The one job of tests.yml that runs the driver's tests in shards, and that step's run text."""
        found = [(job, step["run"]) for flow, _, jobs in workflows() if flow == "tests.yml" for job in jobs.values()
                 for step in job.get("steps", []) if "test-parallel.py" in step.get("run", "")]
        self.assertEqual(len(found), 1, "tests.yml has not one job that runs the driver's tests in shards")
        return found[0]

    def test_each_shard_of_the_drivers_tests_has_a_time_budget(self):
        # #374 Z7: past 5 minutes a shard has outgrown its budget.
        job, _ = self.shard_job()
        self.assertEqual(job.get("timeout-minutes"), 5, "a shard of the driver's tests has no 5-minute budget")
        serial = [step for flow, _, jobs in workflows() if flow == "tests.yml" for job in jobs.values()
                  for step in job.get("steps", []) if "-s driver/tests" in step.get("run", "")]
        self.assertFalse(serial, "tests.yml still runs the driver's tests one after another")

    def test_the_matrix_lists_every_shard_the_command_names(self):
        job, run = self.shard_job()
        shards = re.search(r"--shard \$\{\{ matrix\.shard \}\}/(\d+)", run)
        self.assertIsNotNone(shards, "the shard job's command has no --shard ${{ matrix.shard }}/N")
        n = int(shards.group(1))
        matrix = (job.get("strategy") or {}).get("matrix") or {}
        self.assertEqual(matrix.get("shard"), list(range(1, n + 1)),
                         "the matrix does not list shards 1 to N: a shard no job runs loses its tests")
        self.assertRegex(run, r"-j 1(\s|$)", "a shard runs its files at once: tests that fail under load will")
        self.assertIs((job.get("strategy") or {}).get("fail-fast"), False,
                      "a failed shard cancels the others, and their failures are not shown")

    def test_the_dashboards_tests_and_the_style_check_still_run(self):
        # A hold: the Tests job waits for whatever jobs there are, so a job that lost its step is not missed by it.
        runs = [step.get("run", "") for flow, _, jobs in workflows() if flow == "tests.yml" for job in jobs.values()
                for step in job.get("steps", [])]
        self.assertTrue([r for r in runs if "-s dashboard/tests" in r], "tests.yml no longer runs the dashboard's tests")
        self.assertTrue([r for r in runs if "ruff check" in r], "tests.yml no longer runs the style check")

    def test_the_tests_check_sums_up_every_job_and_runs_when_one_failed(self):
        [jobs] = [jobs for flow, _, jobs in workflows() if flow == "tests.yml"]
        named = [key for key, job in jobs.items() if job.get("name") == "Tests"]
        self.assertEqual(len(named), 1, "jobs of tests.yml named Tests")
        job = jobs[named[0]]
        self.assertEqual(job.get("if"), "always()",
                         "the Tests job is skipped, which counts as passed, when a job before it fails")
        self.assertEqual(sorted(job.get("needs") or []), sorted(k for k in jobs if k != named[0]),
                         "the Tests job does not wait for every other job of tests.yml")
        [step] = job.get("steps") or [{}]
        self.assertEqual((step.get("env") or {}).get("RESULTS"), "${{ join(needs.*.result, ' ') }}",
                         "the Tests job does not read the result of every job it waits for")
        run = step.get("run", "")
        self.assertIn('[ -n "$RESULTS" ] || exit 1', run, "the Tests job passes when it read no result at all")
        # The script's one passing case is `success`: a failed, cancelled or skipped job fails the check.
        self.assertEqual(re.findall(r"(\S+)\) ;;", run), ["success"], "the Tests job lets a job that did not succeed pass")
        self.assertIn("*) exit 1 ;;", run, "the Tests job does not fail on a job that did not succeed")

    def test_a_check_that_ran_prints_its_seconds_and_the_run_its_total(self):
        # The pull request times count reads each check's seconds from these lines; a check that
        # ran nothing reads no clock and keeps its line as it was.
        found = [
            ("A check", [[pp.PY, "-c", "pass"]]),
            ("N check", []),
            ("B check", "skip: why"),
            ("C check", [[pp.PY, "-c", "import sys; print('boom'); sys.exit(1)"]]),
        ]
        ticks = iter([0.0, 1.0, 3.5, 4.0, 5.5, 10.0])
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with tempfile.TemporaryDirectory() as kept, \
                mock.patch.object(pp, "checks", lambda *args: found), \
                mock.patch.object(pp, "clock", lambda: next(ticks), create=True), \
                mock.patch.object(pp, "KEPT", kept), contextlib.redirect_stdout(out):
            code = pp.main(["--base", "HEAD"])
            out.flush()
        lines = out.buffer.getvalue().decode("utf-8").splitlines()
        self.assertEqual(code, 1)
        self.assertEqual(len(lines), 5, "lines pre-push.py printed")
        self.assertEqual(lines[0], "ok   A check [2.5s]")
        self.assertEqual(lines[1], "ok   N check: nothing to run")
        self.assertEqual(lines[2], "skip B check: why")
        self.assertTrue(lines[3].startswith("FAIL C check [1.5s]: boom (kept: "), "the FAIL line has no seconds")
        self.assertEqual(lines[4], "pre-push: 1 check(s) failed [10.0s]")

    def test_a_warning_of_a_check_that_passed_is_printed_after_its_line(self):
        # lost-asserts.py warns and exits 0: its WARN lines are all pre-push.py shows of it (#374 Q3).
        found = [("A check", [[pp.PY, "-c", "print('$ x'); print('WARN tests/test_a.py: x'); print('OK: y')"]])]
        ticks = iter([0.0, 1.0, 3.5, 5.0])
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with mock.patch.object(pp, "checks", lambda *args: found), \
                mock.patch.object(pp, "clock", lambda: next(ticks), create=True), contextlib.redirect_stdout(out):
            code = pp.main(["--base", "HEAD"])
            out.flush()
        lines = out.buffer.getvalue().decode("utf-8").splitlines()
        self.assertEqual(len(lines), 3, "lines pre-push.py printed")
        self.assertEqual(lines[0], "ok   A check [2.5s]")
        self.assertEqual(lines[1], "WARN tests/test_a.py: x")
        self.assertEqual(lines[2], "pre-push: every local check passed [5.0s]")
        self.assertEqual(code, 0)

    def test_the_frozen_files_job_warns_of_a_test_or_an_assert_removed(self):
        jobs = {flow: jobs for flow, _, jobs in workflows()}["pr-checks.yml"]
        self.assertIn("invariants", jobs)
        runs = [step.get("run", "") for step in jobs["invariants"].get("steps", [])]
        self.assertTrue(any("tooling/gates/lost-asserts.py" in run for run in runs),
                        "no step of the invariants job runs tooling/gates/lost-asserts.py")

    def test_the_settings_are_checked_on_a_schedule(self):
        # #211 N2: a setting that drifts from the documents fails where it is seen.
        on = {flow: on for flow, on, _ in workflows()}["setup-check.yml"]
        self.assertIn("schedule", on)
        self.assertIn("workflow_dispatch", on)


if __name__ == "__main__":
    unittest.main()
