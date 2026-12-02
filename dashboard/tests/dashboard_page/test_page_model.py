"""The page's model(), run in node on small made-up data, and the page booted on a document that accepts anything."""

import re
import shutil
import unittest

from page_harness import ABILITIES, BOOT_PRESS, FOLD_ITEMS, GONE_KEYS, HOW_BLOB, NEEDS, PROMISES, UNDER_LINE, VIEW_FOR, a_day, an_issue, boot, data, demo_data, lane, model, node, page_script, page_style, park, promise, read, run_step, sd, views


@unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
class ModelTest(unittest.TestCase):
    def test_the_header_says_when_the_data_was_read_and_what_is_next(self):
        head = model(data())["head"]
        self.assertEqual((head["project"], head["when"], head["commit"], head["demo"]), ("toy", "3 Jan 2026 at 09:30", "abcdef1", False))
        self.assertEqual(head["now"], "Days 1 to 2 are closed and Day 3 is in progress.")
        self.assertEqual(head["next"], "Day 03 Track A: `run`")
        self.assertEqual(head["took"], "")

    def test_the_graphs_that_left_the_page_are_not_in_the_model(self):
        self.assertEqual([k for k in GONE_KEYS if k in model(demo_data())], [])
        self.assertEqual([k for k in GONE_KEYS if k in model({})], [])

    def test_the_header_says_how_many_dates_the_days_took(self):
        # A Day is a step of the plan, not a calendar day: two Days share a date here. The Day in progress is not
        # counted, and neither is a pull request outside any Day that merged later, whatever Day its row carries.
        days = [a_day(1, worked=["2026-01-02", "2026-01-02"]), a_day(2, worked=["2026-01-02", "2026-01-03"]), a_day(3, "active", worked=["2026-01-06", "2026-01-06"])]
        rows = [dict(pr=4, date="2026-01-05", day=2)]
        self.assertEqual(model(data(days=days, rows=rows))["head"]["took"], "Days 1 to 2 took 2 dates")

    def test_what_needs_attention_is_the_counted_rule_put_into_words(self):
        got = model(data(needs_attention=NEEDS))["attention"]
        self.assertEqual((got["count"], got["head"], got["at"]), (2, "2 need a decision or a fix", ", at pull request #9"))
        self.assertEqual([(g["key"], g["mark"], g["n"], g["title"], len(g["lines"])) for g in got["groups"]],
                         [("broken", "bad", 1, "Broken · 1", 1), ("repair", "rep", 0, "To repair · 0", 0),
                          ("waiting", "hnd", 1, "Waiting for you · 1", 1)])
        # what is folded is said under the headline and left out of it; a fold with nothing in it is not drawn
        self.assertEqual(got["below"], [dict(mark="unp", text="8 hold, never proved")])
        self.assertEqual([(f["key"], f["title"]) for f in got["folded"]], [("never", "Hold, never proved · 8")])
        self.assertEqual(got["unread"], ["Replay report: absent (3)"])

    def test_a_line_names_its_ids_its_day_and_the_graphs_that_draw_it(self):
        got = model(data(needs_attention=NEEDS))["attention"]
        broken, waiting, never = got["groups"][0]["lines"][0], got["groups"][2]["lines"][0], got["folded"][0]["lines"][0]
        self.assertEqual(broken, dict(mark="bad", ids="C1.1 · Day 1", more=[], text="The replay fails: `x`.", at=[
            dict(id="prt", title="What can the driver do, and can I rely on it?"), dict(id="mrg", title="Does the code still pass the spec?")]))
        self.assertEqual((waiting["ids"], waiting["at"]), ("H2.1 · Day 2", []))
        # eight ids: the first six, and the rest folded; seven would fold one id alone, so they are all printed
        self.assertEqual((never["ids"], never["more"]), ("C1.2 C1.3 C1.4 C1.5 C1.6 C1.7", ["C1.8", "C1.9"]))
        seven = dict(NEEDS, lines=[dict(NEEDS["lines"][2], ids=NEEDS["lines"][2]["ids"][:7])])
        line = model(data(needs_attention=seven))["attention"]["folded"][0]["lines"][0]
        self.assertEqual((line["ids"], line["more"]), ("C1.2 C1.3 C1.4 C1.5 C1.6 C1.7 C1.8", []))

    def test_the_marks_hang_under_the_day_each_belongs_to(self):
        rows = [dict(phase=0, days=[1, 2], stop=None), dict(phase=1, days=[3], stop=None)]
        got = model(data(needs_attention=NEEDS, meta=dict(project="toy", where=dict(rows=rows, names={}))))["attention"]
        self.assertEqual([(d["label"], d["n"], d["end"], len(d["marks"])) for d in got["days"]],
                         [("1", 1, False, 9), ("2", 1, True, 1), ("3", 0, True, 0), ("no Day", 0, False, 0)])
        self.assertEqual([m["tip"] for m in got["days"][0]["marks"][:2]], ["C1.1: broken", "C1.2: holds, never proved"])
        self.assertEqual(got["daysSay"], "The marks under the Day each belongs to. Of the 2 that need a decision or a fix: "
                         "1 on Day 1 and 1 on Day 2. 8 marks are of what is folded below.")

    def test_a_chip_is_the_figure_the_rule_counted_for_its_graph(self):
        got = model(data(needs_attention=NEEDS))["attention"]["chips"]
        self.assertEqual(got, dict(prt=[dict(mark="bad", n=1, name="broken", text="1 broken"),
                                        dict(mark="unp", n=8, name="never proved", text="8 never proved")],
                                   mrg=[dict(mark="bad", n=1, name="broken", text="1 broken")]))

    def test_the_headline_says_one_and_none_in_words(self):
        head = lambda n: model(data(needs_attention=dict(NEEDS, count=n, last_pr=None)))["attention"]  # noqa: E731
        self.assertEqual((head(1)["head"], head(1)["at"]), ("1 needs a decision or a fix", ""))
        self.assertEqual(head(0)["head"], "Nothing needs a decision or a fix")

    def test_data_without_the_rule_draws_no_panel(self):
        # the old list alone (a page built before the rule) is not grouped by the page any more
        self.assertIsNone(model(data())["attention"])
        self.assertIsNone(model(data(attention=[dict(id="C1.1", reason="replay_failed", detail="x")]))["attention"])

    def test_the_promises_are_counted_in_the_state_each_criterion_has(self):
        # C1.1 broken, C1.2 proven, C1.3 replaced, C1.4 open, C1.5 unchecked, C2.1 unproven, C2.2 repair, C2.3 skipped,
        # C3.1 building: one in each state. The merge graph's reconcile line reads this count.
        p = model(data(**PROMISES))["promises"]
        self.assertEqual(sorted(p["states"].values()), [1] * 9)
        self.assertEqual(p["states"], dict.fromkeys(("proven", "unproven", "repair", "broken", "skipped", "replaced", "building", "open", "unchecked"), 1))
        self.assertEqual((p["counts"], p["total"]), ([["proven", 1], ["unproven", 1], ["repair", 1], ["broken", 1], ["skipped", 1]], 5))

    def test_graph_6_keeps_each_merges_gap_its_time_open_and_its_failed_check(self):
        row = lambda pr, kind, day, gap, **more: dict(dict(pr=pr, kind=kind, day=day, gap_full=gap, title=f"`{kind}`", date="2026-01-01"), **more)
        check = lambda n, hours, failed=0: dict(number=n, hours=hours, failed=failed, failed_in=["PR checks"] * bool(failed))
        g = model(data(rows=[row(None, "origin", 0, 50.0), row(1, "spec", 1, 54.0, own_day=1), row(2, "code", 1, 48.0, own_day=1),
                             row(3, "close", 1, 48.0, own_day=1), row(4, "other", 1, 47.0),
                             row(5, "code", 1, 47.0, gap_chance=52.0, gap_chance_band=[50.0, 54.0])],
                       verification=[check(1, 0.05), check(2, 2.0, 2), check(3, 0.1), check(4, 0.1), check(5, 0.1)]))["g6"]
        self.assertEqual([k[1] for k in g["key"]], ["Spec merge 1", "Code merge 1", "A Day's close 1", "Other (tooling, dashboard) 2",
                                                   "A check failed before the merge 1"])
        self.assertEqual(g["bands"], [dict(day=0, n=1), dict(day=1, n=5)])
        self.assertEqual([m["y"] for m in g["merges"]], [0.5, 0.1, 0.7, 0.7, 0.8, 0.8])  # the scale runs from 55° down to 45°
        self.assertEqual(g["merges"][0]["t"], "The first commit · the first commit · before Day 1")
        code = g["merges"][2]
        self.assertEqual((code["t"], code["b"]), ("Pull request #2 · code · Day 1", [
            "`code`", "Spec and code 48.0° apart, down 6.0° from the merge before. Open for 2.0 h before it merged. "
                      "A check failed on it first (PR checks)."]))
        self.assertEqual(g["merges"][3]["b"][1], "Spec and code 48.0° apart, unchanged. Open for 6 minutes before it merged. No check failed on it.")
        self.assertGreater(code["h"], g["merges"][1]["h"])  # two hours open draws a taller bar than three minutes
        self.assertEqual(g["read"]["t"], "Now 47.0° apart, where chance alone would give 52.0°")
        self.assertEqual(g["read"]["b"], ["The specs and the code share more names than chance would: nineteen times in twenty, chance gives "
                                          "50.0° to 54.0°. On average a spec merge moved the dot up by 4.0° and a code merge down by 6.0°. "
                                          "1 of 5 pull requests had a check of any workflow fail before they merged."])
        self.assertEqual(g["table"]["rows"][2], ["#2", "code", 1, "2026-01-01", "48.0", 120, "yes"])
        self.assertEqual(g["table"]["rows"][4][:3], ["#4", "other", ""])
        self.assertEqual(g["merges"][4]["t"], "Pull request #4 · other · outside any Day, merged after Day 1 closed")
        self.assertEqual(g["merges"][5]["t"], "Pull request #5 · other · outside any Day, merged after Day 1 closed")
        self.assertTrue(g["say"].endswith("The first column is the first commit, before any pull request."))

    def test_a_days_spec_change_merged_before_the_day_before_closed_still_belongs_to_its_own_day(self):
        row = lambda pr, kind, day, gap, **more: dict(dict(pr=pr, kind=kind, day=day, gap_full=gap, title=f"`{kind}`", date="2026-01-01"), **more)
        g = model(data(rows=[row(None, "origin", 0, 50.0), row(1, "code", 1, 48.0, own_day=1), row(2, "spec", 1, 54.0, own_day=2),
                             row(3, "other", 1, 47.0), row(4, "close", 1, 48.0, own_day=1), row(5, "other", 1, 47.0)]))["g6"]
        self.assertEqual([m["day"] for m in g["merges"]], [0, 1, 2, 0, 1, 0])
        self.assertTrue(g["merges"][2]["t"].endswith("· spec · Day 2"))
        self.assertTrue(g["merges"][3]["t"].endswith("outside any Day, merged while Day 2 was open"))
        self.assertEqual(g["bands"], [dict(day=0, n=1), dict(day=1, n=1), dict(day=2, n=2), dict(day=1, n=1), dict(day=2, n=1)])
        self.assertTrue(g["merges"][5]["t"].endswith("outside any Day, merged while Day 2 was open"))

    def test_graph_7_puts_each_defect_at_the_gate_that_caught_it(self):
        defect = lambda i, found, cause, made, same=None: dict(id=i, found=found, cause=cause, made=made, same_as=same, problem=None)
        days = [a_day(1, defects=[defect("D1.1", "auditor", "spec", "Day 01"), defect("D1.2", "Track A", "implementation", "none")],
                      relabel=dict(stage=[3, 4], cause=[4, 4], made=[2, 4])),
                a_day(2, defects=[defect("D2.1", "close", "process", "Day 01", "D1.1"), defect("D2.2", "seen red", "a typo", None)]),
                a_day(3, "active")]
        g = model(data(days=days, defect_recurrence=dict(recurrences=[dict(id="D2.1", same_as="D1.1")]),
                       gate_report=dict(gates=[dict(gate="auditors", found="auditor", defects=1, runs=2, cost=1.0),
                                               dict(gate="hooks", found=None, defects=0, runs=1, cost=0.1)])))["g7"]
        self.assertEqual([[len(c) for c in r["cells"]] for r in g["rows"]], [[1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0], [0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0], [0] * 14])
        self.assertEqual([r["note"] for r in g["rows"]], ["3 of 12 · 25%", "not read yet", "read at its close"])
        dots = {o["id"]: o for r in g["rows"] for o in r["dots"]}
        self.assertEqual([(o["id"], o["cause"], o["escaped"], o["back"]) for o in dots.values()], [
            ("D1.1", "spec", False, False), ("D1.2", "implementation", False, False), ("D2.1", "process", True, True),
            ("D2.2", "other", False, False)])
        self.assertEqual((dots["D2.1"]["t"], dots["D2.1"]["b"]), (
            "D2.1 · process · caught by: the close",
            ["Made on Day 1 and caught on Day 2: it escaped for 1 Day. The same problem as D1.1, back again."]))
        self.assertEqual(dots["D1.2"]["b"], ["Made outside any Day: in the plan, a tool or a machine. Noticed by: Track A."])
        self.assertEqual(dots["D2.2"]["b"], ["Caught on Day 2; its line does not say which Day made it."])
        self.assertEqual([x["sub"] for x in g["gates"]], ["1 caught · 2 runs · $1.00", "0 caught", "0 caught", "1 caught", "0 caught", "0 caught",
                                                         "0 caught", "0 caught", "1 caught · tracks, the session", "1 caught", "0 caught",
                                                         "0 caught", "0 caught", "0 caught"])
        self.assertEqual(g["read"]["t"], "4 defects; the auditors caught 1 of them before any code was written")
        self.assertEqual(g["read"]["b"], ["1 was in a spec. 1 escaped from an earlier Day and 1 came back. A second reader gave 3 of 12 "
                                          "tags differently. Each catch cost about $1.00 at the auditors."])

    def test_graph_2_marks_a_day_over_the_baseline_and_keeps_a_yardstick_never_counted_apart(self):
        value = lambda day, v, text: dict(day=day, value=v, text=text)
        got = model(data(yardsticks=dict(days=[1, 2], problems=[], rows=[
            dict(key="cost", name="Cost of each merged pull request", unit="$", decimals=2, baseline=1.5,
                 values=[value(1, 1.2, "`$6` over 5"), value(2, 1.8, "$9 over 5")]),
            dict(key="parks", name="Times it stopped", unit="", decimals=0, baseline=None,
                 values=[value(1, None, "none yet"), value(2, None, "none yet: only fake projects")])])))
        g, cost = got["g2"], got["g2"]["rows"][0]
        self.assertEqual(g["cols"], [1, 2, 3])
        self.assertEqual([(c["text"], c["over"]) for c in cost["cells"]], [("$1.20", False), ("$1.80", True), ("·", False)])
        self.assertEqual((cost["cells"][1]["t"], cost["cells"][1]["b"]),
                         ("Cost of each merged pull request · Day 2: $1.80, above the baseline of $1.50", ["$9 over 5"]))
        self.assertEqual(cost["cells"][2]["b"], ["Day 3 is in progress: it is counted at its close."])
        self.assertEqual((cost["note"], round(cost["line"], 3)), ("kit's baseline: $1.50", 0.833))
        # The row already says "Not measured yet": the cell's own "none yet:" is not said after it.
        self.assertEqual(g["waiting"], [dict(name="Times it stopped", why="only fake projects")])
        self.assertEqual(g["read"]["t"], "Above the kit's baseline on 1 of 2 Days for cost")
        self.assertIn(["Times it stopped", "only fake projects."], got["notMeasured"])
        self.assertEqual(got["notMeasured"][-1][0], "Where a date's time goes, and who waits for whom")

    def test_graph_2_draws_each_yardstick_as_a_bullet_on_its_own_scale_over_the_columns_days(self):
        value = lambda day, v: dict(day=day, value=v, text="")
        yard = dict(days=[1, 2], problems=[], rows=[
            dict(key="cost", name="Cost", unit="$", decimals=2, baseline=1.5, average=[2.0, 1.5, None],
                 values=[value(1, 2.0), value(2, 1.0), value(14, 9.0)]),
            dict(key="refusals", name="Refused", unit="", decimals=0, baseline=None, average=[4.0, 5.0],
                 values=[value(1, 4), value(2, 6)])])
        # Which way is better is read from the gel's panels (spec_drift_views.LOWER_BETTER), as spec-drift.py writes them.
        g = model(data(yardsticks=yard, gel=views.gel(dict(yardsticks=yard))))["g2"]
        cost, ref = (r["bullet"] for r in g["rows"])
        # Scale: the largest of the Days, the kit and the average, and a little more; Day 14 has no column, so it is left out.
        top = 2.0 * 1.08
        self.assertEqual([round(cost[k], 3) for k in ("lo", "hi", "last", "avg", "base")],
                         [round(v / top, 3) for v in (1.0, 2.0, 1.0, 1.5, 1.5)])
        self.assertEqual((cost["now"], cost["day"], cost["avgText"], cost["cmp"]), ("$1.00", 2, "$1.50", "better"))
        self.assertEqual([p["day"] for p in cost["spark"]], [1, 2])
        self.assertEqual(cost["b"], ["Every Day between $1.00 and $2.00, average so far $1.50; the kit with a person driving every step: $1.50. "
                                     "The last Day was better than the average."])
        # Refusals have no better direction: no colour, though the last Day is over the average.
        self.assertEqual((ref["cmp"], ref["base"], ref["now"]), ("", None, "6"))

    def test_graph_7_pipeline_puts_the_same_dots_at_their_gates_and_counts_the_stops(self):
        defect = lambda i, found, cause: dict(id=i, found=found, cause=cause, made="Day 01", same_as=None, problem=None)
        days = [a_day(1, defects=[defect("D1.1", "auditor", "spec"), defect("D1.2", "Track A", "implementation"),
                                  defect("D1.3", "review", "process"), defect("D1.4", "close", "process")]), a_day(2, "active")]
        g = model(data(days=days, refusals=[dict(date="2026-01-01", guard="read-guard", refused=3), dict(date="2026-01-02", guard="read-guard", refused=2),
                                            dict(date="2026-01-02", guard="step-guard", refused=1)],
                       verification=[dict(number=1, failed_in=["PR checks", "Tests"]), dict(number=2, failed_in=["PR checks"]), dict(number=3, failed_in=[])],
                       rows=[dict(pr=None), dict(pr=1, day=1), dict(pr=2, day=1)]))["g7"]
        P = g["pipe"]
        self.assertEqual([s["name"] for s in P["stages"]], ["Before any code", "Writing a track, on this machine", "The close",
                                                          "CI on every pull request", "You", "After the merge"])
        gates = {n: x for s in [*P["stages"], P["hooks"]] for x in s["gates"] for n in x["names"]}
        self.assertEqual([o["id"] for o in gates["spec-auditor"]["dots"]], ["D1.1"])
        self.assertEqual([o["id"] for o in gates["Noticed in the work"]["dots"]], ["D1.2"])
        self.assertEqual([o["id"] for o in gates["Diff review"]["dots"]], ["D1.3"])
        self.assertEqual(gates["Noticed in the work"]["by"], "by: tracks 1 · self 0 · other 0")
        # Both views hold the same dots: the pipeline cannot disagree with the rows by Day.
        self.assertEqual(sorted(o["id"] for s in P["stages"] for x in s["gates"] if x["dots"] for o in x["dots"]), sorted(o["id"] for r in g["rows"] for o in r["dots"]))
        self.assertEqual([gates[n]["stop"] for n in ("read-guard", "step-guard", "auditor-guard", "Tests", "Track breaks", "Your merge")],
                         ["5 refused", "1 refused", "0 refused", "failed on 1 pull request", "failed on 0 pull requests", "2 pull requests merged"])
        notes = {s["name"]: s["note"] for s in P["stages"]}
        self.assertEqual((P["hooks"]["note"], notes["CI on every pull request"]), ("6 refusals", "the PR checks workflow failed on 2 pull requests; graph 6 counts any workflow"))
        self.assertEqual((gates["ruff"]["plain"], gates["Style check"]["plain"], gates["Compose and Prometheus"]["kind"]),
                         ("not counted yet", "in the PR checks' count", "kit"))
        self.assertEqual([(p["name"], p["n"], p["pct"]) for p in P["phases"]],
                         [("Before any code", 1, 25), ("While writing", 2, 50), ("At the close", 1, 25), ("After the merge", 0, 0)])
        self.assertEqual(P["gates"], 43)

    def test_graph_7_sends_every_pull_request_through_ci_and_the_merge_with_the_hooks_beside_the_pipe(self):
        defect = lambda i, found: dict(id=i, found=found, cause="process", made="Day 12", same_as=None, problem=None)
        g = model(data(days=[a_day(12, defects=[defect("D12.1", "review"), defect("D12.2", "self"), defect("D12.3", "rehearsal")])],
                       refusals=[dict(date="2026-01-01", guard="read-guard", refused=3)]))["g7"]
        P = g["pipe"]
        # The track loop wraps the writing alone; the spec change, each track and the close then pass CI and the merge,
        # the closing PR's rehearsal among CI's checks, and the replay after the merge.
        self.assertEqual([(s["name"], s.get("loop", False)) for s in P["stages"]],
                         [("Before any code", False), ("Writing a track, on this machine", True), ("The close", False),
                          ("CI on every pull request", False), ("You", False), ("After the merge", False)])
        where = {n: s["name"] for s in P["stages"] for x in s["gates"] for n in x["names"]}
        self.assertEqual([where.get(n) for n in ("close-evidence --rehearse", "Diff review", "Your merge")],
                         ["CI on every pull request", "Writing a track, on this machine", "You"])
        # The hooks run in every stage: a band beside the pipe, not a stage of it, with the same refusal counts.
        self.assertEqual([x["names"][0] for x in P["hooks"]["gates"]], ["step-guard", "read-guard", "auditor-guard", "cap-output"])
        self.assertEqual((P["hooks"]["note"], P["hooks"]["gates"][1]["stop"]), ("3 refusals", "3 refused"))
        # The main session's diff review is a gate of its own; the work no longer counts reviews.
        gates = {n: x for s in P["stages"] for x in s["gates"] for n in x["names"]}
        self.assertEqual([[o["id"] for o in gates[n]["dots"]] for n in ("Diff review", "Noticed in the work")], [["D12.1"], ["D12.2"]])
        self.assertEqual(gates["Noticed in the work"]["by"], "by: tracks 0 · self 1 · other 0")
        self.assertEqual([len(c) for c in g["rows"][0]["cells"]], [0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 0])
        # A phase's end sits after the Day's pipe: nothing counts its auditors apart yet.
        self.assertEqual((P["phase_end"]["name"], [x["names"] for x in P["phase_end"]["gates"]], P["phase_end"]["gates"][0]["plain"]),
                         ("End of a phase", [["plan-auditor"], ["security-ops-auditor", "agentic-engineering-auditor", "architecture-auditor"]],
                          "not counted yet"))
        self.assertNotIn("seven", g["say"])

    def test_the_pages_source_links_go_to_the_repository_the_data_names(self):
        blob = lambda meta: node(HOW_BLOB, dict(meta=meta))
        self.assertEqual(blob(dict(repo_url="https://github.com/someone/fork")), "https://github.com/someone/fork/blob/main/")
        self.assertEqual(blob(dict(project="toy")), None)

    def test_graph_1_counts_the_promises_built_and_written_at_each_merge_and_what_is_left_before_the_stop(self):
        # The unnumbered hand-off counts in `open` but not in the numbered count the graph draws.
        col = lambda pr, built, got, written, open_numbered: dict(pr=pr, built=built, got=got, written=written,
                                                                   open=open_numbered + 1, open_numbered=open_numbered, opened=[], closed=[])
        look = dict(columns=[col(None, 0, [], 10, 0), col(1, 0, [], 14, 1), col(2, 2, ["C2.1", "C2.2"], 14, 1), col(3, 3, ["C2.3"], 14, 1)],
                    pending=dict(day=3, tracks=[dict(track="F", ids=["C3.1", "C3.2"]), dict(track="G", ids=["C3.3"])], at_close=["C3.4"]),
                    hand_offs=[dict(id="H03.1", to=[4], closed=None), dict(id=None, to=[4], closed=None), dict(id="H02.1", to=[4], closed="Day 3")])
        rows = [dict(pr=None, kind="origin", day=0, title="The first commit"), dict(pr=1, kind="spec", day=2, own_day=2, title="`spec`"),
                dict(pr=2, kind="code", day=2, own_day=2, title="`code`"), dict(pr=3, kind="close", day=2, own_day=2, title="`close`")]
        g = model(data(rows=rows, look_ahead=look, order=[1, 2, 3, 4], now=dict(current_day=3, stop_after=4)))["g1"]
        self.assertEqual([(m["built"], m["written"], m["open"]) for m in g["merges"]], [(0, 10, 0), (0, 14, 1), (2, 14, 1), (3, 14, 1)])
        self.assertEqual((g["merges"][1]["t"], g["merges"][1]["b"]), ("Pull request #1 · spec · Day 2", [
            "`spec`", "Its spec wrote 4 promises. Built no promise. 0 of 14 built after it. 1 hand-off open after it."]))
        self.assertEqual(g["merges"][2]["b"][1], "Built C2.1, C2.2. 2 of 14 built after it. 1 hand-off open after it.")
        self.assertEqual([(a["label"], a["day"], a["built"]) for a in g["ahead"]], [("F", 3, 5), ("G", 3, 6), ("close", 3, 7)])
        self.assertEqual((g["ahead"][0]["t"], g["ahead"][0]["b"]), ("Day 3 track F · specified, not merged",
                                                                     ["Would build C3.1, C3.2.", "5 of 14 built after it."]))
        self.assertEqual(g["ahead"][2]["b"][0], "The close ticks each promise with its evidence and leaves the hand-offs for the Days after.")
        self.assertEqual([(u["day"], u["waits"], u["ids"]) for u in g["unknown"]], [(4, 1, ["H03.1"])])
        self.assertEqual((g["pMax"], g["hMax"], g["stop"]), (20, 6, 4))
        self.assertEqual(g["bands"], [dict(day=0, n=1), dict(day=2, n=3), dict(day=3, n=3)])
        self.assertEqual(g["read"]["t"], "3 of 14 promises built · 4 promises and Day 4 before the stop")
        self.assertEqual(g["read"]["b"], ["Day 3 has 2 tracks left (F: 2, G: 1) and its close.",
                                          "Day 4 has no spec, so its size cannot be drawn. 1 numbered hand-off waits for it (H03.1).",
                                          "After Day 4 the plan stops for the maintainer. What comes after is not specified, so the graph "
                                          "ends there and gives no percentage of the whole plan."])
        self.assertEqual([k[1] for k in g["key"]], ["Spec merge 1", "Code merge 1", "A Day's close 1", "Other (tooling, dashboard) 0",
                                                   "Promises built", "Promises written", "Hand-offs open", "Specified, not merged", "Not specified yet"])
        self.assertEqual(g["table"]["head"], ["Merge", "Kind", "Day", "Built", "Written", "Hand-offs open"])
        self.assertEqual(g["table"]["rows"][0], ["start", "the first commit", "", 0, 10, 0])
        self.assertEqual(g["table"]["rows"][-1], ["close", "not merged", 3, 7, 14, ""])

    def test_graph_1_with_nothing_ahead_and_no_stop_ends_at_today(self):
        col = lambda pr, built, got: dict(pr=pr, built=built, got=got, written=2, open=0, open_numbered=0, opened=[], closed=[])
        look = dict(columns=[col(None, 0, []), col(1, 1, ["C1.1"])], pending=None, hand_offs=[])
        g = model(data(rows=[dict(pr=None, kind="origin", day=0, title="The first commit"), dict(pr=1, kind="spec", day=1, own_day=1, title="`spec`")],
                       look_ahead=look, now=dict(current_day=3, stop_after=None)))["g1"]
        self.assertEqual((g["ahead"], g["unknown"], g["stop"]), ([], [], None))
        self.assertEqual(g["read"]["t"], "1 of 2 promises built")

    def test_graph_1_names_a_promise_a_closed_day_wrote_and_never_built(self):
        col = lambda pr, built, got: dict(pr=pr, built=built, got=got, written=2, open=0, open_numbered=0, opened=[], closed=[])
        look = dict(columns=[col(None, 0, []), col(1, 1, ["C1.1"])], pending=None, hand_offs=[])
        g = model(data(rows=[dict(pr=None, kind="origin", day=0, title="The first commit"), dict(pr=1, kind="spec", day=1, own_day=1, title="`spec`")],
                       days=[dict(day=1, status="closed", title="One")], criteria_index=[dict(id="C1.1", day=1), dict(id="C1.2", day=1)],
                       look_ahead=look, now=dict(current_day=3, stop_after=None)))["g1"]
        self.assertEqual(g["read"]["t"].split(" · ")[-1], "1 never built")
        self.assertIn("(C1.2)", " ".join(g["read"]["b"]))

    def test_graph_1_without_look_ahead_data_says_nothing_is_merged(self):
        g = model(data())["g1"]
        self.assertNotIn("error", g)
        self.assertEqual((g["merges"], g["read"]["t"]), ([], "Nothing is merged yet"))

    def test_graph_1_ladder_puts_the_project_at_level_1_and_draws_the_level_2_count(self):
        steps = [run_step(n, 1, "merged") for n in "ABCD"]
        g = model(data(driver_runs=dict(source="run log", counted=None, steps=steps, parks=[], level_2=dict(run=3, of=15))))["g1"]
        ladder = g.get("ladder", [])
        self.assertEqual(len(ladder), 4)
        self.assertEqual([r.get("cls") for r in ladder], ["", "now", "", "wait"])
        self.assertEqual(ladder[1].get("state"), "Where the trial's project is: 4 steps run")
        self.assertEqual((ladder[2].get("state"), ladder[2].get("run"), ladder[2].get("of")), ("3 of 15 in a row", 3, 15))
        self.assertEqual(ladder[3].get("state"), "Waits on level 2")
        # Each level card says who starts and who merges at it.
        self.assertEqual([r.get("lv") for r in ladder], ["Level 0", "Level 1", "Level 2", "Level 3"])
        self.assertEqual([r.get("who") for r in ladder[:3]], [[["maintainer", "starts"], ["maintainer", "merges"]],
                                                              [["driver", "starts"], ["maintainer", "merges"]],
                                                              [["driver", "starts"], ["driver", "merges"]]])

    def test_graph_1_ladder_without_a_driver_count_stays_at_level_0(self):
        g = model(data())["g1"]
        ladder = g.get("ladder", [])
        self.assertEqual(len(ladder), 4)
        self.assertEqual([r.get("cls") for r in ladder], ["now", "", "wait", "wait"])
        self.assertEqual(ladder[2].get("state"), "Not counted yet")
        self.assertNotIn("run", ladder[2])

    def test_graph_2_draws_each_rows_average_so_far_inside_its_scale(self):
        value = lambda day, v, text: dict(day=day, value=v, text=text)
        g = model(data(yardsticks=dict(days=[1, 2], problems=[], rows=[
            dict(key="cost", name="Cost of each merged pull request", unit="$", decimals=2, baseline=1.5,
                 values=[value(1, 1.2, "$1.20 over 5"), value(2, 1.8, "$9 over 5")], average=[1.2, 2.4], average_over="pull requests"),
            dict(key="replies", name="Replies", unit="", decimals=0, baseline=None, values=[value(1, 40, "40"), value(2, 50, "50")]),
            # A count's average keeps one decimal, and a noun the page has no singular for is left out.
            dict(key="reread", name="Read again", unit="", decimals=0, baseline=None, values=[value(1, 1, "1"), value(2, 0, "0")],
                 average=[1.0, 0.83], average_over="tokens written")])))["g2"]
        cost, replies, reread = g["rows"]
        self.assertEqual(([a["text"] for a in reread["avg"]], reread["avgNote"]), (["1.0", "0.8"], "average so far: 0.8"))
        self.assertEqual([(a["day"], a["text"], round(a["y"], 3)) for a in cost["avg"]], [(1, "$1.20", 0.5), (2, "$2.40", 1.0)])
        self.assertEqual((cost["avgNote"], round(cost["line"], 3)), ("average so far: $2.40 over every pull request", 0.625))
        self.assertEqual((replies["avg"], replies["avgNote"]), ([], ""))

    def test_graph_2_cost_row_says_its_count_changed_at_day_7(self):
        value = lambda day, v, text: dict(day=day, value=v, text=text)
        got = model(data(yardsticks=dict(days=[1, 2], problems=[], rows=[
            dict(key="cost", name="Cost of each merged pull request", unit="$", decimals=2, baseline=1.5,
                 values=[value(1, 1.2, "$6 over 5"), value(2, 1.8, "$9 over 5")]),
            dict(key="parks", name="Times it stopped", unit="", decimals=0, baseline=None,
                 values=[value(1, 1, "one park"), value(2, 2, "two parks")])])))["g2"]
        self.assertEqual(len(got.get("rows", [])), 2)
        self.assertEqual(got["rows"][0].get("foot"), "Days 1 to 6 count every pull request merged since the last count, outside work included; "
                                                     "from Day 7 on, each Day counts its own only. The two halves of the row do not compare; "
                                                     "graph 8, with a column for each Day, has the split.")
        self.assertIsNone(got["rows"][1].get("foot"))

    def test_graph_10_puts_one_date_on_the_clock_of_the_machine_that_recorded_the_sessions(self):
        # The sessions are stamped +01:00, GitHub's times are UTC: a pull request opened at 09:30Z sits at 10:30 on
        # the clock. A stretch across midnight is clipped to each date, and the last date is the one shown first.
        s = lambda day, agent, start, end, n: {"date": start[:10], "day": day, "agent": agent, "from": start, "to": end, "replies": n}
        clock = dict(sessions=[s(2, "main", "2026-01-02T08:00:00+01:00", "2026-01-02T10:00:00+01:00", 12),
                               s(2, "implementer", "2026-01-02T09:00:00+01:00", "2026-01-02T09:30:00+01:00", 4),
                               s(1, "spec-auditor", "2026-01-01T23:50:00+01:00", "2026-01-02T00:10:00+01:00", 2)],
                     prs=[dict(number=7, day=2, kind="code", branch="day-02/track-a", opened="2026-01-02T09:30:00Z", merged="2026-01-02T10:00:00Z",
                               checks=dict(start="2026-01-02T09:31:00Z", end="2026-01-02T09:40:00Z", runs=4, failed=1)),
                          dict(number=6, day=1, kind="spec", branch="day-01/spec-x", opened="2026-01-01T22:00:00Z", merged="2026-01-02T01:00:00Z", checks=None)])
        got = model(data(clock=clock))
        g = got["g10"]
        self.assertEqual(([d["date"] for d in g["dates"]], g["at"], g["zone"]), (["2026-01-01", "2026-01-02"], 1, "UTC+01:00"))
        jan2 = g["dates"][1]
        # The 23:50 to 00:10 stretch is the 1st's: a date runs from 05:00 to 05:00, so only the 2nd's work is on the 2nd.
        self.assertEqual((jan2["label"], jan2["days"]), ("2 Jan", [2]))
        lanes = {lane["name"]: lane for lane in jan2["lanes"]}
        self.assertEqual(list(lanes), ["Main session", "Implementer", "Auditors", "Pull request open", "Checks running", "Maintainer merges"])
        pr7 = next(b for b in lanes["Pull request open"]["bars"] if "#7" in b["t"])
        self.assertEqual((round(pr7["x"], 3), round(pr7["w"], 3), pr7["cls"], pr7["days"]), (round(330 / 14.4, 3), round(30 / 14.4, 3), "code", [2]))
        self.assertEqual(pr7["t"], "Pull request #7 · day-02/track-a · open 10:30 to 11:00")
        self.assertEqual(pr7["b"], ["Open for 30 minutes before it merged.", "Its checks were running for 9 minutes: 4 workflow runs, 1 of them failed."])
        # PR 6 opened at 23:00 on the 1st and merged at 02:00 on the 2nd: all of it is the 1st's work, so it is drawn there only.
        pr6 = next((b for b in lane(g["dates"][0], "Pull request open").get("bars", []) if "#6" in b["t"]), {})
        self.assertEqual((pr6.get("from"), pr6.get("to"), pr6.get("cls")), ("23:00", "02:00", "spec"))
        self.assertEqual(pr6.get("b", [""])[0], "Open for 3 h 0 min before it merged.")
        self.assertEqual([(b["from"], b["to"]) for b in lane(g["dates"][0], "Auditors").get("bars", [])], [("23:50", "00:10")])
        self.assertEqual([lane["sub"] for lane in jan2["lanes"]], ["busy 2 h 0 min", "busy 30 minutes", "nothing recorded", "1 pull request, 30 minutes in all",
                                                             "on 1 pull request, running for 9 minutes, 1 with a failure", "1 merge"])
        self.assertEqual([b["cls"] for b in lanes["Checks running"]["bars"]], ["failed"])
        self.assertEqual(jan2["read"]["t"], "2 Jan: 1 pull request merged, half of them open for 30 minutes or less")
        self.assertEqual(jan2["read"]["b"], ["Work of Day 2.", "The main session was busy for 2 h 0 min and the implementer for 30 minutes.",
                                             "The longest wait for a merge: #7 (30 minutes).",
                                             "Times are on the clock of the machine that recorded the sessions (UTC+01:00)."])
        self.assertEqual(jan2["table"]["head"], ["Lane", "What", "From", "To", "Minutes"])
        self.assertIn(["Pull request open", "Pull request #7", "10:30", "11:00", 30], jan2["table"]["rows"])
        self.assertEqual((g["read"], g["table"]), (jan2["read"], jan2["table"]))
        self.assertEqual([x["t"] for x in g["hours"]][:3], ["06:00", "09:00", "12:00"])
        self.assertNotIn("Where a date's time goes, and who waits for whom", [n for n, _ in got["notMeasured"]])

    def test_graph_10_runs_a_date_from_05_00_to_05_00_so_work_after_midnight_stays_on_its_date(self):
        # Local time is +01:00. 23:30 to 01:30 and a merge at 02:00 belong to the first date; 06:00 the next morning to the second.
        s = lambda start, end: {"date": start[:10], "day": 1, "agent": "main", "from": start, "to": end, "replies": 3}
        clock = dict(sessions=[s("2026-01-01T23:30:00+01:00", "2026-01-02T01:30:00+01:00"), s("2026-01-02T06:00:00+01:00", "2026-01-02T06:30:00+01:00")],
                     prs=[dict(number=4, day=1, kind="code", branch="day-01/x", opened="2026-01-01T20:00:00Z", merged="2026-01-02T01:00:00Z", checks=None)])
        g = model(data(clock=clock))["g10"]
        first, second = (g.get("dates", []) + [{}, {}])[:2]
        self.assertEqual(([first.get("date"), second.get("date")], [a["t"] for a in g.get("hours", [])][:2]), (["2026-01-01", "2026-01-02"], ["06:00", "09:00"]))
        main = lambda d: [(b["from"], b["to"]) for x in d.get("lanes", []) if x["name"] == "Main session" for b in x["bars"]]
        self.assertEqual((main(first), main(second)), ([("23:30", "01:30")], [("06:00", "06:30")]))
        merged = [b["t"] for x in first.get("lanes", []) if x["name"] == "Maintainer merges" for b in x["bars"]]
        self.assertEqual(merged, ["Merged pull request #4 · at 02:00"])
        # Each tick sits at its minutes after 05:00 on the axis, which runs from 05:00 to 05:00.
        self.assertEqual([(x["t"], round(x["x"], 2)) for x in g.get("hours", [])],
                         [(t, round(m / 14.4, 2)) for t, m in [("06:00", 60), ("09:00", 240), ("12:00", 420), ("15:00", 600),
                                                              ("18:00", 780), ("21:00", 960), ("00:00", 1140), ("03:00", 1320)]])

    def test_graph_10_draws_a_pull_request_still_open_or_closed_without_merging_and_says_which(self):
        prs = [dict(number=8, day=2, kind="code", branch="day-02/a", opened="2026-01-02T08:00:00Z", merged=None, checks=None),
               dict(number=9, day=2, kind="code", branch="day-02/b", opened="2026-01-02T09:00:00Z", closed="2026-01-02T12:00:00Z", merged=None, checks=None)]
        date = (model(data(clock=dict(sessions=[], prs=prs)))["g10"].get("dates") or [{}])[0]
        pulls = lane(date, "Pull request open")
        self.assertEqual(sorted((b["t"], b["from"], b["to"]) for b in pulls.get("bars", [])),
                         [("Pull request #8 · day-02/a · still open from 08:00", "08:00", "05:00"),
                          ("Pull request #9 · day-02/b · closed without merging 09:00 to 12:00", "09:00", "12:00")])
        self.assertEqual(pulls.get("sub"), "2 pull requests, 24 h 0 min in all, 1 still open, 1 closed without merging")

    def test_graph_10_puts_overlapping_pull_requests_of_one_lane_on_separate_rows(self):
        pr = lambda n, opened, merged: dict(number=n, day=2, kind="code", branch=f"day-02/{n}", opened=opened, merged=merged, checks=None)
        prs = [pr(20, "2026-01-02T08:00:00Z", "2026-01-02T11:00:00Z"), pr(21, "2026-01-02T08:30:00Z", "2026-01-02T09:30:00Z"),
               pr(22, "2026-01-02T12:00:00Z", "2026-01-02T12:30:00Z")]
        date = (model(data(clock=dict(sessions=[], prs=prs)))["g10"].get("dates") or [{}])[0]
        self.assertEqual({b["t"].split(" · ")[0]: b.get("row") for b in lane(date, "Pull request open").get("bars", [])},
                         {"Pull request #20": 0, "Pull request #21": 1, "Pull request #22": 0})

    def test_graph_10_says_which_pull_requests_had_no_check_run_on_the_date(self):
        prs = [dict(number=30, day=2, kind="code", branch="day-02/a", opened="2026-01-02T09:00:00Z", merged="2026-01-02T11:00:00Z",
                    checks=dict(start="2026-01-02T09:31:00Z", end="2026-01-02T09:40:00Z", runs=1, failed=0)),
               dict(number=31, day=2, kind="code", branch="day-02/b", opened="2026-01-02T09:10:00Z", merged="2026-01-02T11:00:00Z", checks=None)]
        date = (model(data(clock=dict(sessions=[], prs=prs)))["g10"].get("dates") or [{}])[0]
        self.assertEqual(lane(date, "Checks running").get("sub"), "on 1 pull request, running for 9 minutes, 0 with a failure; none on #31")

    def test_graph_10_draws_no_driver_or_parked_row_on_a_date_with_nothing_in_them_and_says_so(self):
        clock = dict(sessions=[dict(date="2026-01-02", day=2, agent="main", **{"from": "2026-01-02T10:00:00Z", "to": "2026-01-02T10:30:00Z"}, replies=2)], prs=[])
        g = model(data(clock=clock, driver_runs=dict(steps=[], parks=[an_issue(3, "2026-01-01T10:00:00Z", "2026-01-01T12:00:00Z")])))["g10"]
        busy, quiet = (g.get("dates", []) + [{}, {}])[:2]  # the 1st of January has the park, the 2nd only a session
        self.assertEqual([x.get("name") for x in quiet.get("lanes", [])], ["Main session", "Implementer", "Auditors", "Pull request open", "Checks running", "Maintainer merges"])
        self.assertIn("The driver started no step and nothing was parked on this date.", quiet.get("read", {}).get("b", []))
        self.assertEqual([x.get("name") for x in busy.get("lanes", [])][:2], ["Driver", "Parked for the maintainer"])
        self.assertNotIn("The driver started no step and nothing was parked on this date.", busy.get("read", {}).get("b", []))

    def test_graph_10_draws_what_a_session_waited_on_inside_its_busy_bar(self):
        s = lambda agent, start, end, **more: {"date": start[:10], "day": 2, "agent": agent, "from": start, "to": end, "replies": 5, **more}
        clock = dict(prs=[], sessions=[
            s("main", "2026-01-02T08:00:00+01:00", "2026-01-02T10:00:00+01:00", ran=dict(tests=1800, checks=600, other=60),
              runs=[["2026-01-02T08:10:00+01:00", "2026-01-02T08:40:00+01:00", "tests"], ["2026-01-02T09:00:00+01:00", "2026-01-02T09:10:00+01:00", "checks"]]),
            s("implementer", "2026-01-02T09:00:00+01:00", "2026-01-02T09:30:00+01:00", ran=dict(tests=300),
              runs=[["2026-01-02T09:05:00+01:00", "2026-01-02T09:10:00+01:00", "tests"]])])
        g = model(data(clock=clock))["g10"]
        self.assertEqual(g["runs"], [["tests", "waiting on tests"], ["checks", "waiting on GitHub's checks"], ["other", "waiting on another command"]])
        date = g["dates"][0]
        main = date["lanes"][0]
        # The waits are drawn over the busy bar, which keeps its whole length: busy includes them.
        self.assertEqual([(b["cls"], b["from"], b["to"]) for b in main["bars"]],
                         [("busy", "08:00", "10:00"), ("run tests", "08:10", "08:40"), ("run checks", "09:00", "09:10")])
        self.assertEqual([lane["sub"] for lane in date["lanes"]][:2], ["busy 2 h 0 min, 41 minutes of it waiting on commands", "busy 30 minutes, 5 minutes of it waiting on commands"])
        self.assertEqual(main["bars"][0]["b"], ["5 replies, with no gap longer than 5 minutes. 41 minutes of it waiting on commands it ran: "
                                                "30 minutes on tests, 10 minutes on GitHub's checks and 1 minute on other commands."])
        self.assertEqual(main["bars"][1]["t"], "Main session · waiting on tests 08:10 to 08:40")
        self.assertEqual(date["read"]["b"][1:3], [
            "The main session was busy for 2 h 0 min and the implementer for 30 minutes.",
            "Of that, the sessions waited 46 minutes on commands they had run: 35 minutes on tests, 10 minutes on GitHub's checks and "
            "1 minute on other commands. The wait on GitHub's checks is drawn again under Checks running."])
        self.assertIn(["Main session", "Main session, waiting on tests", "08:10", "08:40", 30], date["table"]["rows"])
        self.assertIn(["Main session", "Main session", "08:00", "10:00", 120], date["table"]["rows"])

    def test_graph_10_keeps_a_wait_on_its_own_date_and_counts_a_minute_two_sessions_share_once(self):
        # A stretch from 04:00 to 06:00 crosses 05:00, where a date ends. Its half hour of waiting on tests, from 04:10 to 04:40,
        # is the first date's, and the hour after 05:00 is the second's, which gets only half of the two minutes of shorter waits.
        # Two main sessions busy from 08:00 to 10:00 and from 09:00 to 11:00 are three hours of the clock, not four: four with the hour after 05:00, not five.
        s = lambda start, end, **more: {"date": start[:10], "day": 2, "agent": "main", "from": start, "to": end, "replies": 5, **more}
        clock = dict(prs=[], sessions=[
            s("2026-01-02T04:00:00+01:00", "2026-01-02T06:00:00+01:00", ran=dict(tests=1800, other=120),
              runs=[["2026-01-02T04:10:00+01:00", "2026-01-02T04:40:00+01:00", "tests"]]),
            s("2026-01-02T08:00:00+01:00", "2026-01-02T10:00:00+01:00"), s("2026-01-02T09:00:00+01:00", "2026-01-02T11:00:00+01:00")])
        jan1, jan2 = model(data(clock=clock))["g10"]["dates"]
        self.assertEqual(jan1["lanes"][0]["sub"], "busy 1 h 0 min, 31 minutes of it waiting on commands")
        self.assertEqual(jan1["read"]["b"][2], "Of that, the sessions waited 31 minutes on commands they had run: 30 minutes on tests and 1 minute on other commands.")
        self.assertEqual(jan2["lanes"][0]["sub"], "busy 4 h 0 min, 1 minute of it waiting on commands")
        self.assertEqual(jan2["read"]["b"][1:3], ["The main session was busy for 4 h 0 min.",
                                                  "Of that, the sessions waited 1 minute on commands they had run: 1 minute on other commands."])
        self.assertEqual(jan2["lanes"][0]["bars"][0]["b"], ["5 replies, with no gap longer than 5 minutes. 1 minute of it waiting on commands it ran: 1 minute on other commands."])

    def test_graph_10_draws_the_checks_while_they_ran_and_not_the_time_between_two_pushes(self):
        # Nine workflow runs over two pushes half an hour apart: seven minutes of running, in two bars, the first with the failure.
        at = lambda hm: f"2026-01-02T{hm}Z"
        checks = dict(start=at("09:01:00"), end=at("09:38:00"), runs=9, failed=1, pushes=2,
                      spans=[[at("09:01:00"), at("09:05:00"), 1], [at("09:35:00"), at("09:38:00"), 0]])
        clock = dict(sessions=[], prs=[dict(number=7, day=2, kind="code", branch="day-02/track-a", opened=at("09:00:00"), merged=at("10:59:40"), checks=checks)])
        lanes = {lane["name"]: lane for lane in model(data(clock=clock))["g10"]["dates"][0]["lanes"]}
        # 119 minutes and 40 seconds are two hours, never "1 h 60 min".
        self.assertEqual(lanes["Pull request open"]["bars"][0]["b"], ["Open for 2 h 0 min before it merged.",
                                                                    "Its checks were running for 7 minutes: 9 workflow runs over 2 pushes, 1 of them failed."])
        self.assertEqual([(b["cls"], b["from"], b["to"]) for b in lanes["Checks running"]["bars"]], [("failed", "09:01", "09:05"), ("ok", "09:35", "09:38")])
        self.assertEqual(lanes["Checks running"]["bars"][1]["b"], ["On this pull request in all: 9 workflow runs over 2 pushes, 1 of them failed."])
        self.assertEqual(lanes["Checks running"]["sub"], "on 1 pull request, running for 7 minutes, 1 with a failure")

    def test_graph_10_does_not_call_cancelled_or_unfinished_runs_passed(self):
        at = lambda hm: f"2026-01-02T{hm}Z"
        checks = dict(start=at("09:01:00"), end=at("09:50:00"), runs=19, failed=0, pushes=3, cancelled=5, unfinished=7,
                      spans=[[at("09:01:00"), at("09:50:00"), 0]])
        clock = dict(sessions=[], prs=[dict(number=7, day=None, kind="other", branch="plan/x", opened=at("09:00:00"), merged=at("09:50:00"), checks=checks)])
        lanes = {lane["name"]: lane for lane in model(data(clock=clock))["g10"]["dates"][0]["lanes"]}
        self.assertEqual(lanes["Checks running"]["bars"][0]["b"],
                         ["On this pull request in all: 19 workflow runs over 3 pushes: 7 passed, 5 cancelled and 7 never finished."])

    def test_graph_10_says_what_the_sessions_are_counted_up_to_and_claims_nothing_after_it(self):
        # The sessions were counted at 12:00 on 2 Jan; GitHub's pull requests go on. A lane empty after the count is not
        # counted yet, and the hours from the last session to a later check are not "nothing ran".
        at = lambda day, hm: f"2026-01-0{day}T{hm}:00Z"
        clock = dict(sessions=[{"date": "2026-01-02", "day": 2, "agent": "main", "from": "2026-01-02T08:00:00+01:00", "to": "2026-01-02T11:00:00+01:00", "replies": 9}],
                     prs=[dict(number=7, day=2, kind="code", branch="day-02/track-a", opened=at(2, "13:00"), merged=at(2, "13:10"),
                               checks=dict(start=at(2, "13:01"), end=at(2, "13:05"), runs=4, failed=0, pushes=1, spans=[[at(2, "13:01"), at(2, "13:05"), 0]])),
                          dict(number=8, day=2, kind="code", branch="day-02/track-b", opened=at(3, "09:00"), merged=at(3, "09:10"), checks=None)])
        jan2, jan3 = model(data(clock=clock, counted=dict(at="2026-01-02T12:00:00+01:00")))["g10"]["dates"]
        self.assertEqual([lane["sub"] for lane in jan2["lanes"]][:3], ["busy 3 h 0 min", "nothing recorded up to 12:00", "nothing recorded up to 12:00"])
        self.assertEqual(jan2["read"]["b"], ["Work of Day 2.", "The main session was busy for 3 h 0 min.",
                                             "The sessions are counted up to 12:00: after that, only GitHub's pull requests and checks are in.",
                                             "The longest wait for a merge: #7 (10 minutes).", "Times are on the clock of the machine that recorded the sessions (UTC+01:00)."])
        self.assertEqual([lane["sub"] for lane in jan3["lanes"]][:3], ["not counted yet"] * 3)
        self.assertEqual(jan3["read"]["b"][1], "The sessions of this date are not counted yet: the count ends at 12:00 on 2 Jan.")
        # With no count on record the page claims no horizon: it says what it has.
        jan2, jan3 = model(data(clock=clock))["g10"]["dates"]
        self.assertEqual(([lane["sub"] for lane in jan3["lanes"]][:3], jan3["read"]["b"][1]), (["nothing recorded"] * 3, "No session was recorded on this date."))
        self.assertIn("Nothing ran from 11:00 to 14:01.", jan2["read"]["b"])

    def test_graphs_6_and_10_give_a_pull_request_the_same_minutes_open(self):
        # Open for 3 minutes 20 seconds. The hours beside it are rounded to 0.06, which is 3.6 minutes: graph 6 said 4.
        clock = dict(sessions=[], prs=[dict(number=1, day=1, kind="code", branch="day-01/track-a", opened="2026-01-01T09:00:00Z", merged="2026-01-01T09:03:20Z", checks=None)])
        got = model(data(rows=[dict(pr=1, kind="code", day=1, own_day=1, gap_full=48.0, title="`code`", date="2026-01-01")],
                         verification=[dict(number=1, hours=0.06, failed=0, failed_in=[])], clock=clock))
        self.assertIn("Open for 3 minutes before it merged.", got["g6"]["merges"][0]["b"][1])
        self.assertEqual(got["g6"]["table"]["rows"][0][5], 3)
        self.assertEqual(got["g10"]["dates"][0]["lanes"][3]["bars"][0]["b"][0], "Open for 3 minutes before it merged.")

    def test_graph_7_reads_a_found_value_as_the_gate_report_does_and_shares_a_gates_dollars_over_the_days_counted(self):
        values = ["The auditor (spec-auditor)", " Seen red ", "break on purpose (D03.2)", "the close", "Track A", "Spec", None, ""]
        # Graph 7's reading of a found: value moved from the page (tagOf) to spec_drift_views.proofreading.
        self.assertEqual([views._tag(v) for v in values], [sd.found_tag(v) for v in values])
        # Day 2 had a pull request merge after the count, so the auditors' dollar is not shared with its catch.
        defect = lambda i, found, cause, made: dict(id=i, found=found, cause=cause, made=made, same_as=None, problem=None)
        pr = lambda n, day, merged: dict(number=n, day=day, kind="code", branch=f"day-0{day}/track-a", opened="2026-01-01T09:00:00Z", merged=merged, checks=None)
        g = model(data(days=[a_day(1, defects=[defect("D1.1", "The auditor (spec-auditor)", "Spec", "Day 01")]),
                             a_day(2, "active", defects=[defect("D2.1", "auditor", "spec", "Day 02")])],
                       gate_report=dict(gates=[dict(gate="auditors", found="auditor", defects=2, runs=2, cost=1.0)]),
                       clock=dict(sessions=[], prs=[pr(1, 1, "2026-01-01T10:00:00Z"), pr(2, 2, "2026-01-03T10:00:00Z")]),
                       counted=dict(at="2026-01-02T12:00:00+01:00")))["g7"]
        self.assertEqual([[len(c) for c in r["cells"]] for r in g["rows"]], [[1] + [0] * 13, [1] + [0] * 13])
        self.assertEqual(g["rows"][0]["dots"][0]["cause"], "spec")
        self.assertEqual(g["read"]["b"], ["2 were in a spec. 0 escaped from an earlier Day and 0 came back. Each catch cost about $1.00 at the auditors, "
                                          "over the catches of the Days in the count: Day 2 had a pull request merge after it. "
                                          "The gates' runs and dollars are counted up to 12:00 on 2 Jan."])

    def test_graph_7_puts_a_rehearsal_at_the_close_not_after_the_merge(self):
        defect = dict(id="D12.1", found="rehearsal", cause="process", made="Day 12", same_as=None, problem=None)
        g = model(data(days=[a_day(12, defects=[defect])]))["g7"]
        self.assertEqual([len(c) for c in g["rows"][0]["cells"]], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0])
        gates = {n: x for s in g["pipe"]["stages"] for x in s["gates"] for n in x["names"]}
        self.assertEqual([o["id"] for o in gates["close-evidence --rehearse"]["dots"]], ["D12.1"])
        self.assertEqual(gates["Evidence replay"]["dots"], [])
        self.assertEqual([(p["name"], p["n"]) for p in g["pipe"]["phases"]],
                         [("Before any code", 0), ("While writing", 0), ("At the close", 1), ("After the merge", 0)])

    def test_graph_7_gives_a_spec_change_pr_the_dashboard_and_a_day_review_their_own_trays(self):
        defect = lambda i, found: dict(id=i, found=found, cause="process", made="Day 02", same_as=None, problem=None)
        g = model(data(days=[a_day(2, defects=[defect("D2.1", "spec-change PR"), defect("D2.2", "dashboard"), defect("D2.3", "Day 02 review"),
                                               defect("D2.4", "review"), defect("D2.5", "evidence replay")])]))["g7"]
        gates = {n: x for s in g["pipe"]["stages"] for x in s["gates"] for n in x["names"]}
        self.assertEqual([[o["id"] for o in gates[n]["dots"]] for n in ("Spec-change PR", "Diff review", "Evidence replay", "Dashboard", "Day NN review")],
                         [["D2.1"], ["D2.4"], ["D2.5"], ["D2.2"], ["D2.3"]])
        self.assertEqual((gates["Noticed in the work"]["dots"], gates["Noticed in the work"]["by"]), ([], ""))
        self.assertEqual([(p["name"], p["n"]) for p in g["pipe"]["phases"]],
                         [("Before any code", 1), ("While writing", 1), ("At the close", 0), ("After the merge", 3)])

    def test_graph_10_without_any_time_recorded_says_so_under_not_measured(self):
        got = model(data())
        self.assertIn("sessions.json", got["g10"]["empty"])
        self.assertEqual(got["g10"]["dates"], [])
        self.assertEqual(got["notMeasured"][-1][0], "Where a date's time goes, and who waits for whom")
        self.assertEqual(got["notMeasured"][-1][1], got["g10"]["empty"])

    def test_one_graph_that_cannot_read_its_data_leaves_the_others_drawn(self):
        got = model(data(criteria_index=[None]))
        self.assertEqual(got["promises"], {"counts": []})  # the promises could not be read, and count nothing
        self.assertEqual([g for g in ("g1", "g6", "g7", "g2", "g10", "quality") if "error" in (got[g] or {})], [])

    def test_data_with_nothing_in_it_still_gives_every_graph_something_to_say(self):
        got = model({})
        self.assertEqual({g: got[g].get("error") for g in ("g6", "g7", "g2", "g10")}, dict.fromkeys(("g6", "g7", "g2", "g10")))
        self.assertEqual([got[g]["read"]["t"] for g in ("g6", "g7", "g2")], [
            "No gap is measured yet", "No defect is recorded yet", "No yardstick is counted yet"])

    def test_a_run_log_not_counted_is_said_under_not_measured(self):
        why = dict(model(data()).get("notMeasured", [])).get("Whether it runs without a person", "")
        self.assertIn("`driver-runs.json` on the dashboard-data branch", why)

    def test_a_driver_that_started_no_step_is_counted_and_not_under_not_measured(self):
        got = model(data(driver_runs=dict(source="run log", counted=None, steps=[], parks=[])))
        self.assertNotIn("Whether it runs without a person", [n for n, _ in got.get("notMeasured", [])])

    def test_graph_10_draws_the_driver_and_its_parks_on_the_sessions_clock(self):
        # The session is stamped +01:00 and the driver's times are UTC: 09:30Z is 10:30 on the clock. The open park runs to
        # the driver's count, and the driver's lanes are not busy time.
        clock = dict(prs=[], sessions=[{"date": "2026-01-02", "day": 2, "agent": "main", "from": "2026-01-02T08:00:00+01:00",
                                        "to": "2026-01-02T11:00:00+01:00", "replies": 3}])
        step_c = run_step("C", 2, "parked", parks=[park(21, "maintainer")])
        step_c["sessions"] = [dict(session="s1", start="2026-01-02T09:30:00Z", end="2026-01-02T09:45:00Z", cost=0.5, denials=0, fixes=0, crashed=False),
                              dict(session="s2", start="2026-01-02T10:00:00Z", end=None, cost=0.1, denials=0, fixes=0, crashed=True)]
        step_m = run_step("M", 2, "merged")
        step_m.update(pr=7, merged="2026-01-02T10:20:00Z")
        driver = dict(source="run log", counted="2026-01-02T13:00:00Z", steps=[step_c, step_m],
                      parks=[an_issue(21, "2026-01-02T09:00:00Z", "2026-01-02T10:10:00Z"), an_issue(22, "2026-01-02T12:00:00Z")])
        got = model(data(clock=clock, driver_runs=driver)).get("g10", {})
        dates = got.get("dates", [])
        self.assertEqual(len(dates), 1)
        self.assertEqual([lane.get("name") for lane in dates[0].get("lanes", [])][:2], ["Driver", "Parked for the maintainer"])
        driver_lane, parked = dates[0]["lanes"][0], dates[0]["lanes"][1]
        self.assertEqual(sorted((b.get("cls"), b.get("from")) for b in driver_lane.get("bars", [])),
                         [("act", "10:30"), ("act", "11:00"), ("act", "11:20"), ("crash", "11:00")])
        self.assertEqual(sorted(b.get("t") for b in driver_lane.get("bars", [])), sorted([
            "The driver started a session · 10:30", "The driver started a session · 11:00", "The driver saw pull request #7 merged · 11:20",
            "A session crashed · started 11:00"]))
        self.assertEqual(driver_lane.get("sub"), "3 acts, 1 crashed session")
        self.assertEqual([(b.get("cls"), b.get("t"), b.get("from"), b.get("to"), b.get("days")) for b in parked.get("bars", [])],
                         [("park", "Parked · 10:00 to 11:10", "10:00", "11:10", [2]), ("park", "Parked · 13:00 to 14:00", "13:00", "14:00", [])])
        self.assertEqual([b.get("b") for b in parked.get("bars", [])], [["Waited 1 h 10 min: Park 21"], ["Still waiting at the count: Park 22"]])
        self.assertEqual(parked.get("sub"), "2 parks, 2 h 10 min in all")
        self.assertIn("The driver started 2 sessions and waited 2 h 10 min on 2 parks.", dates[0].get("read", {}).get("b", []))
        self.assertEqual(got.get("driver"), True)
        # Without steps the lanes are the session lanes, as they were before the driver's data was drawn.
        plain = model(data(clock=clock, driver_runs=dict(source="run log", counted=None, steps=None, parks=None))).get("g10", {})
        plain_dates = plain.get("dates", [])
        self.assertEqual(len(plain_dates), 1)
        self.assertEqual([lane.get("name") for lane in plain_dates[0].get("lanes", [])],
                         ["Main session", "Implementer", "Auditors", "Pull request open", "Checks running", "Maintainer merges"])
        self.assertEqual(plain.get("driver"), False)

    def test_graph_2_counts_the_parks_row_from_the_driver_steps_where_the_notebook_has_no_figure(self):
        steps = [run_step("A", 1, "merged"), run_step("B", 2, "parked", parks=[park(21, "maintainer"), park(22, "fault")]),
                 run_step("C", 2, "merged")]
        yardsticks = dict(days=[1, 2], problems=[], rows=[dict(key="parks", name="Times it stopped", unit="", decimals=0, baseline=None,
                          values=[dict(day=1, value=None, text="none yet"), dict(day=2, value=5, text="5 in the notebook")])])
        g = model(data(yardsticks=yardsticks, driver_runs=dict(source="run log", counted=None, steps=steps, parks=[]))).get("g2", {})
        row = next((r for r in g.get("rows", []) if r.get("key") == "parks"), {})
        self.assertEqual([(c.get("text"), c.get("b")) for c in row.get("cells", [])[:2]],
                         [("0", ["0 parks, counted from the driver's run log; the lab notebook has no figure for this Day yet."]),
                          ("5", ["5 in the notebook"])])
        self.assertEqual((row.get("avg"), [w.get("name") for w in g.get("waiting", [])]), ([], []))

    # The quality score, as dashboard/build/pipeline/counts/spec_drift_score.py writes it: the page rounds it and links each part.
    PART = lambda key, pct, counts: dict(key=key, name=key.title(), graph="g4", pct=pct, counts=counts)  # noqa: E731
    SCORE = dict(all=dict(score=89.8, low="proof", parts=[
        PART("plan", 92.5, [dict(name="Named", n=9, m=10, pct=90.0, note="")]),
        PART("proof", 74.0, [dict(name="Seen", n=74, m=100, pct=74.0, note=""), dict(name="Cost", n=None, m=None, pct=74.0, note="2 against 1")])]),
        days={"1": dict(score=91.6, low="plan", parts=[PART("plan", 91.6, [])])},
        abilities={"a": dict(score=81.4, low="proof", parts=[PART("plan", 90.0, []), PART("proof", 72.3, [])]), "b": None})

    def test_the_quality_score_is_rounded_and_counted_for_the_whole_each_day_and_each_ability(self):
        q = model(data(score=self.SCORE)).get("quality") or {}
        whole = q.get("all") or {}
        self.assertEqual((whole.get("label"), whole.get("n")), ("the finished Days", 90))
        self.assertEqual([(p["key"], p["n"], p["low"], p["graph"]) for p in whole.get("parts", [])],
                         [("plan", 93, False, "g4"), ("proof", 74, True, "g4")])
        self.assertEqual(whole.get("rows"), [["Plan", "Named", "9 of 10", 90], ["Proof", "Seen", "74 of 100", 74], ["Proof", "Cost", "2 against 1", 74]])
        self.assertEqual(((q.get("days") or {}).get("1") or {}).get("label"), "Day 1")
        self.assertEqual(q.get("abilities"), {"a": dict(n=81, parts="plan 90 · proof 72")})
        self.assertIsNone(model(data()).get("quality"))

    # Graph 12: Days 1 and 2 closed, Day 3 in progress; the plan rewritten after Day 1.
    PLAN = dict(reference="x", quotes=5, unlined=["C3.2"], rewrites=[dict(pr=4, after_day=1)], commitments=[
        dict(id="P01", short="One", section="A", owner_day=1, rule=False, change=None, text="One thing."),
        dict(id="P02", short="Two", section="A", owner_day=2, rule=False, change="changed", text="Two things."),
        dict(id="P03", short="People", section="B", owner_day=None, rule=True, change=None, text="A rule."),
        dict(id="P04", short="Later", section="B", owner_day=3, rule=False, change=None, text="Not yet."),
        dict(id="N01", short="Added", section="B", owner_day=2, rule=False, change=None, text="Added.")],
        links={"C1.1": ["P01"], "C1.2": ["P01", "N01"], "C2.1": ["N01"], "C2.2": [], "C2.3": [], "C3.1": ["P01"]})
    CRIT = [promise("C1.1"), promise("C1.2"), promise("C2.1"), promise("C2.2"), promise("C2.3", tag="hold"), promise("C3.1"), promise("C3.2")]

    def test_graph_12_puts_each_commitment_and_each_day_where_its_plan_lines_say(self):
        g = model(data(plan=self.PLAN, criteria_index=self.CRIT)).get("g12", {})
        stripes = {c["key"]: (c["arm"], c["n"], c["shade"], c["due"], c["rule"]) for c in g.get("all", []) if c["arm"] != "o"}
        self.assertEqual(stripes, {"P01": ("p", 3, 2, False, False), "P02": ("p", 0, 0, True, False), "P03": ("p", 0, 0, False, True),
                                   "P04": ("p", 0, 0, False, False), "N01": ("n", 2, 2, False, False)})
        # A criterion naming nothing has its own column: new work (amber) or a safety check (grey), by its tag.
        self.assertEqual([(c["key"], c["kind"]) for c in g.get("all", []) if c["arm"] == "o"], [("C2.2", "unplanned"), ("C2.3", "guard")])
        self.assertEqual([(r["day"], r["n"], r["counts"], r["rewrite"]) for r in g.get("rows", [])],
                         [(1, 2, dict(first=2, added=0, unplanned=0, guard=0), True),
                          (2, 3, dict(first=0, added=1, unplanned=1, guard=1), False),
                          (3, 1, dict(first=1, added=0, unplanned=0, guard=0), False)])
        self.assertEqual({f["key"]: f["n"] for f in g.get("filters", [])}, dict(due=1, none=2, single=0, changed=1))
        self.assertEqual([s["label"] for s in g.get("sections", [])], ["A", "B"])
        self.assertEqual(g.get("read", {}).get("t"), "1 of 4 commitments of the approved plan and 1 of 1 added later are named by a criterion")
        self.assertIn("1 criterion has no Plan: line yet and is not drawn: C3.2.", g["read"]["b"])
        self.assertEqual(g["ladder"]["rows"][0]["cells"], [2, 0, 1])

    def test_graph_12_hands_its_drawings_each_quote_note_rewrite_and_why_unnamed(self):
        plan = dict(self.PLAN, said={"C1.2": ["one quote", "an added quote"]},
                    commitments=[dict(c, note="Now two.") if c["id"] == "P02" else c for c in self.PLAN["commitments"]])
        ch = model(data(plan=plan, criteria_index=self.CRIT)).get("g12", {}).get("chart", {})
        c12 = next((c for c in ch.get("C", []) if c["id"] == "C1.2"), {})
        self.assertEqual((c12.get("kind"), c12.get("links")), ("ref", [dict(p="P01", quote="one quote"), dict(p="N01", quote="an added quote")]))
        self.assertEqual([(c["id"], c["kind"]) for c in ch.get("C", []) if not c["links"]], [("C2.2", "unplanned"), ("C2.3", "guard")])
        self.assertEqual([(p["id"], p["status"], p["note"]) for p in ch.get("ref", [])][:2], [("P01", "kept", ""), ("P02", "changed", "Now two.")])
        self.assertEqual([p["id"] for p in ch.get("added", [])], ["N01"])
        # The rewrite after Day 1 sits above the row of Day 2, the second row.
        self.assertEqual(ch.get("rw"), [1])
        self.assertEqual(ch.get("un"), {"P02": dict(kind="due", when="Day 2"), "P03": dict(kind="standing", when=""), "P04": dict(kind="later", when="Day 3")})

    def test_graph_12_gives_the_added_commitments_their_section_labels(self):
        g = model(data(plan=self.PLAN, criteria_index=self.CRIT))["g12"]
        self.assertEqual([(s.get("label"), s.get("from"), s.get("to")) for s in g.get("added_sections", [])], [("B", 4, 4)])

    def test_graph_12_marks_a_commitment_owned_by_a_later_day_as_later_and_one_no_day_owns_as_neither(self):
        # P04 is owned by Day 3, after the last closed Day (2), and no criterion names it; P05 has no owner Day.
        plan = dict(self.PLAN, commitments=self.PLAN["commitments"] + [dict(id="P05", short="Owned", section="B", owner_day=None, rule=False, change=None, text="Unowned.")])
        un = model(data(plan=plan, criteria_index=self.CRIT))["g12"]["chart"]["un"]
        self.assertEqual((un.get("P04"), "P05" in un), (dict(kind="later", when="Day 3"), False))

    def test_graph_12_without_a_promise_file_says_so_under_not_measured(self):
        got = model(data(criteria_index=self.CRIT))
        self.assertIn(["Whether the specs follow the plan", got["g12"].get("empty")], got.get("notMeasured", []))
        self.assertIsNotNone(got["g12"].get("empty"))

    # Five yardsticks as the gel holds them: four judged (lower is better), two of them worse than their own average.
    GEL = dict(days=[14, 15, 16], judged=4, panels=[
        dict(key="cost", name="Cost of each merged pull request, main sessions", unit="$", decimals=2, lower_better=True, kit=1.86,
             average=2.67, last=dict(day=16, value=10.77), verdict="worse"),
        dict(key="replies", name="Replies for each merged pull request, main sessions", unit="", decimals=1, lower_better=True, kit=None,
             average=36.8, last=dict(day=16, value=45.5), verdict="worse"),
        dict(key="parks", name="Times the driver stopped for a person", unit="", decimals=0, lower_better=True, kit=None,
             average=4, last=dict(day=16, value=2), verdict="better"),
        dict(key="refusals", name="Calls the hooks refused", unit="", decimals=0, lower_better=False, kit=None,
             average=14.6, last=dict(day=16, value=18), verdict="flat"),
        dict(key="escapes", name="Defects that escaped from an earlier Day", unit="", decimals=0, lower_better=True, kit=None,
             average=1.2, last=None, verdict="flat")])

    def test_the_yardstick_row_names_each_one_worse_than_its_own_average(self):
        G = self.GEL
        got = model(data(gel=G))
        # the key first, so that its absence fails short
        self.assertEqual(sorted(set(got) & {"yardsticks"}), ["yardsticks"])
        Y = got["yardsticks"] or {}
        self.assertEqual((Y.get("day"), Y.get("judged"), G["judged"]), (16, 4, 4))
        self.assertEqual(Y.get("worse"), ["Cost of each merged pull request", "Replies for each merged pull request"])
        self.assertEqual(Y.get("lead"), "on Day 16, the last Day counted: 2 of 4 judged are worse than their own average so far")
        # each chip's judgement first, so that a wrong one fails short; then every field
        self.assertEqual([c.get("cls") for c in Y.get("chips") or []], ["bad", "bad", "", "none", ""])
        self.assertEqual(Y.get("chips"), [
            dict(key="cost", name="Cost of each merged pull request", value="$10.77", word="worse than its average $2.67", cls="bad",
                 title="Cost of each merged pull request, main sessions. The kit's figure: $1.86"),
            dict(key="replies", name="Replies for each merged pull request", value="45.5", word="worse than its average 36.8", cls="bad",
                 title="Replies for each merged pull request, main sessions"),
            dict(key="parks", name="Times the driver stopped for a person", value="2", word="better than its average 4", cls="",
                 title="Times the driver stopped for a person"),
            dict(key="refusals", name="Calls the hooks refused", value="18", word="not judged", cls="none", title="Calls the hooks refused"),
            dict(key="escapes", name="Defects that escaped from an earlier Day", value="–", word="level with its average", cls="",
                 title="Defects that escaped from an earlier Day")])
        # one worse, then none
        better = lambda keys: dict(G, panels=[dict(p, verdict="better") if p["key"] in keys else p for p in G["panels"]])  # noqa: E731
        leads = [(model(data(gel=better(keys)))["yardsticks"] or {}).get("lead") for keys in (("replies",), ("cost", "replies"))]
        self.assertEqual(leads, ["on Day 16, the last Day counted: 1 of 4 judged is worse than its own average so far",
                                 "on Day 16, the last Day counted: none of the 4 judged is worse than its own average so far"])
        # and no row without the gel
        none = model(data())
        self.assertEqual(sorted(set(none) & {"yardsticks"}), ["yardsticks"])
        self.assertIsNone(none["yardsticks"])

    def test_a_closed_line_carries_the_counts_of_what_it_holds(self):
        cases = [
            [dict(kind="list", heads=["  What   the picture\n shows ", "x" * 90]), dict(kind="notes", heads=["Broken since Day 3"]),
             dict(kind="table", title="Exact numbers · 12 rows: by Day", rows=12), dict(kind="table", title="How to read it", rows=0),
             dict(kind="old"), dict(kind="svg", heads=["not read"])],
            [dict(kind="table", title=f"T{n}", rows=0) for n in range(1, 10)],
        ]
        out = node(UNDER_LINE, cases)
        self.assertIsNotNone(out, "the page's script has no underLine")
        want = [["What the picture shows", "x" * 71 + "…", "Broken since Day 3", "Exact numbers (12 rows)", "How to read it", "As it was"],
                [f"T{n}" for n in range(1, 7)] + ["and 3 more"]]
        self.assertEqual([sum(s not in got for s in w) for got, w in zip(out, want)], [0] * len(want))
        self.assertEqual(out, want)

    def test_a_closed_line_keeps_each_lists_count_and_the_old_graph_last(self):
        long = "A name for a list that runs on and on, well past the cut of the line, and further"
        cases = [
            [dict(kind="list", heads=["Stops grouped by suspect window · 13 groups, first seen at 11 merges", f"{long} · 2", "Doubtful citations · 5 groups"]),
             dict(kind="table", title="Where it stopped: by Day", rows=0), dict(kind="table", title="  ", rows=3)],
            [dict(kind="list", heads=[f"h{n}" for n in range(1, 11)]), dict(kind="old")],
            # graph 6's two headings that differ only at their end stay apart
            [dict(kind="list", heads=[f"{h} · {n}" for h, n in zip(("Not holding when last run, since replaced by one not shown to hold", "Not holding when last run, since replaced by one that holds"), (0, 5))])],
        ]
        out = node(UNDER_LINE, cases)
        self.assertIsNotNone(out, "the page's script has no underLine")
        want = [["Stops grouped by suspect window · 13 groups", f"{long[:71]}… · 2", "Doubtful citations · 5 groups", "Where it stopped"],
                [f"h{n}" for n in range(1, 7)] + ["and 4 more", "As it was"],
                [f"{h} · {n}" for h, n in zip(("Not holding when last run, since replaced by one not shown to hold", "Not holding when last run, since replaced by one that holds"), (0, 5))]]
        # how many strings of each line are missing first, so that a failure stays short; then all of them, in order
        self.assertEqual([sum(s not in got for s in w) for got, w in zip(out, want)], [0] * len(want))
        self.assertEqual(out, want)

    def test_a_fold_is_read_as_its_lists_notes_tables_and_old_graph(self):
        el = lambda tag, *kids, cls=(), text="", post="": dict(tag=tag, cls=list(cls), kids=list(kids), text=text, post=post)  # noqa: E731
        fold = el("details",
                  el("summary", el("b", text="Under the picture")),
                  el("div", el("h3", text="Broken · 2"), el("p", text="not a head"), el("h4", text="Older"), cls=["find"]),
                  el("div", el("p", el("b", text="Doubtful citations"), post=" 5 groups, first seen at Day 3"), el("p", text="no lead"), cls=["notes"]),
                  el("details", el("summary", text="Exact numbers"),
                     el("table", el("tr", el("th", text="Day")), el("tr", el("td", text="1")), el("tr", el("td", text="2"))), cls=["exact"]),
                  el("div", el("details", el("summary", text="Graph 1 as it was")), cls=["mock-fold"]),
                  cls=["under"])
        out = node(FOLD_ITEMS, fold)
        self.assertIsNotNone(out, "the page's script has no foldItems")
        # the kinds and row counts first, so that a wrong count fails short
        self.assertEqual([(it.get("kind"), it.get("rows")) for it in out], [("list", None), ("notes", None), ("table", 2), ("old", None)])
        self.assertEqual(out, [dict(kind="list", heads=["Broken · 2", "Older"]), dict(kind="notes", heads=["Doubtful citations 5 groups"]),
                               dict(kind="table", title="Exact numbers", rows=2), dict(kind="old")])

    def test_a_link_opens_the_page_that_holds_its_target(self):
        back = ["a-b", "gel"]
        hashes = ["back", "front", "gel", "rdg", "", "a%2Db", "#gel", "a%"]
        self.assertEqual(node(VIEW_FOR, [[x, back] for x in hashes]), ["back", "front", "back", "front", None, "back", "back", "front"])


@unittest.skipUnless(shutil.which("node"), "needs node to boot the page")
class BootTest(unittest.TestCase):
    def test_the_page_draws_without_an_error_on_data_with_every_graph_in_it(self):
        out = boot(data(**PROMISES, user_stories=dict(ABILITIES, stories=[dict(number=1, day=1, ability="a", title="t")]),
                        rows=[dict(pr=1, kind="code", day=1, own_day=1, gap_full=40.0, title="t", date="2026-01-01", work=dict(prod=3))],
                        tokens=[dict(date="2026-01-01", agent="main", cost=1.0, replies=1, cut=0)],
                        yardsticks=dict(days=[1], problems=[], rows=[dict(key="cost", name="Cost", unit="$", decimals=2, baseline=1.0,
                                                                         values=[dict(day=1, value=2.0, text="t")])])))
        self.assertEqual((out["error"], out["logged"]), (None, []))
        self.assertEqual(out["eyebrow"], "toy · read from git and GitHub on 3 Jan 2026 at 09:30 · commit abcdef1")
        self.assertTrue(out["banner"]["hidden"])

    def test_the_yardstick_row_shows_on_a_day_nothing_needs_attention(self):
        # no needs_attention: the section shows for the row alone, its folded list stays hidden
        out = boot(data(gel=ModelTest.GEL))
        self.assertEqual((out["error"], out["attention"]["hidden"], out["attentionAll"] and out["attentionAll"]["hidden"], out["sticks"] and out["sticks"]["hidden"]),
                         (None, False, True, False))

    def test_the_page_names_no_repository_of_its_own(self):
        # a link to the repository is made from the data's meta.repo_url, so the page built from demo data names none
        found = sorted({m for text in (read("index.html"), page_script(), page_style())
                        for m in re.findall(r"github\.com/[\w.-]+/[\w.-]+", text)})
        self.assertEqual(found, [])

    def test_the_quality_score_shows_under_the_now_line_only_when_the_data_has_one(self):
        self.assertEqual(boot(data())["quality"]["hidden"], True)
        out = boot(data(score=ModelTest.SCORE))
        self.assertEqual((out["error"], out["logged"], out["quality"]["hidden"]), (None, [], False))

    def test_the_line_under_the_whole_score_says_the_days_own_scores_average_apart(self):
        # the whole is counted over all the finished Days at once; the Days' own scores have their own mean
        out = node(BOOT_PRESS, data(score=dict(ModelTest.SCORE, days_mean=88)))
        self.assertEqual((out["error"], out["pressed"], len(out["qof"])), (None, None, 2))
        whole = "quality of the finished Days, out of 100, counted over all of them at once; the Days' own scores average 88"
        self.assertEqual((out["qof"][0][-30:], out["qof"][0] == whole), (whole[-30:], True))
        # a chosen Day's line, and the whole's when the data has no mean, read as they did
        self.assertEqual(out["qof"][1], "quality of Day 1, out of 100")
        bare = node(BOOT_PRESS, data(score=ModelTest.SCORE))
        self.assertEqual(bare["qof"][:1], ["quality of the finished Days, out of 100"])

    def test_the_now_line_gives_way_to_the_ring_only_when_the_ring_is_drawn(self):
        # The ring's middle says the next step, so the plain Now line hides under it. With no ring (no phase rows in the
        # data, or the plan's rows with no ring counted from them) the Now line is all the page says of where the work is.
        rows = [dict(phase=0, days=[1, 2, 3], stop=None, lifted=False, from_day=None, cut=False)]
        hidden = lambda out: (out["error"], out["now"]["hidden"], out["whr"]["hidden"])  # noqa: E731
        self.assertEqual(hidden(boot(demo_data())), (None, True, False))
        self.assertEqual(hidden(boot(data())), (None, False, True))
        self.assertEqual(hidden(boot(data(meta=dict(where=dict(rows=rows, names={}))))), (None, False, True))

    def test_the_data_branch_or_a_file_on_it_missing_is_said_on_the_page(self):
        names = ["token-usage.json", "refusals.json", "gates.json", "sessions.json", "counted.json", "driver-runs.json",
                 "replay-history.json"]
        source = lambda commit, absent: dict(branch="dashboard-data", commit=commit, at=None, absent=absent)  # noqa: E731
        whole = boot(data(data=source("abc", [])))
        self.assertEqual((whole["error"], whole["missing"]["hidden"]), (None, True))
        gone = boot(data(data=source(None, names)))
        self.assertFalse(gone["missing"]["hidden"])
        self.assertEqual(gone["missing"]["text"], "The dashboard-data branch is missing, so this page leaves out the dollars, the hooks' refusals, the gates' "
                         "runs and cost, the sessions' times, when the sessions were last counted, the driver's steps and the "
                         "re-checks of finished promises. The error-correction stream is not drawn. The energy budget is not drawn.")
        one = boot(data(data=source("abc", ["replay-history.json"])))
        self.assertEqual(one["missing"]["text"], "The dashboard-data branch has no replay-history.json, so this page leaves out "
                         "the re-checks of finished promises.")
        self.assertTrue(boot(data())["missing"]["hidden"])  # example data, or a page built before the branch: no claim

    def test_needs_attention_is_drawn_with_the_rule_and_hidden_without_it(self):
        self.assertEqual(boot(data())["attention"]["hidden"], True)
        out = boot(data(needs_attention=NEEDS))
        self.assertEqual((out["error"], out["logged"], out["attention"]["hidden"]), (None, [], False))
        # a graph with something open shows its chips beside its title; one with nothing open shows none
        self.assertEqual((out["chips"]["prt"]["hidden"], out["chips"]["g12"]["hidden"]), (False, True))
        whole = boot(demo_data())
        self.assertEqual((whole["error"], whole["logged"], whole["attention"]["hidden"]), (None, [], False))

    def test_the_page_draws_without_an_error_on_data_with_nothing_in_it(self):
        out = boot({})
        self.assertEqual((out["error"], out["logged"]), (None, []))

    def test_a_graph_that_cannot_be_drawn_is_logged_and_does_not_stop_the_page(self):
        out = boot(data(plan=dict(commitments=[None])))
        self.assertIsNone(out["error"])
        # Graph 12 reads the plan's commitments, so it says it could not be drawn; every other graph drew.
        self.assertEqual([line.split(":")[0] for line in out["logged"]], ["g12"])

    def test_the_page_draws_the_driver_runs_without_an_error(self):
        clock = dict(prs=[], sessions=[{"date": "2026-01-02", "day": 2, "agent": "main", "from": "2026-01-02T08:00:00+01:00",
                                        "to": "2026-01-02T11:00:00+01:00", "replies": 3}])
        steps = [run_step("C", 2, "parked", crashes=1, parks=[park(21, "maintainer")]), run_step("D", 2, "fixed", fixes=1)]
        out = boot(data(clock=clock, driver_runs=dict(source="run log", counted="2026-01-02T13:00:00Z", steps=steps,
                                                       parks=[an_issue(21, "2026-01-02T09:00:00Z")])))
        self.assertEqual((out["error"], out["logged"]), (None, []))


if __name__ == "__main__":
    unittest.main()
