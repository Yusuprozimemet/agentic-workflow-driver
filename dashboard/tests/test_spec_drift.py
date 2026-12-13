"""The dashboard's numbers move when they should and only then.

Each drift test builds a small git repository, one commit per merge, and runs spec-drift.py's
trajectory over it. Needs git and numpy. The rest of spec-drift.py's tests are in the
test_spec_drift_*.py files beside this one, one concern each, and take the harness below from
here (Repo, DataBranch, use_project, patch_all, a_day and the loaded module).

    python dashboard/tests/test_spec_drift.py
"""
import contextlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build")
spec = importlib.util.spec_from_file_location("spec_drift", os.path.join(HERE, "spec-drift.py"))
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)


def split_modules(name):
    """spec-drift.py and the modules it is split into that hold name: what was one global is a
    name in each module that reads it, and a test patches them all."""
    mods = (sd, *(sys.modules[m] for m in sorted(sys.modules) if m.startswith("spec_drift_")))
    return [m for m in mods if hasattr(m, name)]


def setall(name, value):
    for m in split_modules(name):
        setattr(m, name, value)


@contextlib.contextmanager
def patch_all(name, new=None, **kwargs):
    """mock.patch.object on every module that holds name, with one mock or value for all."""
    new = mock.MagicMock(**kwargs) if new is None else new
    with contextlib.ExitStack() as stack:
        for m in split_modules(name):
            stack.enter_context(mock.patch.object(m, name, new))
        yield new


# The gh calls the build makes for GitHub's counts, written out so a changed call fails the tests.
NEWEST_PR = ("pr", "list", "--state", "all", "--limit", "1", "--json", "number", "-q", ".[0].number // 0")
TOTAL_RUNS = ("api", "repos/{owner}/{repo}/actions/runs?per_page=1", "-q", ".total_count")
PLAN = "# Plan\n\nThe plan names `FooService` and `bar_table`.\n"


DAY = "# Day 01\n\nThe day adds `FooService`, then the rest of the day.\n"


# The source project's file under neutral names: its two tests renamed to another stem,
# its six directory moves, its Verify base, its four services by package, and its infra workflow.
PROJECT = dict(
    renamed=[[296, "OrdersUserDeletedConsumerIT", "UserDeletedConsumerTest"],
             [298, "CircuitBreakerIT", "StockLookupBreakerTest"]],
    moved=[[174, "core/stock", "services/stock-service"], [224, "core/pricing", "services/pricing-service"],
           [296, "core/orders", "services/order-service"], [315, "core", "services/account-service"],
           [416, "services/account-service/docs", "docs/system"],
           [419, "services/account-service/app", "services/account-service"]],
    verify_bases=["core"], package_root="org.example.shop",
    services=dict(auth="account", user="account", profile="account", account="account", stock="stock",
                  catalog="stock", saved="orders", orders="orders", pricing="pricing"),
    infra_workflow="infra.yaml")


def use_project(test, fields):
    """fields as the project file, read as spec-drift.py reads its own, until the test ends."""
    folder = tempfile.mkdtemp(prefix="spec-drift-config-")
    test.addCleanup(shutil.rmtree, folder, True)
    path = os.path.join(folder, "config.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(fields, f)
    for name, value in sd.project_config(path).items():
        test.addCleanup(setall, name, getattr(sd, name))
        setall(name, value)


class Repo:
    def __init__(self):
        self.path = tempfile.mkdtemp(prefix="spec-drift-test-")
        self.git("init", "-q")
        self.snaps = []

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false",
                               *args], cwd=self.path, capture_output=True, text=True, check=True).stdout

    def merge(self, files):
        """One commit, standing in for one merge on main."""
        for name, text in files.items():
            full = os.path.join(self.path, name)
            if text is None:  # deleted, or moved when the new path is in the same merge
                os.remove(full)
                continue
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", f"merge {len(self.snaps)}")
        n = len(self.snaps)
        self.snaps.append(dict(sha=self.git("rev-parse", "--short", "HEAD").strip(), date="2026-09-20",
                               pr=n or None, title=f"Day 01 track A: {n}", branch="day-01/track-a-x" if n else ""))
        return self

    def rows(self):
        return self.inside(lambda blobs: sd.trajectory([dict(s) for s in self.snaps], blobs)[0])

    def inside(self, fn):
        """fn(blobs), run in the repository."""
        cwd = os.getcwd()
        os.chdir(self.path)
        try:
            with sd.Blobs() as blobs:
                return fn(blobs)
        finally:
            os.chdir(cwd)

    def close(self):
        shutil.rmtree(self.path, ignore_errors=True)


def a_day(n, ticked=1, total=1, kinds=(), titles=()):
    return dict(day=n, status="provisional", criteria=dict(ticked=ticked, total=total),
                prs=[dict(kind=k, title=t) for k, t in zip(kinds, list(titles) + [""] * len(kinds))],
                tracks=["A"], tracks_merged=[], track_work={"A": "work"})


class DataBranch:
    """A repository whose remote holds a dashboard-data branch with these files ({name: text}), or no such
    branch with None; sd.PAGE points into it and sd.data_branch() has fetched it. The working tree holds
    other files of the same names: the page must not read them."""

    def __init__(self, files):
        self.files = files

    def __enter__(self):
        self.tmp = tempfile.mkdtemp()
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
        repo, origin = os.path.join(self.tmp, "repo"), os.path.join(self.tmp, "origin.git")
        git = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, env=env, check=True)  # noqa: E731
        subprocess.run(["git", "init", "-q", "--bare", origin], capture_output=True, check=True)
        subprocess.run(["git", "init", "-q", repo], capture_output=True, check=True)
        git("remote", "add", "origin", origin)
        page = os.path.join(repo, "docs", "dashboard")
        os.makedirs(page)
        if self.files is not None:
            git("checkout", "-q", "--orphan", "dashboard-data")
            for name, text in self.files.items():
                with open(os.path.join(page, name), "w", encoding="utf-8", newline="\n") as f:
                    f.write(text)
            git("add", "-A")
            git("commit", "-q", "--allow-empty", "-m", "count")
            git("push", "-q", "origin", "dashboard-data")
        for name in sd.DATA_FILES:
            with open(os.path.join(page, name), "w", encoding="utf-8") as f:
                f.write('{"left": "in the working tree"}')
        self.patch = patch_all("PAGE", page)
        self.patch.__enter__()
        self.saved = dict(sd.DATA)
        sd.data_branch()
        return self

    def __exit__(self, *exc):
        self.patch.__exit__(None, None, None)
        sd.DATA.update(self.saved)
        shutil.rmtree(self.tmp, ignore_errors=True)


class SpecDriftTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo().merge({"plan.md": PLAN, "specs/day-01-x.md": DAY, "src/App.java": "class App {}\n"})

    def tearDown(self):
        self.repo.close()

    def test_code_that_names_a_spec_name_narrows_the_gap(self):
        rows = self.repo.merge({"src/Foo.java": "class FooService {}\n"}).rows()
        self.assertIsNone(rows[0]["gap_full"])  # no spec name in the code: no direction to compare
        self.assertLess(rows[1]["gap_full"], 90.0)

    def test_name_coverage_is_the_share_of_spec_names_the_code_has(self):
        rows = self.repo.merge({"src/Foo.java": "class FooService { FooService f; }\n"}).rows()
        self.assertEqual((rows[0]["name_coverage"], rows[1]["name_coverage"]), (0.0, 0.5))  # bar_table not yet
        rows = self.repo.merge({"src/Bar.java": "bar_table b;\n"}).rows()
        self.assertEqual(rows[2]["name_coverage"], 1.0)
        rows = self.repo.merge({"plan.md": "# Plan\n\nThe plan names nothing.\n"}).rows()
        self.assertEqual(rows[3]["name_coverage"], 1.0)  # bar_table, in the code only, is not asked for

    def test_jaccard_counts_a_name_the_specs_dropped_but_the_code_keeps(self):
        rows = self.repo.merge({"src/Foo.java": "class FooService { bar_table b; }\n"}).rows()
        self.assertEqual((rows[1]["name_coverage"], rows[1]["jaccard"]), (1.0, 1.0))
        rows = self.repo.merge({"plan.md": "# Plan\n\nThe plan names nothing.\n"}).rows()
        self.assertEqual((rows[2]["name_coverage"], rows[2]["jaccard"]), (1.0, 0.5))  # bar_table: code only
        self.assertEqual((rows[1]["names_kept"], rows[2]["names_kept"]), (0, 1))

    def test_a_file_under_specs_is_never_code_whatever_its_extension(self):
        # A break manifest copies the spec's names: at #25 one moved the gap with no code changed.
        rows = self.repo.merge({"src/Foo.java": "class FooService {}\n"}).rows()
        rows = self.repo.merge({"specs/breaks/day-01.json": '{"names": ["FooService", "bar_table"]}\n',
                                "specs/notes.py": "bar_table = 1\n"}).rows()
        for field in ("gap_full", "name_coverage", "jaccard", "coverage"):
            self.assertEqual(rows[2][field], rows[1][field], field)
        self.assertEqual(rows[2]["name_coverage"], 0.5)  # bar_table is only under specs/

    def test_a_spec_name_that_is_a_file_or_folder_in_the_code_is_in_the_code(self):
        # On Bearing 36 of the 41 names missing at its twelfth Day were test files the specs cite by path.
        rows = self.repo.merge({"plan.md": PLAN + "Tested in `tests/test_widget.py`, under `src/foo_parts/`.\n",
                                "tests/test_widget.py": "def test_it():\n    pass\n",
                                "src/foo_parts/a.txt": "x\n"}).rows()
        self.assertEqual(rows[1]["name_coverage"], 0.5)  # test_widget and foo_parts; not FooService or bar_table
        self.assertLess(rows[1]["gap_full"], 90.0)

    def test_a_file_name_outside_the_code_does_not_count(self):
        rows = self.repo.merge({"plan.md": PLAN + "Tested in `tests/test_widget.py`.\n",
                                "docs/test_widget.md": "notes\n", "specs/breaks/test_widget.json": "{}\n",
                                "data/test_widget.csv": "x\n"}).rows()
        self.assertEqual(rows[1]["name_coverage"], 0.0)

    def test_a_python_builtin_name_is_not_a_spec_name(self):
        # The specs cite Python's errors to describe a failure; Bearing's code was never meant to hold them.
        rows = self.repo.merge({"plan.md": PLAN + "It fails with an `ImportError` or a `SyntaxWarning`.\n"}).rows()
        self.assertEqual(rows[1]["spec_names"], rows[0]["spec_names"])

    def test_a_name_in_a_test_or_a_script_still_counts_as_code(self):
        rows = self.repo.merge({"tests/test_foo.py": "FooService = None\n", "scripts/bar.py": "bar_table = 1\n"}).rows()
        self.assertEqual(rows[1]["name_coverage"], 1.0)

    def test_a_name_only_in_a_test_or_a_script_is_code_but_not_production(self):
        self.addCleanup(sd.CACHE.clear)
        rows = self.repo.merge({"tests/test_foo.py": "FooService = None\n", "scripts/bar.py": "bar_table = 1\n",
                                "experiments/e1/cases.json": '{"names": "FooService bar_table"}\n'}).rows()
        self.assertEqual((rows[1]["name_coverage"], rows[1]["prod_name_coverage"]), (1.0, 0.0))
        self.assertEqual((rows[1]["spec_names"], rows[1]["names_in_code"], rows[1]["names_in_prod"]), (2, 2, 0))
        self.assertEqual(sd.CACHE["code"][self.repo.snaps[1]["sha"]],
                         {"FooService": {"tests/test_foo.py": 1, "experiments/e1/cases.json": 1},
                          "bar_table": {"scripts/bar.py": 1, "experiments/e1/cases.json": 1}})

    def test_a_name_outside_production_is_listed_once_with_each_place_and_path(self):
        rows = self.repo.merge({"tests/test_foo.py": "FooService = None\n", "scripts/foo.py": "FooService = 1\n",
                                "scripts/foo2.py": "FooService = 2\n"}).rows()
        self.assertEqual(rows[1]["names_outside_prod"],
                         {"FooService": {"test": ["tests/test_foo.py"], "tooling": ["scripts/foo.py", "scripts/foo2.py"]}})
        self.assertEqual(rows[1]["names_absent"], ["bar_table"])
        rows = self.repo.merge({"src/Foo.java": "class FooService {}\n"}).rows()
        self.assertEqual((rows[2]["names_outside_prod"], rows[2]["names_absent"]), ({}, ["bar_table"]))
        rows = self.repo.merge({"src/Foo.java": None}).rows()
        self.assertEqual(list(rows[3]["names_outside_prod"]), ["FooService"])
        rows = self.repo.merge({"tests/test_foo.py": None, "scripts/foo.py": None, "scripts/foo2.py": None}).rows()
        self.assertEqual((rows[4]["names_outside_prod"], rows[4]["names_absent"]), ({}, ["FooService", "bar_table"]))

    def test_a_name_in_production_raises_production_coverage_and_its_removal_lowers_it(self):
        self.repo.merge({"tests/test_foo.py": "FooService = None\n"})
        rows = self.repo.merge({"src/Foo.java": "class FooService {}\n"}).rows()
        self.assertEqual([r["prod_name_coverage"] for r in rows], [0.0, 0.0, 0.5])
        self.assertEqual([r["names_in_prod"] for r in rows], [0, 0, 1])
        rows = self.repo.merge({"src/Foo.java": None}).rows()
        self.assertEqual((rows[3]["name_coverage"], rows[3]["prod_name_coverage"]), (0.5, 0.0))

    def test_a_line_is_split_where_it_was_before_the_path_was_kept(self):
        # str.splitlines also ends a line at a form feed; git grep does not, so after a comment the name still counts.
        rows = self.repo.merge({"src/Foo.java": "// note\x0cclass FooService {}\n"}).rows()
        self.assertEqual((rows[1]["name_coverage"], rows[1]["names_in_prod"]), (0.5, 1))

    def test_production_coverage_skips_comments_and_with_no_spec_name_is_not_measured(self):
        rows = self.repo.merge({"src/Foo.java": "// FooService\nclass Foo {} // bar_table\n"}).rows()
        self.assertEqual((rows[1]["prod_name_coverage"], rows[1]["names_in_prod"]), (0.0, 0))
        rows = self.repo.merge({"plan.md": "# Plan\n", "specs/day-01-x.md": "# Day 01\n",
                                "src/Foo.java": "class FooService { bar_table b; }\n"}).rows()
        self.assertEqual((rows[2]["prod_name_coverage"], rows[2]["name_coverage"], rows[2]["spec_names"]), (None, None, 0))

    def test_a_failed_blob_read_names_the_commit_and_the_path(self):
        sha = self.repo.snaps[0]["sha"]

        def read_after_git_dies(blobs):
            self.assertEqual(blobs.read(sha, "no/such/file"), "")  # missing is not a failure
            blobs.proc.kill()
            blobs.proc.wait()
            return blobs.read(sha, "plan.md")
        with self.assertRaises(RuntimeError) as failed:
            self.repo.inside(read_after_git_dies)
        self.assertIn(f"plan.md at {sha}", str(failed.exception))

    def test_a_run_from_the_cache_reads_what_a_fresh_one_does(self):
        # Merge 1 is cached before any spec names BazClient; merge 2's spec does, which shifts
        # every name's place in the vocabulary.
        self.addCleanup(sd.CACHE.clear)
        self.repo.merge({"src/Baz.java": "class BazClient { FooService f; }\n"})
        sd.CACHE.clear()
        self.repo.rows()
        self.repo.merge({"specs/day-01-x.md": DAY + "It calls `BazClient`.\n", "src/Use.java": "BazClient b;\n"})
        calls, real = [], sd.run
        setall("run", lambda *a: calls.append(a) or real(*a))
        try:
            cached = self.repo.rows()
            sd.CACHE.clear()
            fresh_from = len(calls)
            fresh = self.repo.rows()
        finally:
            setall("run", real)
        self.assertEqual(cached, fresh)
        self.assertLess(fresh_from, len(calls) - fresh_from)

    def test_every_module_of_the_script_is_one_of_its_sources(self):
        # The two tests below loop over SOURCES: a module left out of it would pass them both.
        pipeline = os.path.join(HERE, "pipeline")
        inside = sorted(f"pipeline/{folder}/{n}" for folder in os.listdir(pipeline)
                        if os.path.isdir(os.path.join(pipeline, folder))
                        for n in os.listdir(os.path.join(pipeline, folder)) if re.fullmatch(r"spec_drift_\w+\.py", n))
        self.assertEqual(len(inside), 29)  # 11 modules, and the 18 views beside spec_drift_views.py (the cell's the newest)
        self.assertEqual(sorted(sd.SOURCES), sorted(["spec-drift.py", *inside]))

    def test_a_change_to_a_file_that_makes_the_cache_starts_it_over(self):
        # The script is split into modules in dashboard/build/pipeline/: an edit to the git reader starts the cache
        # over, and an edit to a view keeps it (dashboard/tests/test_spec_drift_speed.py has each part).
        folder = tempfile.mkdtemp(prefix="spec-drift-split-")
        self.addCleanup(shutil.rmtree, folder, True)
        for name in sd.SOURCES:
            os.makedirs(os.path.dirname(os.path.join(folder, name)), exist_ok=True)
            shutil.copy(os.path.join(HERE, name), os.path.join(folder, name))
        self.addCleanup(setattr, sd, "__file__", sd.__file__)
        self.addCleanup(sd.CACHE.clear)
        sd.__file__ = os.path.join(folder, "spec-drift.py")
        cache = os.path.join(folder, "c.json")
        sd.load_cache(cache)
        sd.CACHE["git"] = {"k": "v"}
        sd.save_cache(cache)
        sd.load_cache(cache)
        self.assertEqual(sd.CACHE["git"], {"k": "v"})
        with open(os.path.join(folder, "pipeline", "counts", "spec_drift_views.py"), "a", encoding="utf-8") as f:
            f.write("# edited\n")
        sd.load_cache(cache)
        self.assertEqual(sd.CACHE["git"], {"k": "v"})
        with open(os.path.join(folder, "pipeline", "sources", "spec_drift_git.py"), "a", encoding="utf-8") as f:
            f.write("# edited\n")
        sd.load_cache(cache)
        self.assertEqual(sorted(sd.CACHE), ["made_by"])

    def test_a_comment_naming_a_spec_name_is_not_code(self):
        rows = self.repo.merge({"src/Foo.java": "// FooService comes later\n /* FooService */\n",
                                "src/V1.sql": "-- bar_table comes later\nSELECT 1; -- bar_table\n",
                                "run.sh": "# FooService\n"}).rows()
        self.assertIsNone(rows[1]["gap_full"])

    def test_a_later_spec_name_does_not_move_an_earlier_gap(self):
        self.repo.merge({"src/Foo.java": "class FooService { BazClient baz; }\n"})
        before = self.repo.rows()[1]["gap_full"]
        self.repo.merge({"specs/day-01-x.md": DAY + "It calls `BazClient`.\n"})
        self.assertEqual(self.repo.rows()[1]["gap_full"], before)

    def test_a_file_under_kit_is_tooling_and_not_code_the_gap_reads(self):
        self.repo.merge({"src/Foo.java": "class FooService {}\n"})
        rows = self.repo.merge({"kit/page/data.json": '{"names": "FooService bar_table bar_table bar_table"}\n'}).rows()
        self.assertEqual(rows[2]["gap_full"], rows[1]["gap_full"])
        self.assertEqual(rows[2]["work"], dict(spec=0, context=0, prod=0, test=0, tooling=1))

    def test_each_merge_counts_its_own_lines_by_box_and_a_move_only_what_changed(self):
        rows = self.repo.merge({"src/test/FooTest.java": "a\nb\n", "CLAUDE.md": "c\n", "specs/day-01-x.md": DAY + "d\n",
                                "scripts/x.py": "e\n", "package-lock.json": "{}\n", "src/Big.java": "f\ng\nh\ni\n"}).rows()
        self.assertEqual(rows[1]["work"], dict(spec=1, context=1, prod=4, test=2, tooling=1))
        os.remove(os.path.join(self.repo.path, "src", "Big.java"))
        rows = self.repo.merge({"src/test/BigTest.java": "f\ng\nh\ni\nj\n"}).rows()
        self.assertEqual(rows[2]["work"], dict(spec=0, context=0, prod=0, test=1, tooling=0))

    def test_fixture_lines_stay_in_the_tests_box_and_are_counted_apart_for_the_ratio(self):
        rows = self.repo.merge({"tests/fixtures/expected/out.txt": "a\nb\nc\n", "tests/fixtures/make_repo.py": "d\n",
                                "tests/test_x.py": "e\nf\n", "bearing/x.py": "g\n"}).rows()
        self.assertEqual(rows[1]["work"], dict(spec=0, context=0, prod=1, test=6, tooling=0))
        self.assertEqual(rows[1]["test_fixtures"], 4)
        self.assertEqual(rows[0]["test_fixtures"], 0)

    def test_a_file_goes_in_the_first_box_its_path_matches(self):
        for path, box in [("plan.md", "spec"), ("specs/README.md", "spec"), ("specs/day-01-test-harness.md", "spec"),
                          ("CLAUDE.md", "context"), ("backend/app/README.md", "context"), (".claude/agents/x.md", "context"),
                          (".claude/settings.json", "context"), ("docs/workflow.svg", "context"),
                          ("backend/app/src/test/java/x/support/Harness.java", "test"), ("services/job/src/FooIT.java", "test"),
                          ("scripts/test_spec_drift.py", "test"), ("data/tests/conftest.py", "test"), ("web/a.spec.ts", "test"),
                          ("dashboard/build/spec-drift.py", "tooling"), (".github/workflows/ci.yml", "tooling"),
                          ("docs/dashboard/dashboard.js", "tooling"), ("backend/app/src/main/java/x/Latest.java", "prod"),
                          ("app/count.py", "prod"), ("tests/contract/test_word_rule.py", "test"),
                          ("experiments/jev/e1/build.py", "tooling"), ("experiments/jev/e1/test_build.py", "test"),
                          ("docker-compose.yml", "prod"), ("docs/dashboard/token-usage.json", None),
                          ("docs/dashboard/deployment.json", None),
                          ("frontend/package-lock.json", None), ("screenshots/a.png", None)]:
            self.assertEqual(sd.work_kind(path), box, path)
        self.assertEqual(sd.renamed_to("backend/{app => job}/src/X.java"), "backend/job/src/X.java")
        self.assertEqual(sd.renamed_to("src/{ => job}/X.java"), "src/job/X.java")
        self.assertEqual(sd.renamed_to("a.txt => b/a.txt"), "b/a.txt")

    def test_a_file_under_tooling_is_tooling(self):
        # scripts/ moved to tooling/ (#337 the guards, #338 the rest): without this, every command counted as prod.
        self.assertEqual([sd.work_kind(p) for p in ("tooling/breaks/break.py", "tooling/guards/step-guard.py", "tooling/path-map.json")],
                         ["tooling", "tooling", "tooling"])

    def test_a_pr_records_a_break_in_one_fixed_line_and_nothing_else(self):
        checklist = "- [x] Spec changes only: each check has been seen to fail (see `specs/README.md`)\n"
        for body, state in [("broken: `ISSUER` back → `AuthIT` failed 2 of 8\n", "recorded"),
                            ("- broken: the guard removed -> expected: 401 but was: 200\n", "recorded"),
                            ("broken: none → this track adds no test\nbroken: the sort reversed → 3 red\n", "recorded"),
                            ("broken: none → this track adds no test\n", "none"),
                            # The free text the regexes read before #310 is not the line.
                            ("**Broken on purpose:** `ISSUER` back. It fails 2 of 8.\n", "silent"),
                            ("Seen red, broken: the guard removed → it failed\n", "silent"),
                            ("broken: the guard removed\n", "silent"),
                            ("", "silent"), (None, "silent")]:
            self.assertEqual(sd.break_state(body and body + checklist, 310), state, body)
        self.assertEqual(sd.break_state(checklist, 310), "silent")
        self.addCleanup(setall, "BREAK_LINE_FROM_PR", sd.BREAK_LINE_FROM_PR)
        setall("BREAK_LINE_FROM_PR", 310)  # the source project asked for the line from #310
        self.assertEqual(sd.break_state("broken: the guard removed → 401\n", 309), "not measured")

    def test_a_new_project_reads_the_break_line_from_its_first_pr(self):
        self.assertEqual(sd.BREAK_LINE_FROM_PR, 0)
        self.assertEqual(sd.break_state("broken: the guard removed → 401\n", 1), "recorded")
        self.assertEqual(sd.break_state("No break.\n", 7), "silent")

    def test_ci_counts_each_pushed_commit_once_and_only_pull_request_runs(self):
        run = lambda sha, result, flow="PR checks", event="pull_request": dict(
            headBranch="day-01/track-a-x", headSha=sha, conclusion=result, workflowName=flow, event=event)
        runs = [run("a", "failure"), run("a", "failure", "Backend CI/CD"), run("a", "success", "Dashboard"),
                run("b", "success"), run("b", "cancelled", "Backend CI/CD"), run("c", "failure", event="push")]
        self.assertEqual(sd.ci_pushes(runs), {"day-01/track-a-x": (2, 1, ["Backend CI/CD", "PR checks"])})

    def test_the_clock_reads_each_merged_prs_opening_merge_and_the_span_of_its_checks(self):
        pr = lambda n, title, branch, state="MERGED": dict(number=n, title=title, headRefName=branch, state=state, body="",
                                                          createdAt=f"2026-01-02T09:{n}0:00Z", mergedAt=f"2026-01-02T10:{n}0:00Z" if state == "MERGED" else None)
        prs = {1: pr(1, "Day 02 track A: x", "day-02/track-a-x"), 2: pr(2, "Day 02 track B: y", "day-02/track-b-y", "OPEN"), 3: pr(3, "Faster tests", "tooling/faster")}
        run = lambda branch, sha, result, start, end, event="pull_request": dict(headBranch=branch, headSha=sha, conclusion=result, workflowName="PR checks",
                                                                                event=event, createdAt=f"2026-01-02T{start}:00Z", updatedAt=f"2026-01-02T{end}:00Z")
        runs = [run("day-02/track-a-x", "a", "failure", "09:11", "09:15"), run("day-02/track-a-x", "a", "success", "09:12", "09:16"),
                run("day-02/track-a-x", "b", "success", "09:40", "09:44"),
                run("day-02/track-a-x", "c", "success", "09:50", "09:52", event="push"), run("day-02/track-b-y", "d", "success", "09:21", "09:25")]
        got = sd.clock(prs, runs, sessions=[])
        self.assertEqual(got["sessions"], [])
        self.assertEqual([(p["number"], p["day"], p["kind"], p["branch"], p["opened"], p["merged"]) for p in got["prs"]],
                         [(1, 2, "code", "day-02/track-a-x", "2026-01-02T09:10:00Z", "2026-01-02T10:10:00Z"),
                          (3, None, "other", "tooling/faster", "2026-01-02T09:30:00Z", "2026-01-02T10:30:00Z")])
        # The checks span the first start to the last end of the pull request's own runs, a push run left out.
        # And the stretches they were running in: two runs of one push that overlap are one stretch, and the 24
        # minutes between the two pushes are in neither. Three workflow runs, two pushes.
        self.assertEqual([p["checks"] for p in got["prs"]], [dict(
            start="2026-01-02T09:11:00Z", end="2026-01-02T09:44:00Z", runs=3, failed=1, pushes=2,
            spans=[["2026-01-02T09:11:00Z", "2026-01-02T09:16:00Z", 1], ["2026-01-02T09:40:00Z", "2026-01-02T09:44:00Z", 0]]), None])
        # Without the sessions file, no sessions; nothing fails.
        self.assertIsInstance(sd.clock({}, [])["sessions"], list)

    def test_the_clock_ends_a_prs_checks_at_its_merge_and_counts_the_runs_that_never_ran(self):
        # PR #147's shape: the first push's runs sat queued until GitHub cancelled them two and a half days
        # after the merge, the second push's never left the queue, the third push's ran and passed.
        pr = dict(number=147, title="Sessions in a container", headRefName="plan/x", state="MERGED", body="",
                  createdAt="2026-11-11T20:17:34Z", mergedAt="2026-11-11T21:09:31Z")
        run = lambda sha, result, start, end: dict(headBranch="plan/x", headSha=sha, conclusion=result, workflowName="Tests",
                                                   event="pull_request", createdAt=start, updatedAt=end)
        runs = [run("a", "cancelled", "2026-11-11T20:17:38Z", "2026-11-14T05:25:15Z"),
                run("b", "", "2026-11-11T20:35:48Z", "2026-11-11T20:35:48Z"),
                run("c", "success", "2026-11-11T21:05:16Z", "2026-11-11T21:08:17Z")]
        checks = sd.clock({147: pr}, runs, sessions=[])["prs"][0]["checks"]
        # Nothing on a pull request is waited on after it merged: the queued runs end at the merge, not days later.
        self.assertEqual(checks, dict(start="2026-11-11T20:17:38Z", end="2026-11-11T21:09:31Z", runs=3, failed=0, pushes=3,
                                      cancelled=1, unfinished=1, spans=[["2026-11-11T20:17:38Z", "2026-11-11T21:09:31Z", 0]]))

    def test_the_clock_gives_area_work_no_day_even_when_its_branch_names_one(self):
        pr = dict(number=33, title="Status", headRefName="specs/status-day-05", state="MERGED", body="",
                  createdAt="2026-01-02T09:00:00Z", mergedAt="2026-01-02T10:00:00Z")
        self.assertIsNone(sd.clock({33: pr}, [], sessions=[])["prs"][0]["day"])

    def test_the_page_is_given_when_the_transcripts_were_last_counted_or_nothing(self):
        with DataBranch({"sessions.json": "[]\n"}):
            self.assertIsNone(sd.counted())  # before the first count reached the branch
        with DataBranch({"counted.json": '{"at": "2026-11-08T20:00:00+01:00"}\n'}):
            self.assertEqual(sd.counted(), dict(at="2026-11-08T20:00:00+01:00"))

    def test_a_gh_list_as_long_as_its_limit_is_refused(self):
        real = sd.run
        try:
            setall("run", lambda *args: "[" + ",".join(["{}"] * n) + "]")
            n = 2
            self.assertEqual(len(sd.gh_list(3, "pr", "list")), 2)
            n = 3
            with self.assertRaisesRegex(SystemExit, "pr list returned its limit of 3"):
                sd.gh_list(3, "pr", "list")
        finally:
            setall("run", real)

    def test_a_gh_list_of_a_thousand_is_refused_under_a_larger_limit(self):
        # GitHub gives at most 1,000 for a filtered run list, so 1,000 may be cut whatever the limit.
        real = sd.run
        try:
            setall("run", lambda *args: "[" + ",".join(["{}"] * 1000) + "]")
            with self.assertRaisesRegex(SystemExit, "run list returned 1000"):
                sd.gh_list(5000, "run", "list")
            setall("run", lambda *args: "[" + ",".join(["{}"] * 999) + "]")
            self.assertEqual(len(sd.gh_list(5000, "run", "list")), 999)
        finally:
            setall("run", real)

    def test_an_infra_run_whose_artifact_does_not_download_is_skipped(self):
        def fake(*args):
            if args[2] == "list":
                self.assertEqual(args[4], "infra.yaml")
                return json.dumps([dict(databaseId=2, headSha="b" * 40, conclusion="failure",
                                        createdAt="2026-10-08T10:00:00Z", url="u2"),
                                   dict(databaseId=1, headSha="a" * 40, conclusion="success",
                                        createdAt="2026-10-07T10:00:00Z", url="u1")])
            if args[3] == "2":
                raise subprocess.CalledProcessError(1, args)
            with open(os.path.join(args[-1], "infra-summary.json"), "w", encoding="utf-8") as f:
                json.dump({"criteria": {"C32.2": "pass"}}, f)
            return ""
        real = sd.run
        try:
            setall("run", fake)
            got = sd.infra("infra.yaml")
        finally:
            setall("run", real)
        self.assertEqual([r["sha"] for r in got["runs"]], ["bbbbbbb", "aaaaaaa"])
        self.assertEqual(got["latest"], dict(sha="aaaaaaa", conclusion="success", date="2026-10-07", url="u1",
                                             summary={"criteria": {"C32.2": "pass"}}))

    def test_with_no_github_remote_there_are_no_prs_and_a_note_says_so(self):
        def fake(*args):
            if args[1:3] == ("repo", "view"):
                if remote:
                    return "me"
                raise subprocess.CalledProcessError(1, args, stderr="no git remotes found")
            if args[1:] in (NEWEST_PR, TOTAL_RUNS):
                return "2"
            if args[1:3] == ("pr", "list"):
                return json.dumps([dict(number=1, author=dict(login="me")), dict(number=2, author=dict(login="x"))])
            return "[]"
        real = sd.run
        try:
            setall("run", fake)
            remote = False
            self.assertEqual(sd.github(), ([], [], sd.NO_REMOTE))
            remote = True
            self.assertEqual(sd.github(), ([dict(number=1, author=dict(login="me"))], [], None))
        finally:
            setall("run", real)
        self.assertTrue(sd.NO_REMOTE.startswith("No GitHub remote"))

    def test_the_limits_follow_githubs_own_counts_so_a_growing_repository_is_not_refused(self):
        # D1 (#374): fixed limits of 5,000 runs and 500 PRs stopped the build once the repository
        # passed them. Here GitHub counts 6,000 runs and its newest PR is #600; the fake answers
        # only the exact count calls, so a changed endpoint or query fails here.
        def fake(*args):
            if args[1:3] == ("repo", "view"):
                return "me"
            if args[1:] == NEWEST_PR:
                return "600"
            if args[1:] == TOTAL_RUNS:
                return "6000"
            limit = int(args[args.index("--limit") + 1])
            n = 6000 if args[1:3] == ("run", "list") else 600
            return json.dumps([dict(author=dict(login="me"))] * min(n, limit))
        real = sd.run
        try:
            setall("run", fake)
            try:
                prs, runs, note = sd.github()
            except SystemExit as e:
                self.fail(f"refused: {e}")
        finally:
            setall("run", real)
        self.assertEqual((len(prs), len(runs), note), (600, 6000, None))

    def test_the_deployment_is_its_checks_and_none_without_the_file(self):
        real = sd.PAGE
        setall("PAGE", tempfile.mkdtemp())
        try:
            self.assertIsNone(sd.deployment())
            checks = [dict(criterion="C35.16", name="the site answers", ok=True, detail="200", at="2026-10-10T09:00:00Z"),
                      dict(criterion="C35.17", name="login sets the cookie", ok=False, detail="no Secure",
                           at="2026-10-10T09:01:00Z")]
            with open(os.path.join(sd.PAGE, "deployment.json"), "w", encoding="utf-8") as f:
                json.dump(dict(domain="example.test", checkedAt="2026-10-10T09:01:00Z", checks=checks), f)
            self.assertEqual(sd.deployment()["checks"], checks)
        finally:
            shutil.rmtree(sd.PAGE)
            setall("PAGE", real)

    def test_the_data_names_the_commit_versions_and_draws_that_made_it(self):
        p = sd.provenance()
        self.assertRegex(p["commit"], "^[0-9a-f]{40}$")
        self.assertEqual((p["numpy"], p["chance_draws"]), (sd.np.__version__, sd.CHANCE_DRAWS))
        self.assertRegex(p["python"], r"^3\.\d+\.\d+")
        self.assertIsInstance(p["script_edited"], bool)

    def test_before_the_first_commit_the_data_names_no_commit(self):
        # a pilot's first run: git rev-parse HEAD exited 128 in a repository with no commit yet.
        empty = Repo()
        self.addCleanup(empty.close)
        script = os.path.join(empty.path, "spec-drift.py")
        open(script, "w").close()
        self.addCleanup(setattr, sd, "__file__", sd.__file__)
        sd.__file__ = script
        p = empty.inside(lambda blobs: sd.provenance())
        self.assertEqual((p["commit"], p["script_edited"]), (None, True))

    def test_an_edit_to_a_module_of_the_script_is_the_script_edited(self):
        # The script is split into modules in dashboard/build/pipeline/: an edit to one of them is an edit to it.
        repo = Repo().merge({name: "" for name in sd.SOURCES})
        self.addCleanup(repo.close)
        self.addCleanup(setattr, sd, "__file__", sd.__file__)
        sd.__file__ = os.path.join(repo.path, "spec-drift.py")
        self.assertFalse(repo.inside(lambda blobs: sd.provenance())["script_edited"])
        with open(os.path.join(repo.path, sd.SOURCES[-1]), "w", encoding="utf-8") as f:
            f.write("# edited\n")
        self.assertTrue(repo.inside(lambda blobs: sd.provenance())["script_edited"])

    def test_the_spec_rules_and_template_are_not_specs_for_the_vocabulary(self):
        # a pilot: 5 of the 8 names "missing" from its code were the source project's examples there.
        before = self.repo.inside(lambda blobs: sd.trajectory([dict(s) for s in self.repo.snaps], blobs)[2])
        self.repo.merge({"specs/README.md": "Name `AccountDeletionIT` and `savedCount`.\n",
                         "specs/_template.md": "- [ ] C28.1 **new** — `SameSite` is set.\n"})
        rows, _, vocab = self.repo.inside(lambda blobs: sd.trajectory([dict(s) for s in self.repo.snaps], blobs)[:3])
        self.assertEqual(vocab, before)
        self.assertEqual(rows[-1]["name_coverage"], rows[0]["name_coverage"])

    def test_a_day_that_runs_later_is_not_reached_by_a_higher_number(self):
        self.repo.merge({"specs/day-17-x.md": "Day 17 adds `LaterThing`.\n",
                         "specs/day-38-x.md": "Day 38 adds `PlatformThing`.\n"})
        self.repo.merge({"src/P.java": "class PlatformThing { FooService foo; }\n"})
        self.repo.snaps[-1]["branch"] = "day-38/track-a-x"
        by_number = self.repo.rows()[-1]["coverage"]
        rows, files = self.repo.inside(lambda blobs: sd.trajectory([dict(s) for s in self.repo.snaps], blobs,
                                                                   [1, 38, 17])[:2])
        self.assertEqual((by_number, rows[-1]["coverage"]), (0.667, 1.0))  # LaterThing is Day 17's
        self.assertEqual(files, ["plan.md", "specs/day-01-x.md", "specs/day-38-x.md", "specs/day-17-x.md"])
        self.repo.merge({"src/L.java": "class LaterThing {}\n"})
        self.repo.snaps[-1]["branch"] = "day-17/track-a-y"
        rows = self.repo.inside(lambda blobs: sd.trajectory([dict(s) for s in self.repo.snaps], blobs, [1, 38, 17])[0])
        self.assertEqual(rows[-1]["day"], 17)  # after 38 in the run order, though lower in number

    def test_a_wildcard_prefix_is_no_name_the_code_could_miss(self):
        self.assertFalse(sd.code_like("aws_ecs_"))
        self.assertFalse(sd.code_like("check_c34_"))
        self.assertTrue(sd.code_like("aws_ecs_service"))
        self.repo.merge({"src/Foo.java": "class FooService { FooService f; }\n"})
        rows = self.repo.merge({"specs/day-02-y.md": "It writes `aws_ecs_*`.\n", "src/Cloud.java": "aws_ecs_service e;\n"}).rows()
        self.assertEqual((rows[1]["name_coverage"], rows[2]["name_coverage"]), (0.5, 0.5))  # bar_table still missing

    def test_a_name_the_code_had_and_lost_is_retired_and_still_a_miss(self):
        self.repo.merge({"src/Foo.java": "class FooService { }\n"})
        rows = self.repo.merge({"src/Foo.java": None}).rows()
        self.assertEqual([r["names_retired"] for r in rows], [0, 0, 1])  # bar_table was never in the code
        self.assertEqual((rows[1]["name_coverage"], rows[2]["name_coverage"]), (0.5, 0.0))

    def test_code_in_the_spec_proportions_sits_below_chance(self):
        rows = self.repo.merge({"src/Foo.java": "class FooService { FooService f; bar_table b; }\n"}).rows()
        self.assertEqual((rows[0]["gap_full"], rows[0]["gap_chance"]), (None, None))  # no code: no angle
        self.assertEqual(rows[1]["gap_full"], 0.0)  # FooService twice and bar_table once, as the specs
        self.assertGreater(rows[1]["gap_chance"], 10.0)
        lo, hi = rows[1]["gap_chance_band"]
        self.assertTrue(lo <= rows[1]["gap_chance"] <= hi)
        rows = self.repo.merge({"src/Foo.java": "class FooService { bar_table a; bar_table b; }\n"}).rows()
        self.assertGreater(rows[2]["gap_full"], rows[1]["gap_full"])
        self.assertEqual(rows[2]["gap_chance"], rows[1]["gap_chance"])  # the same counts, shuffled


if __name__ == "__main__":
    unittest.main()
