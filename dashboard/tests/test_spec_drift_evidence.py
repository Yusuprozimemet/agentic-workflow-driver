"""The criteria and their evidence: what each Day's criteria cite, the tests a spec removes,
the criterion index and the evidence report.

    python dashboard/tests/test_spec_drift_evidence.py
"""
import json
import os
import shutil
import tempfile
import unittest

from test_spec_drift import sd, setall, PLAN, PROJECT, use_project, Repo


CRITERIA = """- [x] **hold** — Refused: `contract/FooIT` passes. Broken on purpose: the check removed.
      Evidence: #2: `FooIT.refuses`.
      broken: the guard removed → `expected: 401 but was: 200`
- [x] **new** — Saved in `BarIT`, or a case added to `FooIT`. Red today: no table.
      #3: a case in `FooIT.saves`.
- [ ] **new** — Not started.
"""


class EvidenceTest(unittest.TestCase):
    """A closed day's evidence: what each criterion cites, and whether its tests are still there."""

    def setUp(self):
        # The day's PR is #1, the second commit; later commits stand for later days.
        self.repo = Repo().merge({"plan.md": PLAN}).merge(
            {"src/FooIT.java": "class FooIT { void refuses() {} void saves() {} }\n"})

    def tearDown(self):
        self.repo.close()

    def state(self):
        days = [dict(day=1, status="done", prs=[dict(number=1)], evidence=sd.criteria(CRITERIA))]
        return self.repo.inside(lambda blobs: sd.evidence(days, self.repo.snaps, blobs))[0]["evidence"]

    def test_a_criterion_is_read_for_its_kind_prs_tests_and_break(self):
        hold, new, open_ = sd.criteria(CRITERIA)
        self.assertEqual((hold["kind"], hold["ticked"], hold["prs"], hold["red"]), ("hold", True, [2], True))
        self.assertEqual(hold["tests"], ["FooIT", "FooIT.refuses"])
        self.assertEqual((new["red"], open_["ticked"], open_["prs"]), (False, False, []))
        self.assertTrue(hold["claim"].startswith("Refused: `contract/FooIT` passes."), hold["claim"])
        cut = sd.criteria("- [x] **hold** — " + "x" * 130 + " `a/LongNameIT`\n")[0]["claim"]
        self.assertEqual(cut.count("`"), 0)

    def test_a_criterion_from_day_28_on_carries_its_id_and_an_older_one_none(self):
        tagged, untagged = sd.criteria("- [ ] C28.3 **new** — `FooIT` refuses.\n- [ ] **hold** — C28.3 holds.\n")
        self.assertEqual((tagged["id"], tagged["kind"], tagged["claim"]), ("C28.3", "new", "`FooIT` refuses."))
        self.assertEqual((untagged["id"], untagged["claim"]), (None, "C28.3 holds."))

    def test_a_criterion_is_seen_red_only_by_a_broken_line_with_what_it_reported(self):
        red = lambda text: sd.criteria(f"- [x] C28.1 **hold** — X. #2: `FooIT`.\n      {text}\n")[0]["red"]
        self.assertTrue(red("broken: the guard removed → `FooIT` failed 1 of 3"))
        self.assertTrue(red("broken: the sort reversed -> 31 of 31 red"))
        # A baseline, a break planned but not reported, a `none`, or the free text the regexes read
        # before #310 is not a break seen red.
        for text in ["Red today: the route does not exist.", "broken: the guard removed",
                     "broken: none → the grep is the check",
                     "Broken on purpose in #74: the auth tests reported `Tests run: 49, Failures: 8`.",
                     "Red again with the migration's revoke removed. broken: x → y"]:
            self.assertFalse(red(text), text)

    def test_a_criterion_whose_every_break_cites_the_close_was_first_broken_at_the_close(self):
        crit = sd.criteria("- [x] C28.1 **hold** — X.\n      broken: the guard removed → 1 of 3 (#40)\n"
                           "- [x] C28.2 **new** — Y.\n      broken: a → b (#40)\n      broken: c → d (#38)\n"
                           "- [x] C28.3 **new** — Z.\n      broken: a → b, as #38 showed\n"
                           "- [x] C28.4 **new** — W. #40\n      broken: none → the grep is the check\n")
        self.assertEqual([c["broke_in"] for c in crit], [[40], [38, 40], [38], []])
        day = dict(prs=[dict(number=38, kind="code"), dict(number=40, kind="close")], evidence=crit)
        # C28.2 was also broken in its track; C28.3 in a track; C28.4 records no break to judge.
        self.assertEqual(sd.broken_at_close(day), ["C28.1"])
        self.assertEqual(sd.broken_at_close(dict(day, prs=day["prs"][:1])), [])

    def test_a_spec_with_no_criterion_tagged_predates_the_evidence_format(self):
        self.assertFalse(sd.in_evidence_format(sd.criteria("- [x] Login returns 200.\n- [x] Logout clears it.\n")))
        self.assertTrue(sd.in_evidence_format(sd.criteria("- [x] Login returns 200.\n- [x] **hold** — X.\n")))
        self.assertTrue(sd.in_evidence_format(sd.criteria(CRITERIA)))

    def test_a_name_not_in_the_tree_when_the_day_ended_is_not_evidence(self):
        self.assertEqual(self.state()[1]["tests"], {"FooIT": "present", "FooIT.saves": "present"})

    def test_a_test_that_leaves_the_tree_or_can_be_skipped_is_reported(self):
        self.repo.merge({"src/FooIT.java": "@Disabled class FooIT { void refuses() {} }\n"})
        self.assertEqual(self.state()[1]["tests"], {"FooIT": "skippable", "FooIT.saves": "missing"})
        self.repo.merge({"src/FooIT.java": ""})
        self.repo.git("rm", "-q", "src/FooIT.java")
        self.repo.git("commit", "-q", "-m", "gone")
        self.repo.snaps.append(dict(self.repo.snaps[-1], sha=self.repo.git("rev-parse", "HEAD").strip()))
        self.assertEqual(set(self.state()[0]["tests"].values()), {"missing"})

    def test_a_python_test_is_found_by_its_class_in_any_test_file(self):
        # a pilot: CliTest lives in tests/test_cli.py, and every criterion's tests read "missing".
        self.repo.merge({"tests/test_cli.py": "import unittest\n\n\nclass CliTest(unittest.TestCase):\n"
                                              "    def test_counts(self):\n        pass\n",
                         "tests/test_rule.py": "class RuleTest:\n    @pytest.mark.skipif(True, reason='x')\n"
                                               "    def test_word(self):\n        pass\n",
                         "src/helper.py": "class HelperTest:\n    pass\n"})
        names = {"CliTest", "CliTest.test_counts", "CliTest.test_gone", "RuleTest.test_word", "HelperTest"}
        state = self.repo.inside(lambda blobs: sd.test_state(names, self.repo.snaps[-1]["sha"], blobs))
        self.assertEqual(state, {"CliTest": "present", "CliTest.test_counts": "present",
                                 "CliTest.test_gone": "missing", "RuleTest.test_word": "skippable",
                                 "HelperTest": "missing"})  # src/helper.py is not a test file

    def test_a_python_test_in_a_root_tests_py_is_found(self):
        # python-json-pointer keeps its tests in one tests.py at the root; contests.py is a near miss.
        self.repo.merge({"tests.py": "import unittest\n\n\nclass RootTest(unittest.TestCase):\n"
                                     "    def test_b(self):\n        pass\n",
                         "contests.py": "class ContestTest:\n    def test_c(self):\n        pass\n"})
        names = {"RootTest.test_b", "ContestTest.test_c"}
        state = self.repo.inside(lambda blobs: sd.test_state(names, self.repo.snaps[-1]["sha"], blobs))
        self.assertEqual(state, {"RootTest.test_b": "present", "ContestTest.test_c": "missing"})
        self.assertEqual([sd.work_kind(p) for p in ("tests.py", "test.py", "contests.py")], ["test", "test", "prod"])

    def test_javascript_skip_markers_and_near_misses(self):
        for marker in ("it.skip(", "test.skip(", "describe.skip(", "xit(", "xdescribe(", "it.todo(", "test.todo("):
            self.assertIsNotNone(sd.SKIPPABLE.search(marker), marker)
        for marker in ("omit.skip(", "mytest.skip(", "exit(", "prefixdescribe.skip("):
            self.assertIsNone(sd.SKIPPABLE.search(marker), marker)

    def test_a_python_test_that_calls_skip_test_is_skippable(self):
        # a pilot: a test can skip itself from its body, as CI on a missing tool does.
        self.repo.merge({"tests/test_cli.py": "import unittest\n\n\nclass CliTest(unittest.TestCase):\n"
                                              "    def test_bash(self):\n        self.skipTest('no bash')\n"})
        state = self.repo.inside(lambda blobs: sd.test_state({"CliTest.test_bash"}, self.repo.snaps[-1]["sha"], blobs))
        self.assertEqual(state, {"CliTest.test_bash": "skippable"})

    def test_a_test_moved_under_a_new_name_is_followed_from_the_merge_it_arrives(self):
        # Day 17: SavedJobCountsUnavailableIT left in #174, and its Test arrived in #180. A helper
        # leaving as a test of its name arrives is not a move: only tests are followed.
        self.repo.merge({"src/Stub.java": "class Stub {}\n"})
        self.repo.git("rm", "-q", "src/FooIT.java", "src/Stub.java")
        self.repo.merge({"src/Other.java": "class Other {}\n"})
        self.repo.merge({"svc/FooTest.java": "class FooTest { void refuses() {} void saves() {} }\n",
                         "svc/StubTest.java": "class StubTest {}\n"})
        self.assertEqual(self.repo.inside(lambda blobs: sd.moves(self.repo.snaps)), [(4, "FooIT", "FooTest")])
        self.assertEqual(self.state()[1]["tests"], {"FooIT": "present", "FooIT.saves": "present"})

    def test_a_class_of_the_same_stem_there_before_the_test_left_is_not_where_it_went(self):
        self.repo.merge({"svc/FooTest.java": "class FooTest { void refuses() {} void saves() {} }\n"})
        self.repo.git("rm", "-q", "src/FooIT.java")
        self.repo.merge({"src/Other.java": "class Other {}\n"})
        self.assertEqual(self.repo.inside(lambda blobs: sd.moves(self.repo.snaps)), [])
        self.assertEqual(set(self.state()[1]["tests"].values()), {"missing"})

    def test_a_name_there_before_the_test_left_and_arriving_again_after_is_followed_to_the_later(self):
        # InternalCallsObservedTest: in matching-service from Day 21, then in application-service
        # in #305, after InternalCallsObservedIT left in #296.
        self.repo.merge({"svc/FooTest.java": "class FooTest { void other() {} }\n"})
        self.repo.git("rm", "-q", "src/FooIT.java")
        self.repo.merge({"src/Other.java": "class Other {}\n"})
        self.repo.merge({"app/FooTest.java": "class FooTest { void refuses() {} void saves() {} }\n"})
        self.assertEqual(self.repo.inside(lambda blobs: sd.moves(self.repo.snaps)), [(4, "FooIT", "FooTest")])
        self.assertEqual(self.state()[1]["tests"], {"FooIT": "present", "FooIT.saves": "present"})

    def test_a_move_to_another_stem_is_followed_only_by_the_rename_table(self):
        self.repo.git("rm", "-q", "src/FooIT.java")
        self.repo.merge({"svc/BarTest.java": "class BarTest { void refuses() {} void saves() {} }\n"})
        self.assertEqual(set(self.state()[1]["tests"].values()), {"missing"})
        use_project(self, dict(renamed=[[2, "FooIT", "BarTest"]]))
        self.assertEqual(self.repo.inside(lambda blobs: sd.moves(self.repo.snaps)), [(2, "FooIT", "BarTest")])
        self.assertEqual(self.state()[1]["tests"], {"FooIT": "present", "FooIT.saves": "present"})

    def test_a_test_run_on_a_system_property_is_run_when_ci_passes_it_and_disabled_is_not(self):
        on = '@EnabledIfSystemProperty(named = "harness.gateway", matches = "true")\n'
        self.repo.merge({"src/FooIT.java": on + "class FooIT { void refuses() {} void saves() {} }\n"})
        self.assertEqual(set(self.state()[1]["tests"].values()), {"skippable"})
        self.repo.merge({".github/workflows/ci.yml": "run: ./build verify -Dharness.gateway=false\n"})
        self.assertEqual(set(self.state()[1]["tests"].values()), {"skippable"})
        self.repo.merge({".github/workflows/ci.yml": "run: ./build verify -pl app -am -Dharness.gateway=true\n"})
        self.assertEqual(set(self.state()[1]["tests"].values()), {"present"})
        self.repo.merge({"src/FooIT.java": on + "@Disabled class FooIT { void refuses() {} void saves() {} }\n"})
        self.assertEqual(set(self.state()[1]["tests"].values()), {"skippable"})

    def test_the_history_counts_a_moved_test_missing_until_it_arrives(self):
        days = [dict(day=1, status="done", prs=[dict(number=1)], evidence=sd.criteria(CRITERIA))]
        self.repo.git("rm", "-q", "src/FooIT.java")
        self.repo.merge({"src/Other.java": "class Other {}\n"})
        self.repo.merge({"svc/FooTest.java": "class FooTest { void refuses() {} void saves() {} }\n"})
        rows = [{} for _ in self.repo.snaps]
        self.repo.inside(lambda blobs: sd.evidence_history(rows, sd.evidence(days, self.repo.snaps, blobs),
                                                           self.repo.snaps, blobs))
        self.assertEqual([r["evidence"] for r in rows][1:], [
            dict(present=3, skippable=0, missing=0, retired=0),
            dict(present=0, skippable=0, missing=3, retired=0),
            dict(present=3, skippable=0, missing=0, retired=0)])


    def test_the_history_starts_when_the_day_ends_and_shows_the_merge_a_test_left(self):
        self.repo.merge({"src/FooIT.java": "class FooIT { void refuses() {} }\n"})
        days = [dict(day=1, status="done", prs=[dict(number=1)], evidence=sd.criteria(CRITERIA))]
        rows = [{} for _ in self.repo.snaps]

        def history(blobs):
            sd.evidence_history(rows, sd.evidence(days, self.repo.snaps, blobs), self.repo.snaps, blobs)
        self.repo.inside(history)
        self.assertEqual([r["evidence"] for r in rows], [
            None,
            dict(present=3, skippable=0, missing=0, retired=0),
            dict(present=2, skippable=0, missing=1, retired=0)])

    def history_after_removal(self, spec):
        """Day 1's tests, then a day 2 merge that removes FooIT and writes day 2's spec, as `spec`."""
        days = [dict(day=1, status="done", prs=[dict(number=1)], evidence=sd.criteria(CRITERIA)),
                dict(day=2, file="specs/day-02-y.md", status="done", prs=[dict(number=2)], evidence=[])]
        self.repo.merge({"src/FooIT.java": None, "specs/day-02-y.md": spec})
        self.repo.snaps[-1]["branch"] = "day-02/track-a-x"
        rows = [{} for _ in self.repo.snaps]
        self.repo.inside(lambda blobs: sd.evidence_history(rows, sd.evidence(days, self.repo.snaps, blobs),
                                                           self.repo.snaps, blobs))
        return rows, days

    def test_a_test_a_later_days_spec_names_as_removed_is_retired_not_missing(self):
        rows, days = self.history_after_removal("# Day 02\n\nIt removes `FooIT`.\n")
        self.assertEqual(rows[-1]["evidence"], dict(present=0, skippable=0, missing=0, retired=3))
        self.assertEqual({v for c in days[0]["evidence"] for v in c["tests"].values()}, {"retired"})

    def test_a_test_gone_that_no_later_spec_names_stays_missing(self):
        rows, days = self.history_after_removal("# Day 02\n\nIt removes the rest.\n")
        self.assertEqual(rows[-1]["evidence"], dict(present=0, skippable=0, missing=3, retired=0))
        self.assertEqual({v for c in days[0]["evidence"] for v in c["tests"].values()}, {"missing"})


REMOVALS = """## Acceptance criteria
- [x] **new** — `grep -rn "OldThing\\|old_table" --include=*.java .`
      returns nothing. Red today: two.

## Verify
```bash
cd core
grep -rn "TODO day-01" */src/ || echo "clean"
grep -rn "kept" app/ | wc -l
```

## Notes
- `grep -rn "NotACheck"` returns nothing, but a note is not a check.
"""


class RemovalTest(unittest.TestCase):
    """A day's greps that must print nothing, run at every merge from the day's end."""

    def setUp(self):
        use_project(self, PROJECT)

    def test_the_checks_are_the_criteria_and_verify_greps_that_expect_nothing(self):
        self.assertEqual(sd.removal_checks(REMOVALS), ['grep -rn "OldThing\\|old_table" --include=*.java .',
                                                       'grep -rn "TODO day-01" */src/'])

    def test_a_basic_regex_alternation_is_an_alternation_and_a_bare_bar_is_literal(self):
        rx, paths, include = sd.grep_rule('grep -rn "OldThing\\|old_table" --include=*.java .')
        self.assertEqual((bool(rx.search("old_table")), paths, include), (True, ["."], "*.java"))
        self.assertFalse(sd.grep_rule('grep -rn "a|b" x/')[0].search("a"))
        self.assertTrue(sd.grep_rule('grep -rnE "a|b" x/')[0].search("a"))
        self.assertIsNone(sd.grep_rule('grep -rn "x" a/ | grep -v b'))

    def test_a_check_counts_lines_in_its_scope_from_the_day_it_ended(self):
        repo = Repo().merge({"core/app/A.java": "OldThing a;\nold_table b;\n", "core/app/B.txt": "OldThing\n",
                             "other/C.java": "OldThing c;\n", "core/app/src/D.java": "",
                             "core/pom.txt": "TODO day-01\n"})
        repo.merge({"core/app/A.java": "class A {}\n"})
        repo.merge({"core/app/A.java": "class A { OldThing back; }\n", "core/app/src/D.java": "// TODO day-01\n"})
        def run(ended_at):
            days = [dict(day=1, ended_at=ended_at, removal_checks=sd.removal_checks(REMOVALS))]
            return [(c["base"], c["hits"]) for c in repo.inside(lambda blobs: sd.removal_history(days, repo.snaps, blobs))]
        try:
            # B.txt is not *.java, other/ is not under core/, and pom.txt is not under */src/.
            self.assertEqual(run(0), [("core", [2, 0, 1]), ("core", [0, 0, 1])])
            self.assertEqual(run(1), [("core", [0, 1]), ("core", [0, 1])])
        finally:
            repo.close()

    def test_a_path_follows_a_move_and_a_parent_of_it_also_reads_where_it_went(self):
        moves = [("backend/jobs", "services/orders-service"), ("backend", "services/account-service")]
        self.assertEqual(sd.follow("backend/jobs/src", moves), ["services/orders-service/src"])
        self.assertEqual(sd.follow("backend/docs", moves), ["services/account-service/docs"])
        self.assertEqual(sd.follow("backend/*/src/main", moves),
                         ["services/orders-service/src/main", "services/account-service/*/src/main"])
        self.assertEqual(sd.follow("backend", moves[:1]), ["services/orders-service", "backend"])
        self.assertEqual(sd.follow("docker-compose.yml", moves), ["docker-compose.yml"])

    def test_the_project_files_moves_follow_moved_docs_on_to_docs_system(self):
        moves = [(old, new) for _, old, new in sd.MOVED]
        self.assertEqual(sd.follow("core/docs", moves), ["docs/system"])
        self.assertEqual(sd.follow("core/docs/api.md", moves), ["docs/system/api.md"])

    def test_the_project_files_moves_follow_a_lifted_app_to_the_service_root(self):
        moves = [(old, new) for _, old, new in sd.MOVED]
        self.assertEqual(sd.follow("core/app/src/main/java", moves), ["services/account-service/src/main/java"])
        self.assertEqual(sd.follow("services/account-service/app/src", moves), ["services/account-service/src"])

    def test_a_check_reads_moved_code_counts_its_files_and_lists_its_lines_on_the_last_merge(self):
        repo = Repo().merge({"core/stock/src/A.java": "class A {}\n", "core/app/src/B.java": "class B {}\n"})
        repo.merge({"core/stock/src/A.java": None, "services/stock-service/src/A.java": "// TODO day-01 here\n"})
        repo.merge({"core/app/src/B.java": None, "services/stock-service/src/A.java": "class A {}\n"})
        def run(moved):
            days = [dict(day=1, ended_at=0, removal_checks=sd.removal_checks(REMOVALS))]
            return repo.inside(lambda blobs: sd.removal_history(days, repo.snaps, blobs, moved))[1]
        try:
            # Merge 2's tree has no core/ left: unfollowed, the check reads nothing and passes.
            still = run([])
            self.assertEqual((still["files"], still["hits"]), ([2, 1, 0], [0, 0, 0]))
            followed = run([(1, "core/stock", "services/stock-service")])
            self.assertEqual((followed["files"], followed["hits"], followed["found"]), ([2, 2, 1], [0, 1, 0], []))
            repo.merge({"services/stock-service/src/A.java": "x\n// TODO day-01 again\n"})
            self.assertEqual(run([(1, "core/stock", "services/stock-service")])["found"],
                             [dict(path="services/stock-service/src/A.java", line=2, text="// TODO day-01 again")])
        finally:
            repo.close()


def a_report(close, rev, checks, state="clean", **more):
    """An evidence.py --json report of Day 01, checked at close on its spec and breaks file at rev."""
    day = dict(spec=dict(path="specs/day-01-x.md", sha256="0" * 64, state=state, revision=rev), day="01",
               close_sha=close, verify_base_sha=None, checks=checks,
               breaks=dict(path="specs/breaks/day-01.json", sha256=None, state="missing", revision=None))
    return dict(dict(schema=1, runner=dict(revision="r" * 40, dirty=False), generated="2026-10-29T10:00:00+00:00",
                     ref="main", ref_sha=close, days=[day]), **more)


def a_check(kind, status, label="C1.1", diagnostic=None):
    return dict(id=f"day-01-x.md/{label}", kind=kind, criterion="C1.1", sha=None, status=status, label=label,
                diagnostic=diagnostic)


class CriterionIndexTest(unittest.TestCase):
    def test_representative_evidence_and_attention(self):
        repo = Repo()
        self.addCleanup(repo.close)
        files = {"plan.md": PLAN, "tests/test_example.py": "class ExampleTest:\n    def test_ok(self): pass\n"}
        for day in range(1, 4):
            blocks = []
            for number in range(1, 5):
                cid = f"C{day}.{number}"
                test = "MissingTest.test_lost" if cid == "C2.2" else "ExampleTest.test_ok"
                red = "" if cid == "C2.1" else "      broken: guard removed → FAILED (#1)\n"
                evidence = "" if cid == "C1.4" else f"      Evidence: `{test}` (#1).\n"
                replaces = ("      Replaces: C1.1 — was: the old claim\n" if cid == "C2.4" else
                            "      Replaces: C2.4 — was: the old claim\n" if cid == "C3.4" else "")
                blocks.append(f"- [x] {cid} **hold** — Claim {cid}.\n{evidence}{red}{replaces}")
            files[f"specs/day-{day:02d}-x.md"] = (f"# Day {day:02d} — Example\n\n**Phase:** {1 if day < 3 else 2}\n\n"
                "## Tracks\n\n| A | work | C1.1 |\n\n## Acceptance criteria\n\n" + "\n".join(blocks) + "\n## Notes\n")
        repo.merge(files)
        days = []
        for day in range(1, 4):
            path = f"specs/day-{day:02d}-x.md"
            days.append(dict(day=day, phase=1 if day < 3 else 2, file=path, status="done",
                             track_work={"A": "C1.1–C1.3", "B": "C1.4"},
                             evidence=sd.criteria(sd.section(files[path], "Acceptance criteria"))))
        reports = dict(state="loaded", days=[
            dict(day=1, state="current", why=[], checks=[
                dict(criterion="C1.1", status="failed", diagnostic="wrong result"),
                dict(criterion="C1.2", status="error", diagnostic="runner failed"),
                dict(criterion="C1.3", status="passed", diagnostic=None),
                dict(criterion="C1.3", status="not_applicable", diagnostic="checked by command"),
                dict(criterion=None, status="error", diagnostic="runner crashed")]),
            dict(day=2, state="stale", why=["spec changed"], checks=[]),
            dict(day=3, state="not checked")])
        handoffs = [dict(to=None, picked=False, text="C3.1 needs follow-up", source="Day 03 Notes"),
                    dict(to=4, picked=False, text="C3.2 for Day 04, which takes it", source="Day 03 Notes")]
        rows, attention = repo.inside(lambda blobs: sd.criterion_index(days, reports, handoffs, repo.snaps, blobs))
        self.assertEqual(len(rows), 12)
        by_id = {row["id"]: row for row in rows}
        self.assertEqual((by_id["C1.1"]["phase"], by_id["C1.1"]["track"]), (1, "A"))
        self.assertEqual((by_id["C1.2"]["track"], by_id["C1.4"]["track"]), ("A", "B"))
        self.assertEqual((by_id["C1.1"]["day"], by_id["C1.1"]["tag"], by_id["C1.1"]["claim"]),
                         (1, "hold", "Claim C1.1."))
        self.assertEqual(by_id["C1.1"]["spec"], "specs/day-01-x.md#acceptance-criteria")
        self.assertEqual(by_id["C1.1"]["replaced_by"], ["C2.4"])
        self.assertEqual(by_id["C3.4"]["replaces"], ["C2.4"])
        self.assertIsNone(by_id["C3.1"]["replay"]["status"])
        self.assertTrue(by_id["C1.3"]["cited"])
        self.assertTrue(by_id["C1.3"]["test_found"])
        self.assertEqual(by_id["C1.3"]["replay"]["status"], ["passed", "not_applicable"])
        self.assertEqual(by_id["C1.3"]["replay"]["why"], ["checked by command"])
        self.assertEqual(by_id["C1.3"]["replay"]["checks"], reports["days"][0]["checks"][2:4])
        self.assertEqual(by_id["C1.3"]["prs"], [1])
        self.assertEqual(by_id["C1.3"]["tests"], ["ExampleTest.test_ok"])
        self.assertEqual(by_id["C1.3"]["seen_red"], dict(state=True, lines=["broken: guard removed → FAILED (#1)"], none=[]))
        self.assertIsNone(by_id["C1.4"]["test_found"])
        self.assertFalse(by_id["C2.2"]["test_found"])
        self.assertEqual([(a["id"], a["reason"]) for a in attention], [
            ("C1.1", "replay_failed"), ("C1.2", "replay_error"), ("Day 01", "replay_error"),
            *((f"C2.{n}", "replay_stale") for n in range(1, 5)),
            ("C1.4", "evidence_missing"), *((f"C3.{n}", "evidence_missing") for n in range(1, 5)),
            ("C2.1", "not_seen_red"),
            ("C2.2", "test_not_found"), ("C3.1", "handoff_unclaimed"), ("Day 03 Notes", "handoff_unpicked")])
        self.assertEqual([a["detail"] for a in attention if a["id"] == "Day 01"], ["runner crashed"])
        self.assertEqual([a["id"] for a in attention if a["reason"] == "replay_error"
                          and a["id"].startswith("C1.")], ["C1.2"])
        days[0]["evidence_format"] = False
        unknown, _ = repo.inside(lambda blobs: sd.criterion_index(days, dict(state="absent"), [], repo.snaps, blobs))
        self.assertIsNone(unknown[0]["cited"])
        self.assertIsNone(unknown[0]["seen_red"]["state"])
        self.assertEqual(unknown[0]["replay"], dict(state="absent", status=None, why=[], checks=[]))

    def test_a_command_above_counts_and_a_break_that_cannot_run_is_noted_apart(self):
        repo = Repo()
        self.addCleanup(repo.close)
        blocks = [
            "- [x] C1.1 **hold** — Frozen: `git diff --exit-code abc -- tests/` prints nothing.\n"
            "      Evidence: the command above, exit 0 in #3.\n      broken: a frozen file edited → 1 (#3)\n",
            "- [x] C1.2 **hold** — Both hold: `git diff a -- x` and `git diff b -- y`.\n"
            "      Evidence: both commands above, nothing printed in #3.\n      broken: x edited → 1 (#3)\n",
            "- [x] C1.3 **hold** — Run by hand: `python -m bearing ingest <kit>` prints 91.\n"
            "      Evidence: run by hand at the close, 91 (#3).\n      broken: x → y (#3)\n",
            "- [x] C1.4 **hold** — Outside the repository.\n      Evidence: `ExampleTest.test_ok` (#3).\n"
            "      broken: none → the check needs a clone CI has not\n",
            "- [x] C1.5 **hold** — Set outside: `gh variable list` shows X.\n"
            "      broken: none → the variables live outside the repository\n"
            "      Not proven: a reader read gh variable list (#3): X.\n",
            "- [x] C1.6 **hold** — Set outside: `gh variable list` shows Y.\n"
            "      broken: none → the variables live outside the repository\n"
            "      Not proven: a reader read gh variable list.\n"]
        path = "specs/day-01-x.md"
        files = {"plan.md": PLAN, "tests/test_example.py": "class ExampleTest:\n    def test_ok(self): pass\n",
                 path: "# Day 01 — Example\n\n**Phase:** 1\n\n## Acceptance criteria\n\n" + "\n".join(blocks) + "\n## Notes\n"}
        repo.merge(files)
        days = [dict(day=1, phase=1, file=path, status="active", evidence=sd.criteria(sd.section(files[path], "Acceptance criteria")))]
        rows, attention = repo.inside(lambda blobs: sd.criterion_index(days, dict(state="loaded", days=[]), [], repo.snaps, blobs))
        by_id = {row["id"]: row for row in rows}
        # A reader's Not proven: line is the replay's proof for a ticked box; with its PR it is cited.
        self.assertEqual([by_id[f"C1.{n}"]["cited"] for n in range(1, 7)], [True, True, False, True, True, False])
        self.assertEqual(by_id["C1.4"]["seen_red"], dict(state=False, lines=[], none=["the check needs a clone CI has not"]))
        self.assertEqual(by_id["C1.1"]["seen_red"]["none"], [])
        self.assertEqual([(a["id"], a["reason"], a["detail"]) for a in attention if a["reason"] != "evidence_missing"],
                         [("C1.4", "not_breakable", "the check needs a clone CI has not"),
                          ("C1.5", "not_breakable", "the variables live outside the repository"),
                          ("C1.6", "not_breakable", "the variables live outside the repository")])
        self.assertEqual([a["id"] for a in attention if a["reason"] == "evidence_missing"], ["C1.3", "C1.6"])

    def one_day(self, block, test_file=""):
        repo = Repo()
        self.addCleanup(repo.close)
        path = "specs/day-01-x.md"
        files = {"plan.md": PLAN, path: "# Day 01 — Example\n\n**Phase:** 1\n\n## Acceptance criteria\n\n" + block + "\n## Notes\n"}
        if test_file:
            files["tests/test_live.py"] = test_file
        repo.merge(files)
        return repo, [dict(day=1, phase=1, file=path, status="done", evidence=sd.criteria(sd.section(files[path], "Acceptance criteria")))]

    def test_open_hand_offs_for_the_next_day_and_unpicked_ones_follow_the_criteria(self):
        # handoff_unclaimed needs a hand-off to name a criterion; these name their own ID and a day.
        repo, days = self.one_day("- [x] C1.1 **hold** — Claim.\n      broken: x → y (#1)\n")
        handoffs = [dict(to=2, id="H01.1", picked=False, source="Day 01 Notes", text="- **Hand-off** H01.1 → Day 2: do x."),
                    dict(to=2, id="H01.2", picked=True, source="Day 01 Notes", text="picked"),
                    dict(to=3, picked=False, source="Day 01 Notes", text="for a later day"),
                    dict(to=None, id="H01.3", picked=False, source="Day 01 Notes", text="**Hand-off** H01.3 → the maintainer: y.")]
        _, attention = repo.inside(lambda blobs: sd.criterion_index(
            days, dict(state="loaded", days=[]), handoffs, repo.snaps, blobs, order=[1, 2, 3]))
        self.assertEqual([a["id"] for a in attention[:-2]], ["C1.1"] * (len(attention) - 2))
        self.assertEqual(attention[-2:], [
            dict(id="H01.1", reason="handoff_next", detail="Day 02: **Hand-off** H01.1 → Day 2: do x."),
            dict(id="H01.3", reason="handoff_unpicked", detail="**Hand-off** H01.3 → the maintainer: y.")])

    def test_a_break_fails_on_its_last_re_checked_merge_in_replay_history_unless_replaced(self):
        # The page's own replay of breaks disagreed with recheck.yml's (#211, N4); C08.1 stayed "code broken"
        # though C10.31 replaces it (#213, Unclear).
        repo, days = self.one_day("- [x] C1.1 **hold** — One.\n      broken: x → y (#1)\n"
                                  "- [x] C1.2 **hold** — Two.\n      broken: x → y (#1)\n"
                                  "- [x] C1.3 **hold** — Three.\n      broken: x → y (#1)\n"
                                  "- [x] C1.4 **hold** — Four.\n      broken: x → y (#1)\n"
                                  "      Replaces: C1.2 — was: two\n")
        cell = lambda cid, n, state: dict(criterion=cid, n=n, state=state, checks=[
            dict(check="break x", state=state, detail="report differs" if state != "passed" else None)])
        history = dict(state="loaded", merges=[dict(n=0, pr=5), dict(n=1, pr=7)], cells=[
            cell("C1.1", 0, "passed"), cell("C1.1", 1, "code broken"),
            cell("C1.2", 1, "code broken"), cell("C1.3", 0, "break no longer applies"), cell("C1.3", 1, "passed")])
        _, attention = repo.inside(lambda blobs: sd.criterion_index(
            days, dict(state="loaded", days=[]), [], repo.snaps, blobs, history=history))
        failed = [a for a in attention if a["reason"] == "replay_failed"]
        self.assertEqual([a["id"] for a in failed], ["C1.1"])
        self.assertEqual(failed[0]["detail"], "code broken at #7: break x: report differs")
        _, attention = repo.inside(lambda blobs: sd.criterion_index(
            days, dict(state="loaded", days=[]), [], repo.snaps, blobs, history=dict(state="absent")))
        self.assertEqual([a for a in attention if a["reason"] == "replay_failed"], [])

    def test_a_hand_off_a_day_ahead_takes_is_not_unclaimed(self):
        # H12.4 → Day 13 was listed for Day 13 and flagged unclaimed on C01.3 too (#212, S2).
        repo, days = self.one_day("- [x] C1.1 **hold** — Claim.\n      broken: x → y (#1)\n"
                                  "- [x] C1.2 **hold** — Claim.\n      broken: x → y (#1)\n")
        handoffs = [dict(to=2, id="H01.1", picked=False, source="Day 01 Notes", text="Hand-off H01.1 → Day 2: C1.1's x."),
                    dict(to=None, id="H01.2", picked=False, source="Day 01 Notes", text="Hand-off H01.2 → the maintainer: C1.2.")]
        _, attention = repo.inside(lambda blobs: sd.criterion_index(
            days, dict(state="loaded", days=[]), handoffs, repo.snaps, blobs, order=[1, 2]))
        self.assertEqual([a["id"] for a in attention if a["reason"] == "handoff_unclaimed"], ["C1.2"])
        self.assertEqual([a["id"] for a in attention if a["reason"] in ("handoff_next", "handoff_unpicked")],
                         ["H01.1", "H01.2"])

    def test_what_is_expected_is_marked_so_the_page_leaves_it_out_of_the_count(self):
        # Of 28 "Needs attention" after Day 12's close, 7 were "Can be skipped in CI (expected)" (#213, B20).
        repo, days = self.one_day("- [x] C1.1 **hold** — Claim.\n      broken: none → outside the repository\n")
        _, attention = repo.inside(lambda blobs: sd.criterion_index(days, dict(state="loaded", days=[]), [], repo.snaps, blobs))
        self.assertEqual([(a["reason"], a.get("expected")) for a in attention if a["reason"] != "evidence_missing"],
                         [("not_breakable", True)])

    def test_a_named_test_ci_can_skip_is_noted_last(self):
        live = ("import os, unittest\n\n\n@unittest.skipUnless(os.environ.get('DRIVER_LIVE_CLI'), 'live')\n"
                "class LiveTest(unittest.TestCase):\n    def test_live(self): pass\n")
        repo, days = self.one_day("- [x] C1.1 **hold** — Claim.\n      Evidence: `LiveTest.test_live` (#1).\n"
                                  "      broken: x → y (#1)\n", live)
        rows, attention = repo.inside(lambda blobs: sd.criterion_index(days, dict(state="loaded", days=[]), [], repo.snaps, blobs))
        self.assertTrue(rows[0]["test_found"])
        self.assertEqual(attention[-1], dict(id="C1.1", reason="test_skippable", detail="LiveTest.test_live", expected=True))
        # "Tests on main" counts the names the whole block gives (C04.14 names LiveOnceTest in its claim).
        days[0]["evidence"][0]["tests"] = {"LiveTest.test_live": "skippable", "LiveOnceTest": "skippable"}
        _, attention = repo.inside(lambda blobs: sd.criterion_index(days, dict(state="loaded", days=[]), [], repo.snaps, blobs))
        self.assertEqual(attention[-1]["detail"], "LiveTest.test_live, LiveOnceTest")


class EvidenceReportTest(unittest.TestCase):
    """The committed evidence report: read, never replayed, and current only on main's inputs."""

    def setUp(self):
        self.repo = Repo().merge({"specs/day-01-x.md": "# Day 01\n"}).merge({"app/a.py": "x = 1\n"})
        self.addCleanup(self.repo.close)
        self.close = self.repo.git("rev-parse", "HEAD").strip()
        self.days = [dict(day=1, status="done", file="specs/day-01-x.md", prs=[dict(number=1, kind="close")]),
                     dict(day=2, status="done", file="specs/day-02-y.md", prs=[]),
                     dict(day=3, status="active", file="specs/day-03-z.md", prs=[])]
        page = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, page, True)
        self.addCleanup(setall, "PAGE", sd.PAGE)
        setall("PAGE", page)

    def read(self, report):
        if report is not None:
            with open(os.path.join(sd.PAGE, "evidence-checks.json"), "w", encoding="utf-8") as f:
                f.write(report if isinstance(report, str) else json.dumps(report))
        return self.repo.inside(lambda _: sd.evidence_checks(self.days, self.repo.snaps))

    def test_no_report_is_absent_not_a_pass(self):
        self.assertEqual(self.read(None), dict(state="absent"))

    def test_a_report_on_mains_inputs_is_current_and_counted_by_kind_and_status(self):
        checks = [a_check("named_test", "passed"), a_check("named_test", "not_applicable"),
                  a_check("break", "failed", "C1.2 broken: x", "reported 'y'"), a_check("runner", "error", "w", "no worktree")]
        got = self.read(a_report(self.close, self.close, checks))
        self.assertEqual(got["state"], "loaded")
        one, two = got["days"]
        self.assertEqual((one["state"], one["why"]), ("current", []))
        self.assertEqual(one["counts"]["named_test"], dict(passed=1, failed=0, error=0, not_applicable=1))
        self.assertEqual(one["counts"]["break"]["failed"], 1)
        self.assertEqual([c["status"] for c in one["checks"]], ["passed", "not_applicable", "failed", "error"])
        self.assertEqual(one["checks"][1]["criterion"], "C1.1")
        self.assertEqual([p["label"] for p in one["problems"]], ["C1.2 broken: x", "w"])
        self.assertEqual(two, dict(day=2, state="not checked"))  # finished, left out; Day 3 is not finished

    def test_a_report_checked_elsewhere_is_stale(self):
        first = self.repo.snaps[0]["sha"]
        why = self.read(a_report(first, self.close, []))["days"][0]["why"][0]
        for sha, word in ((self.close, "<all 40>"), (self.close[:7], "<close>"), (first[:7], "<first>")):
            why = why.replace(sha, word)
        self.assertEqual(why, "checked at close <first>, main's is <close>")
        self.assertIn("was edited when checked", self.read(a_report(self.close, self.close, [], state="edited"))["days"][0]["why"][0])
        self.repo.merge({"specs/day-01-x.md": "# Day 01, edited\n"})
        got = self.read(a_report(self.close, self.close, []))["days"][0]
        self.assertEqual(got["state"], "stale")
        self.assertEqual(got["why"], [f"specs/day-01-x.md changed since {self.close[:7]}"])

    def test_a_report_this_cannot_read_is_invalid_with_its_reason(self):
        for report, why in (("{not json", "JSONDecodeError"), (dict(a_report(self.close, self.close, []), schema=2), "schema 2"),
                            (a_report(self.close, self.close, [a_check("verify", "skipped")]), "status 'skipped'"),
                            (dict(schema=1), "KeyError")):
            got = self.read(report)
            self.assertEqual(got["state"], "invalid", why)
            self.assertIn(why, got["diagnostic"])


if __name__ == "__main__":
    unittest.main()
