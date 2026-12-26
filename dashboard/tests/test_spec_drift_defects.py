"""The Defect lines: read from the Notes, counted by stage and gate, and linked to the repository.

    python dashboard/tests/test_spec_drift_defects.py
"""
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

from test_spec_drift import HERE, sd


DEFECT_NOTES = {
    21: """## Notes
- **Defect** D21.1 — found: auditor · cause: spec · made: Day 21 · C21.3 counted the wrong files.
- **Defect** D21.2 — found: review · cause: implementation · made: Day 21 · the grep
  matched comments.
- **Defect** — found: close · cause: process · made: Day 21 · an older line, with no ID.
""",
    28: """## Notes
- **Defect** D28.1 — found: close · cause: spec · made: Day 28 · same-as: D21.2 · the grep
  matched comments again.
- **Defect** D28.2 — found: review · cause: spec · made: Day 28 ·
  same-as: D21.1 · counted the wrong files again.
- **Defect** D28.3 — found: self · cause: spec · made: Day 28 · same-as: D21.9 · no such defect.
- **Defect** D27.4 — found: self · cause: spec · made: Day 28 · an ID of another day.
- **Defect** D28.5 — found: self · cause: spec · made: Day 28 · same-as: D30.1 · a later one.
- **Defect** D28.6 — found: self · cause: spec · made: Day 28 · same-as: 21.2 · no D.
- **Defect** D28 — found: self · cause: spec · made: Day 28 · no number.
- **Defect** D28.8 — found: self · cause: spec · made: Day 28 · the text · same-as: D21.1 · is text.
- A line citing D21.2 · same-as: D21.1 is not a Defect line.
""",
    30: "## Notes\n- **Defect** D30.1 — found: self · cause: spec · made: Day 30 · later.\n",
}


class GateReportTest(unittest.TestCase):
    """Each gate's Defect lines by cause, or the hooks' refusals, beside what gates.json says it cost."""

    def test_each_gate_joins_its_found_lines_by_cause_with_its_runs_and_cost(self):
        days = [dict(day=1, defects=sd.defect_lines(
            "- **Defect** D1.1 — found: auditor (spec-auditor) · cause: spec · made: Day 1 · a.\n"
            "- **Defect** D1.2 — found: seen red · cause: implementation · made: Day 1 · b.\n"
            "- **Defect** D1.3 — found: break on purpose · cause: Process · made: Day 1 · c.\n"
            "- **Defect** D1.4 — found: evidence replay · cause: environment · made: Day 1 · d.\n"
            "- **Defect** D1.5 — found: review · cause: spec · made: Day 1 · e.\n"
            "- **Defect** D1.6 — found: auditor · cause: tooling · made: Day 1 · f.\n", 1))]
        spent = [dict(date="2026-11-05", day=1, gate="break on purpose", runs=2, replies=3, context=100, output=10, cost=0.5),
                 dict(date="2026-11-06", day=None, gate="break on purpose", runs=1, replies=2, context=50, output=5, cost=0.254),
                 dict(date="2026-11-06", day=None, gate="hooks", runs=1, replies=2, context=7, output=1, cost=0.01)]
        refused = [dict(date="2026-11-05", guard="read-guard", refused=2), dict(date="2026-11-06", guard="step-guard", refused=1)]
        r = sd.gate_report(days, spent, refused)
        self.assertEqual((r["defects"], r["elsewhere"]), (6, 1))
        self.assertEqual([(g["gate"], g["defects"], g["refused"], [n for n in g["causes"].values()], g["runs"], g["replies"], g["cost"])
                          for g in r["gates"]], [
            ("auditors", 2, None, [1, 0, 0, 0, 1], 0, 0, 0),
            ("track-reviewer", 0, None, [0, 0, 0, 0, 0], 0, 0, 0),
            ("seen red", 1, None, [0, 1, 0, 0, 0], 0, 0, 0),
            ("break on purpose", 1, None, [0, 0, 1, 0, 0], 3, 5, 0.75),
            ("evidence replay", 1, None, [0, 0, 0, 1, 0], 0, 0, 0),
            ("hooks", 0, 3, [0, 0, 0, 0, 0], 1, 2, 0.01)])
        # Before refusals.json exists, the hooks' count is not known, not zero.
        self.assertIsNone(sd.gate_report(days, spent, [])["gates"][-1]["refused"])
        # The console line says so, and reports no refusal it did not count.
        self.assertEqual(sd.gate_line(sd.gate_report(days, spent, [])["gates"][-1]),
                         "gate hooks: no refusal log yet, 1 runs, $0.01")
        self.assertEqual(sd.gate_line(r["gates"][-1]), "gate hooks: 3 refused, 1 runs, $0.01")
        self.assertEqual(sd.gate_line(r["gates"][0]), "gate auditors: 2 defects, 0 runs, $0.00")


class DefectCountTest(unittest.TestCase):
    """The closed found: list read into stages, and the counts per Day (specs/README.md)."""

    def test_stages_per_criterion_late_escapes_rater_and_values_off_the_list(self):
        line = lambda i, found, made: f"- **Defect** {i} — found: {found} · cause: spec · made: {made} · x.\n"
        day11 = "".join(line(f"D11.{n}", f, m) for n, (f, m) in enumerate([
            ("auditor (spec-auditor)", "Day 11"), ("self", "Day 11"), ("Track C1", "Day 11"), ("review", "Day 11"),
            ("evidence replay", "Day 10"), ("Day 12 review", "none")], 1))
        day12 = "".join(line(f"D12.{n}", f, m) for n, (f, m) in enumerate([
            ("evidence replay", "Day 12"), ("rehearsal", "Day 12"), ("spec-change PR", "Day 12"), ("work", "Day 12")], 1))
        days = [dict(day=10, criteria=dict(total=3), defects=[]),
                dict(day=11, criteria=dict(total=4), defects=sd.defect_lines(day11, 11),
                     relabel=dict(stage=[5, 6], cause=[4, 6], made=[6, 6])),
                dict(day=12, criteria=dict(total=0), defects=sd.defect_lines(day12, 12), relabel=dict(cause=[3, 4]))]
        c = sd.defect_counts(days)
        self.assertEqual([(r["day"], r["defects"], r["per_criterion"], r["late"], r["escapes"], r["stages"]) for r in c["days"]], [
            (11, 6, 1.5, 5, 1, {"auditor": 1, "review": 1, "work": 2, "unsplit": 1, "Day review": 1}),
            (12, 4, None, 2, 0, {"spec-change PR": 1, "rehearsal": 1, "evidence replay": 1})])
        self.assertEqual((c["defects"], c["criteria"], c["per_criterion"], c["late"], c["escapes"]), (10, 4, 2.5, 7, 1))
        self.assertEqual(c["rater"], dict(stage=[5, 6], cause=[7, 10], made=[6, 6]))
        self.assertEqual(c["off_list"], ["D12.4"])
        self.assertEqual(sd.defect_count_line(c), "defect counts: 10 over 4 criteria (2.5 each), 7 caught late, "
                                                  "1 escaped, rater agreed on cause 7 of 10")

    def test_catchable_counts_the_defects_an_earlier_layer_could_have_caught(self):
        line = lambda n, rest: f"- **Defect** D16.{n} — found: {rest} · x.\n"
        text = "".join(line(n, r) for n, r in enumerate([
            "close · cause: spec · made: Day 16 · catchable: auditor",
            "auditor · cause: spec · made: Day 16 · catchable: auditor",
            "review · cause: spec · made: Day 16",
            "seen red · cause: spec · made: Day 16 · catchable: lunch",
            "Track A · cause: spec · made: Day 16 · catchable: review"], 1))
        lines = sd.defect_lines(text, 16)
        self.assertEqual([x["catchable"] for x in lines], ["auditor", "auditor", None, "lunch", "review"])
        c = sd.defect_counts([dict(day=16, criteria=dict(total=5), defects=lines)])
        self.assertEqual(c["days"][0]["catchable"], dict(earlier=1, not_earlier=2, not_given=1, off_list=1))
        self.assertEqual((c["catchable_earlier"], c["off_list"]), (1, ["D16.4 catchable"]))

    def test_at_is_a_field_and_the_text_is_what_follows_the_fields(self):
        text = ("- **Defect** D16.1 — found: track-reviewer · at: Track A brief · cause: process · made: Day 16 · "
                "catchable: auditor · the brief named the wrong file (#1).\n"
                "- **Defect** D16.2 — found: auditor · cause: spec · made: Day 16 · a count was off · by one.\n")
        lines = sd.defect_lines(text, 16)
        self.assertEqual([("at" in x, "text" in x) for x in lines], [(True, True)] * 2)
        self.assertEqual([(x["at"], x["cause"], x["catchable"], x["text"]) for x in lines], [
            ("Track A brief", "process", "auditor", "the brief named the wrong file (#1)."),
            (None, "spec", None, "a count was off · by one.")])

    def test_the_main_sessions_diff_review_is_a_stage_of_its_own_and_a_late_one(self):
        self.assertEqual([sd.found_stage(f, 11) for f in ("review", "Review", "self", "Track C1", "Day 12 review")],
                         ["review", "review", "work", "work", "Day review"])
        self.assertIn("review", sd.STAGES)
        self.assertNotIn("review", sd.EARLY)

    def test_the_track_reviewers_catches_are_a_stage_apart_from_the_work_and_the_diff_review(self):
        self.assertEqual([sd.found_stage(f, 13) for f in ("track-reviewer", "Track-reviewer", "Track R", "review")],
                         ["track-reviewer", "track-reviewer", "work", "review"])
        self.assertNotIn("track-reviewer", sd.EARLY)

    def test_ci_and_the_drivers_reviewer_are_stages_from_day_16_and_off_the_list_before(self):
        self.assertEqual([sd.found_stage(f, 16) for f in ("CI", "ci", "driver reviewer", "Driver reviewer")],
                         ["CI", "CI", "driver reviewer", "driver reviewer"])
        self.assertEqual([sd.found_stage(f, 15) for f in ("CI", "driver reviewer")], [None, None])
        self.assertIsNone(sd.found_stage("reviewer", 16))
        self.assertEqual([s in sd.STAGES and s not in sd.EARLY for s in ("CI", "driver reviewer")], [True, True])

    def test_a_day_16_line_found_by_ci_is_counted_late_and_a_day_15_one_is_off_the_list(self):
        line = lambda i, rest: f"- **Defect** D{i} — found: {rest} · x.\n"
        day15 = line("15.1", "CI · cause: process · made: Day 15")
        day16 = "".join(line(f"16.{n}", r) for n, r in enumerate([
            "CI · cause: process · made: Day 16",
            "driver reviewer · cause: process · made: Day 16",
            "close · cause: process · made: Day 16 · catchable: CI",
            "review · cause: process · made: Day 16 · catchable: CI",
            "CI · cause: process · made: Day 16 · catchable: track-reviewer",
            "driver reviewer · cause: process · made: Day 16 · catchable: review",  # both rank after the track's layers
            "CI · cause: process · made: Day 16 · catchable: break on purpose"], 1))
        c = sd.defect_counts([dict(day=15, criteria=dict(total=1), defects=sd.defect_lines(day15, 15)),
                              dict(day=16, criteria=dict(total=5), defects=sd.defect_lines(day16, 16))])
        self.assertEqual(c["off_list"], ["D15.1"])
        self.assertEqual([r["day"] for r in c["days"]], [15, 16])
        row = c["days"][1]
        self.assertEqual(row["stages"], {"review": 1, "CI": 3, "driver reviewer": 2, "close": 1})
        self.assertEqual(row["late"], 7)
        self.assertEqual(row["catchable"], dict(earlier=4, not_earlier=1, not_given=2, off_list=0))

    def never_found_days(self):
        """Day 12's and 13's lines, whose miss is read from their cause and stage, and Day 16's, from catchable:."""
        def day(n, rows):
            text = "".join(f"- **Defect** D{n}.{i} — found: {r} · made: Day {n} · x.\n"
                           for i, r in enumerate((r for k, r in rows for _ in range(k)), 1))
            return dict(day=n, criteria=dict(total=1), defects=sd.defect_lines(text, n))
        return [day(12, [(30, "auditor · cause: spec"), (2, "close · cause: spec"), (1, "review · cause: implementation")]),
                day(13, [(3, "track-reviewer · cause: process"), (1, "review · cause: implementation"),
                         (1, "close · cause: spec"), (1, "seen red · cause: process")]),
                day(16, [(1, "auditor · cause: spec · catchable: auditor"),
                         (1, "close · cause: spec · catchable: track-reviewer"),
                         (1, "CI · cause: spec · catchable: CI"),
                         (1, "track-reviewer · cause: process · catchable: auditor"),
                         (1, "close · cause: process · catchable: lunch")])]

    CASES = {"spec-auditor": [dict(named=30, of=44, clean=0, clean_of=0, runs=3, brief="19c1a5e", since="2026-11-24T20:06:20+01:00")],
             "track-reviewer": [dict(named=9, of=21, clean=1, clean_of=1, runs=3, brief="a004055", since="2026-11-24T18:51:34+01:00")]}

    def recounted(self, **over):
        """CASES with one field of the track-reviewer's only count changed."""
        return dict(self.CASES, **{"track-reviewer": [dict(self.CASES["track-reviewer"][0], **over)]})

    def test_never_found_scales_each_agents_catches_by_its_misses_less_what_later_checks_found(self):
        n = sd.never_found(self.never_found_days(), self.CASES, {})
        self.assertEqual((n["found"], n["exact"], n["estimated"]), (44, 2, 2))
        self.assertEqual([a["agent"] for a in n["agents"]], ["spec-auditor", "track-reviewer"])
        keys = ("caught", "later", "missed", "left", "low", "high")
        self.assertEqual([[a[k] for k in keys] for a in n["agents"]], [[31, 4, 14, 10, 4, 23], [4, 3, 5, 2, 0, 9]])
        self.assertEqual([[c["hit_pct"] for c in a["counts"]] for a in n["agents"]], [[68], [43]])
        self.assertEqual((n["left"], n["low"], n["high"]), (12, 4, 32))
        self.assertEqual(sd.never_found_line(n), "never found: about 12 (4 to 32), spec-auditor 10, track-reviewer 2")

    def test_never_found_is_not_estimated_without_a_recorded_count(self):
        days = self.never_found_days()
        n = sd.never_found(days, {}, {})
        self.assertEqual((n["left"], n["low"], n["high"], n["estimated"]), (None, None, None, 0))
        self.assertEqual([(a["estimated"], a["why"], a["caught"]) for a in n["agents"]],
                         [(False, "no recorded count on known cases", 31), (False, "no recorded count on known cases", 4)])
        self.assertEqual(sd.never_found_line(n), "never found: not estimated (spec-auditor: no recorded count on known "
                         "cases; track-reviewer: no recorded count on known cases)")
        n = sd.never_found(days, self.recounted(named=0), {})
        self.assertEqual(n["agents"][1]["why"], "it names none of its known faults")
        self.assertEqual((n["left"], n["low"], n["high"]), (10, 4, 23))
        self.assertEqual(sd.never_found_line(n), "never found: about 10 (4 to 23), spec-auditor 10")
        n = sd.never_found(days, self.recounted(of=0), {})
        self.assertEqual(n["agents"][1]["why"], "it has no known fault")

    def test_never_found_is_never_below_zero_and_skips_a_line_off_the_list(self):
        day13 = "".join(f"- **Defect** D13.{i} — found: {r} · made: Day 13 · x.\n" for i, r in enumerate(
            ["track-reviewer · cause: process"] + ["review · cause: implementation"] * 5, 1))
        day15 = "- **Defect** D15.1 — found: CI · cause: spec · made: Day 15 · x.\n"  # off the list before Day 16
        n = sd.never_found([dict(day=13, defects=sd.defect_lines(day13, 13)),
                            dict(day=15, defects=sd.defect_lines(day15, 15))], self.CASES, {})
        self.assertEqual(n["found"], 6)
        keys = ("caught", "later", "left", "low", "high")
        self.assertEqual([tuple(a[k] for k in keys) for a in n["agents"]], [(0, 0, 0, 0, 0), (1, 5, 0, 0, 0)])

    SECOND = dict(named=14, of=21, clean=0, clean_of=1, runs=3, brief="c37378b", since="2026-12-26T01:45:21+01:00")

    def test_a_catch_is_read_with_the_count_in_force_when_its_day_closed(self):
        days, one = self.never_found_days(), self.CASES
        two = dict(one, **{"track-reviewer": [*one["track-reviewer"], self.SECOND]})
        closed = {12: "2026-11-15T19:01:15Z", 13: "2026-11-18T23:47:21Z", 16: "2026-11-27T21:05:27Z"}
        # a count recorded after every Day closed changes nothing of the estimate, and is there with no catch
        before, after = (sd.never_found(days, h, closed) for h in (one, two))
        keys = ("left", "low", "high")
        self.assertEqual([after[k] for k in keys], [before[k] for k in keys])
        used = after["agents"][1]["counts"]
        self.assertEqual([(c["named"], c["days"], c["caught"], c["early"]) for c in used], [(9, [13, 16], 4, 3), (14, [], 0, 0)])
        self.assertEqual([(c["clean"], c["clean_of"], c["since"]) for c in used], [(1, 1, "2026-11-24"), (0, 1, "2026-12-26")])
        # a Day still open takes the newest: 3 catches at 9 of 21 miss 4, one at 14 of 21 misses 0.5
        still = sd.never_found(days, two, {k: v for k, v in closed.items() if k != 16})["agents"][1]
        self.assertEqual([(c["days"], c["caught"]) for c in still["counts"]], [([13], 3), ([16], 1)])
        self.assertEqual((still["missed"], still["left"]), (5, 2))
        # the time is compared, not its text: 00:50Z is after 01:45 in a zone an hour ahead
        late = sd.never_found(days, two, {**closed, 16: "2026-12-26T00:50:00Z"})["agents"][1]
        self.assertEqual([c["days"] for c in late["counts"]], [[13], [16]])

    def test_a_newest_count_that_names_nothing_leaves_the_estimate_and_has_a_percentage(self):
        history = dict(self.CASES, **{"track-reviewer": [*self.CASES["track-reviewer"], dict(self.SECOND, named=0)]})
        got = sd.never_found(self.never_found_days(), history, dict.fromkeys((12, 13, 16), "2026-11-28T00:00:00Z"))["agents"][1]
        self.assertEqual((got["estimated"], got["left"], [c["hit_pct"] for c in got["counts"]]), (True, 2, [43, 0]))

    def test_the_history_has_a_count_for_each_merge_that_recorded_another(self):
        case = lambda known, rec: json.dumps(dict(cases=[dict(known=k) for k in known], recorded=rec))
        first, second = dict(named=1, clean=1, runs=3, brief="a"), dict(named=2, clean=0, runs=3, brief="b")
        texts = {"s1": case([["x", "y"], []], None), "s2": case([["x", "y"], []], first),
                 "s3": case([["x", "y", "z"], []], first), "s4": case([["x", "y", "z"], []], second),
                 # counted again over one fault more, with the same totals and another record of its cases
                 "s5": case([["x", "y", "z", "w"], []], dict(second, cases=[1]))}
        blobs = mock.Mock(read=lambda sha, path: texts[sha] if "track-reviewer" in path else "")
        log = "".join(f"s{i} 2026-11-0{i}T10:00:00+01:00\n" for i in range(1, 6))
        module = sys.modules["spec_drift_never_found"]
        with mock.patch.object(module, "at_commits", side_effect=lambda *a: log if "track" in a[-1] else "") as git:
            got = sd.case_history("head", blobs)
        self.assertEqual(got["spec-auditor"], [])
        self.assertEqual("".join(c["since"][9] for c in got["track-reviewer"]), "245")
        # the third merge added a known fault and recorded nothing: no count was taken on three
        self.assertEqual([(c["named"], c["of"], c["clean"], c["clean_of"], c["since"][:10]) for c in got["track-reviewer"]],
                         [(1, 2, 1, 1, "2026-11-02"), (2, 3, 0, 1, "2026-11-04"), (2, 4, 0, 1, "2026-11-05")])
        self.assertTrue(all("--first-parent" in c.args and "--reverse" in c.args for c in git.call_args_list))

    def test_a_day_closes_when_its_closing_pull_request_merges(self):
        days = [dict(day=1, prs=[dict(number=1, kind="spec"), dict(number=2, kind="close")]), dict(day=2, prs=[dict(number=3, kind="code")])]
        prs = {n: dict(mergedAt=f"2026-11-0{n}T10:00:00Z") for n in (1, 2, 3)}
        self.assertEqual(sd.days_closed(days, prs), {1: "2026-11-02T10:00:00Z"})

    def test_the_repositorys_own_case_sets_are_read_with_a_recorded_count(self):
        root, texts = os.path.dirname(os.path.dirname(HERE)), {}
        for agent, _ in sd.CASE_AGENTS:
            with open(os.path.join(root, sd.CASES_DIR + agent + ".json"), encoding="utf-8") as f:
                texts[agent] = f.read()
        counts = sd.case_counts(texts)
        self.assertEqual(sorted(counts), ["spec-auditor", "track-reviewer"])
        self.assertTrue(all(0 < c["named"] <= c["of"] for c in counts.values()), counts)

    def test_case_counts_reads_named_and_the_known_faults_and_skips_a_torn_set(self):
        texts = {"spec-auditor": '{"cases": [{"known": [{"id": "a"}, {"id": "b"}]}, {"known": []}], '
                                 '"recorded": {"named": 1, "clean": 2, "runs": 3, "brief": "the brief"}}',
                 "track-reviewer": "{not json", "defect-rater": None}
        self.assertEqual(sd.case_counts(texts), {"spec-auditor": dict(named=1, of=2, clean=2, clean_of=1, runs=3, brief="the brief")})

    def test_wilson_gives_the_interval_of_a_count(self):
        self.assertEqual([round(x, 3) for x in sd.wilson(30, 44)], [0.534, 0.8])
        self.assertEqual([round(x, 3) for x in sd.wilson(9, 21)], [0.245, 0.635])
        self.assertEqual(sd.wilson(0, 0), (0.0, 1.0))

    def test_the_page_and_the_counts_start_ci_and_the_drivers_reviewer_on_the_same_day(self):
        import spec_drift_views
        self.assertEqual((spec_drift_views.PRF_FROM, sd.PR_LAYERS_FROM), (16, 16))


class RepoUrlTest(unittest.TestCase):
    """The page's source links name the repository it was built from, not a fixed one."""

    def test_the_url_is_the_repositorys_on_github_and_none_without_a_remote(self):
        git = sys.modules["spec_drift_git"]
        with mock.patch.object(git, "run", return_value="https://github.com/someone/fork\n"):
            self.assertEqual(sd.repo_url(), "https://github.com/someone/fork")
        with mock.patch.object(git, "run", side_effect=subprocess.CalledProcessError(1, "gh")):
            self.assertIsNone(sd.repo_url())


class DefectTest(unittest.TestCase):
    """Defect lines' IDs, and the ones that repeat an earlier defect (specs/README.md)."""

    def setUp(self):
        self.days = [dict(day=d, defects=sd.defect_lines(t, d)) for d, t in DEFECT_NOTES.items()]

    def test_each_defect_line_gives_its_id_and_same_as_and_no_other_line_does(self):
        self.assertEqual([[(x["id"], x["same_as"]) for x in d["defects"]] for d in self.days], [
            [("D21.1", None), ("D21.2", None), (None, None)],
            [("D28.1", "D21.2"), ("D28.2", "D21.1"), ("D28.3", "D21.9"), ("D27.4", None), ("D28.5", "D30.1"),
             ("D28.6", "21.2"), ("D28", None), ("D28.8", None)],
            [("D30.1", None)]])

    def test_a_recurrence_names_an_earlier_defect_and_every_bad_id_is_reported(self):
        self.assertEqual(sd.recurrence(self.days), dict(
            defects=12, with_id=9,
            recurrences=[dict(id="D28.1", same_as="D21.2"), dict(id="D28.2", same_as="D21.1")],
            problems=["D28.3: same-as: D21.9 names no Defect line",
                      "Day 28: Defect ID D27.4 is not D28.<n>",
                      "D28.5: same-as: D30.1 is not an earlier defect",
                      "D28.6: same-as: 21.2 is not an ID like D21.2",
                      "Day 28: Defect ID D28 is not D28.<n>"]))

    def test_a_defect_line_keeps_the_day_it_was_made_as_written(self):
        lines = sd.defect_lines(
            "- **Defect** D6.1 — found: dashboard · cause: spec · made: Day 04 · C04.14 restated a hold.\n"
            "- **Defect** D6.2 — found: self · cause: implementation · made: none · same-as: D6.1 · a tool.\n"
            "- **Defect** D6.3 — found: self · no made: field before the text.\n", 6)
        self.assertEqual([x["made"] for x in lines], ["Day 04", "none", None])

    def test_an_id_used_twice_or_a_same_as_with_no_id_is_reported(self):
        days = [dict(day=5, defects=sd.defect_lines(
            "- **Defect** D5.1 — found: self · x.\n- **Defect** D5.1 — found: self · y.\n"
            "- **Defect** — same-as: D5.1 · found: self · z.\n", 5))]
        self.assertEqual(sd.recurrence(days), dict(defects=3, with_id=1, recurrences=[], problems=[
            "Day 5: Defect ID D5.1 is used twice", "Day 5: a Defect line with same-as: D5.1 has no ID"]))


if __name__ == "__main__":
    unittest.main()
