"""The merge graph (the merges against the criteria they give evidence to), and the page's data for the newer views, which reads its fixture. Needs node."""

import json
import re
import shutil
import subprocess
import unittest

from dashboard.tests.dashboard_views_common import (
    DRAWN,
    MRG,
    PLAN_LONG,
    PLANBAR,
    SEC_GAP,
    closer_than,
    cut,
    demo_data,
    load,
    path_points,
    plan_bar_data,
    slanted_corners,
)


@unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
def merge_row(i, pr, kind, prod=0, branch="", day=1):
    return {
        "i": i,
        "pr": pr,
        "kind": kind,
        "branch": branch,
        "day": day,
        "title": f"PR {pr}",
        "date": "2026-11-01",
        "work": {"spec": 0, "context": 0, "prod": prod, "test": 1, "tooling": 0},
    }


def merge_crit(cid, day, prs, replaced_by=(), ticked=True):
    return {
        "id": cid,
        "day": day,
        "tag": "new",
        "prs": list(prs),
        "tests": ["T.test_a"],
        "replaced_by": list(replaced_by),
        "claim": cid,
        "ticked": ticked,
    }


def merge_cell(cid, n, state, checks=None):
    return {
        "criterion": cid,
        "day": "01",
        "n": n,
        "state": state,
        "checks": checks or [{"check": "tests", "state": state, "platform": "linux"}],
    }


class MergeGraphTest(unittest.TestCase):
    """merge_graph(): the merges against the criteria they give evidence to, as the merge graph draws them."""

    def views(self):
        return load("spec_drift_views", "spec_drift_views.py")

    def test_the_merges_no_criterion_cites_are_one_list_the_graph_and_the_gene_read(self):
        g = self.views().merge_graph(demo_data.demo())
        self.assertEqual(
            [u["pr"] for u in g["uncited"]], [m["pr"] for m in g["merges"] if m["loose"]]
        )
        self.assertEqual([(u["pr"], u["prod"]) for u in g["uncited"]], [(119, 6)])
        self.assertEqual(g["all"]["loose"], [119])

    def test_a_merge_no_criterion_cites_is_loose_only_when_it_is_code_or_other_and_changed_product_code(
        self,
    ):
        rows = [
            dict(merge_row(0, None, "origin"), day=0),
            merge_row(
                1, 1, "spec", prod=2, branch="day-02/spec-preflight"
            ),  # a root config file counted as prod
            merge_row(2, 2, "close", prod=5, branch="day-01/close-the-day"),
            merge_row(
                3, 3, "code", prod=10, branch="change/switch-log"
            ),  # a short spec's criteria cite it
            merge_row(4, 4, "code", prod=20, branch="day-01/track-a"),  # cited
            merge_row(5, 5, "code", prod=7, branch="tooling/x"),
            merge_row(6, 6, "other", prod=3, branch="dashboard/y"),
            merge_row(7, 7, "other", prod=0, branch="docs/z"),
        ]
        d = {
            "rows": rows,
            "criteria_index": [merge_crit("C1.1", 1, [4])],
            "days": [{"day": 1, "title": "One", "status": "done"}],
            "replay": {},
            "order": [1],
            "now": {},
        }
        self.views().criterion_states(d["criteria_index"], d["days"], d["replay"])
        g = self.views().merge_graph(d)
        self.assertEqual([m["pr"] for m in g["merges"] if m["loose"]], [5, 6])
        self.assertEqual([m["pr"] for m in g["merges"]], [4, 5, 6])
        self.assertEqual(g["skipped"], {"spec": 1, "close": 1, "code": 1, "other": 1})
        self.assertEqual(g["skipped_total"], 4)
        self.assertEqual(
            [(f["n"], f["kind"], f.get("pr")) for f in g["finds"]],
            [(1, "loose", 5), (2, "loose", 6)],
        )

    def fixture(self, index=None):
        # Row i and the replay's n differ on purpose: a cell's n is the replay's, an event's n is the row's.
        rows = [
            merge_row(i, 10 + i, "code", prod=p, branch=f"day-01/track-{i}")
            for i, p in ((1, 5), (2, 4), (3, 0), (4, 0), (5, 0), (6, 0))
        ]
        index = index or [merge_crit("C1.1", 1, [11]), merge_crit("C1.2", 1, [12])]
        replay = {
            "merges": [
                {"n": 100 + i, "pr": 10 + i, "sample": "all" if i in (1, 4) else "day"}
                for i in range(1, 7)
            ],
            "cells": [
                merge_cell("C1.1", 101, "holds"),
                merge_cell(
                    "C1.1",
                    104,
                    "code broken",
                    [
                        {"check": "a", "state": "holds", "platform": "linux"},
                        {
                            "check": "b",
                            "state": "code broken",
                            "detail": "FAILED",
                            "platform": "linux",
                        },
                    ],
                ),
                merge_cell("C1.1", 105, "not runnable"),
                merge_cell("C1.1", 106, "holds"),
                merge_cell("C1.2", 102, "break no longer applies"),
            ],
        }
        d = {
            "rows": rows,
            "criteria_index": index,
            "days": [{"day": 1, "title": "One", "status": "done"}],
            "replay": replay,
            "order": [1],
            "now": {"head": "abc1234", "last_pr": 16, "generated": "2026-11-01T10:00+00:00"},
        }
        self.views().criterion_states(index, d["days"], replay)
        return self.views().merge_graph(d)

    def test_a_merge_drawn_only_for_a_stop_is_marked_apart_from_the_cited_and_the_loose(self):
        g = self.fixture()
        # #14: the replay first saw C1.1 stop there; #16: it saw it hold again there; neither is cited nor loose
        self.assertEqual(
            [(m["pr"], m["nocite"]) for m in g["merges"]],
            [(11, []), (12, []), (14, ["stop"]), (16, ["held"])],
        )
        self.assertEqual((g["nocite"], g["all"]["nocite"]), ([14, 16], [14, 16]))
        self.assertEqual(g["by_day"]["1"]["nocite"], [14, 16])
        self.assertEqual([r["nocite"] for r in g["all"]["rows"]], [2])

    def test_a_stop_keeps_its_suspect_window_its_check_and_where_it_held_again(self):
        g = self.fixture()
        # #14 and #16 are cited by none and changed no product code: drawn because a stop starts and ends there
        self.assertEqual(
            [(m["pr"], m["loose"]) for m in g["merges"]],
            [(11, False), (12, False), (14, False), (16, False)],
        )
        keep = ("c", "pr", "n", "state", "check", "detail", "end", "lon", "lo", "wn", "sus")
        self.assertEqual(
            [{k: e[k] for k in keep} for e in g["events"]],
            [
                {
                    "c": 0,
                    "pr": 14,
                    "n": 4,
                    "state": "code broken",
                    "check": "b",
                    "detail": "FAILED",
                    "end": 16,
                    "lon": 1,
                    "lo": 11,
                    "wn": 3,
                    "sus": [12],
                },
                {
                    "c": 1,
                    "pr": 12,
                    "n": 2,
                    "state": "break no longer applies",
                    "check": "tests",
                    "detail": None,
                    "end": None,
                    "lon": None,
                    "lo": None,
                    "wn": 0,
                    "sus": [],
                },
            ],
        )
        self.assertEqual(
            [(c["id"], c["st"], c["why"], c["lp"], c["nc"]) for c in g["crit"]],
            [("C1.1", "ok", "holds", 16, 4), ("C1.2", "stale", "break no longer applies", 12, 1)],
        )
        self.assertEqual(
            [(f["n"], f["kind"], f.get("c")) for f in g["finds"]], [(1, "back", 0), (2, "fix", 1)]
        )
        self.assertEqual((g["all_at"], g["at_all"], g["win"]), ([11, 14], 1, {"min": 3, "max": 3}))
        self.assertEqual(g["flap"], {"series": 4, "stopped": 2, "twice": 0, "crit_twice": 0})

    def test_a_stop_replaced_by_a_criterion_that_holds_is_replaced_and_one_whose_successor_does_not_is_retired(
        self,
    ):
        # C1.2 stopped holding and is replaced: by C1.1, which holds at the end, it is settled ("replaced");
        # by C1.3, which the replay never ran, it is still a finding to read ("retired").
        held = self.fixture(
            [merge_crit("C1.1", 1, [11]), merge_crit("C1.2", 1, [12], replaced_by=["C1.1"])]
        )
        self.assertEqual(
            [(f["n"], f["kind"], f.get("c")) for f in held["finds"]],
            [(1, "back", 0), (2, "replaced", 1)],
        )
        self.assertEqual(held["all"]["finds"]["replaced"], [2])
        self.assertEqual(held["all"]["finds"]["retired"], [])
        self.assertEqual((held["open_events"], held["replaced_events"]), (0, 1))
        unrun = self.fixture(
            [
                merge_crit("C1.1", 1, [11]),
                merge_crit("C1.2", 1, [12], replaced_by=["C1.3"]),
                merge_crit("C1.3", 1, [13]),
            ]
        )
        self.assertEqual(
            [(f["n"], f["kind"], f.get("c")) for f in unrun["finds"]],
            [(1, "back", 0), (2, "retired", 1)],
        )
        self.assertEqual((unrun["open_events"], unrun["replaced_events"]), (1, 0))

    def test_the_days_plan_md_lists_with_no_spec_are_future_with_their_hand_offs_and_commitments(
        self,
    ):
        d = {
            "rows": [],
            "criteria_index": [],
            "days": [{"day": 1, "title": "One", "status": "done"}, {"day": 2, "title": "Two"}],
            "replay": {},
            "order": [1, 2, 3, 4],
            "now": {},
            "meta": {"where": {"names": {"3": "the third", "4": "the fourth"}}},
            "hand_offs": [{"to": 3}, {"to": 3}, {"to": 4}, {"to": 2}],
            "plan": {
                "commitments": [
                    {"owner_day": 4},
                    {"owner_day": 3},
                    {"owner_day": 4},
                    {"owner_day": None},
                ]
            },
        }
        g = self.views().merge_graph(d)
        self.assertEqual(
            g["future"],
            [
                {"day": 3, "title": "the third", "ho": 2, "pc": 1},
                {"day": 4, "title": "the fourth", "ho": 1, "pc": 2},
            ],
        )

    def test_the_verdict_counts_what_the_promise_tiles_count_on_demo_data(self):
        data = demo_data.demo()
        g = data["merge_graph"]
        states = [c["state"] for c in data["criteria_index"]]
        n = lambda *s: sum(1 for x in states if x in s)
        self.assertEqual(
            [t["n"] for t in g["all"]["verdict"]],
            [
                n("proven"),
                n("unproven"),
                n("broken", "repair"),
                n("skipped", "unchecked"),
                n("open", "building"),
                n("replaced"),
            ],
        )
        self.assertEqual(sum(t["n"] for t in g["all"]["verdict"]), len(states))


class PageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global reconcile
        reconcile = load("dashboard_reconcile", "dashboard-reconcile.py")

    def test_the_gene_draws_on_demo_data_and_reconciles_with_graph_12(self):
        m = reconcile.model(demo_data.demo())
        self.assertNotIn("error", m["gene"])
        self.assertEqual(len(m["gene"]["cols"]), m["gene"]["total"])
        self.assertEqual(
            reconcile.gene_line(m),
            (
                True,
                (
                    "gene: 13 commitments (13 in its classes), 2 uncovered | "
                    "graph 12: 13 commitments, 2 should be covered by now; "
                    "1 uncited merges | merge graph: 1: agree"
                ),
            ),
        )
        # the gene's beads and the merge graph's uncited rows held to each other
        m["gene"]["uncited"] = m["gene"]["uncited"] + m["gene"]["uncited"]
        agree, line = reconcile.gene_line(m)
        self.assertEqual(
            (agree, line[-40:]), (False, "2 uncited merges | merge graph: 1: DISAGREE"[-40:])
        )

    def test_the_gene_words_its_strands_its_gaps_and_what_the_pointer_says(self):
        m = reconcile.model(demo_data.demo())["gene"]
        self.assertEqual(
            m.get("rows", {}).get("written"),
            [
                "Criteria, as written",
                "the first transcript",
                ["16 quotes of the plan", "in 14 criteria"],
            ],
        )
        self.assertEqual(
            m["crit"]["C1.2"]["code"], "Code: replaced by C5.2; the replay no longer runs it"
        )
        self.assertEqual([f["ids"] for f in m["finds"] if "Spliced out" in f["text"]], [["P02"]])
        self.assertIn(
            ["st", "Overdue: due by Day 3, and no criterion names it."],
            next(c["tip"] for c in m["cols"] if c["id"] == "P09"),
        )

    def test_the_gene_draws_a_mark_for_every_quote_cell_and_bead_on_demo_data(self):
        data = demo_data.demo()
        out = subprocess.run(
            ["node", "-e", DRAWN, reconcile.SCRIPT],
            input=json.dumps(data),
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(out.returncode, 0, out.stderr[:600])
        g, drawn = data["gene"], json.loads(out.stdout)
        marks = [drawn[k] for k in ("bands", "quotes", "cells", "beads", "ring", "inner")]
        self.assertEqual(marks, [13, 16, 15, 9, 4, 4])
        self.assertEqual(
            marks,
            [
                len(g["commitments"]),
                g["quotes"],
                g["live_quotes"],
                g["live"],
                len(g["ring"]),
                len(g["off"]),
            ],
        )
        self.assertEqual((drawn["dated"], drawn["names"], drawn["box"]), (16 + 15 + 4 + 4, 7, 4))

    def test_the_gene_splits_what_was_never_transcribed_and_draws_every_band_the_same_size(self):
        data = demo_data.demo()
        m = reconcile.model(data)["gene"]
        self.assertEqual(" ".join(f["cls"] for f in m["figs"][-3:]), "regulatory switched overdue")
        self.assertEqual(
            [(f["cls"], f["n"], f["what"]) for f in m["figs"][-3:]],
            [
                ("regulatory", 1, "is regulatory"),
                ("switched", 1, "is switched off for now"),
                ("overdue", 1, "should be on by now"),
            ],
        )
        tip = {c["id"]: dict(c["tip"])["st"] for c in m["cols"]}
        self.assertEqual(
            (tip["P10"], tip["N03"]),
            (
                (
                    "Regulatory: a rule for how people work. It steers the work and never becomes code, "
                    "so no criterion is expected."
                ),
                (
                    "Switched off until Day 7: a real gene with no criterion yet. "
                    "It turns on when that Day writes its checks."
                ),
            ),
        )
        self.assertEqual(
            [b for b, _ in m["expected"][:2]], ["1 regulatory region", "1 switched-off gene"]
        )
        out = subprocess.run(
            ["node", "-e", DRAWN, reconcile.SCRIPT],
            input=json.dumps(data),
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(out.returncode, 0, out.stderr[:600])
        drawn = json.loads(out.stdout)
        # one size for every band; a line in each of the five section gaps inside an arm, none at the arm break
        self.assertEqual((drawn["sizes"], drawn["secdiv"]), (["6.4x24"], 5))

    def test_the_genes_section_names_keep_apart_where_sections_are_narrow(self):
        # the demo plan's added arm holds three sections one commitment wide, side by side: Payment, The cart,
        # Delivery. A slanted name is clear of the next when their feet are SEC_GAP px apart or more. One section
        # gets a name of 46 characters, which the gene cuts at 38.
        data = demo_data.demo()
        for c in data["gene"]["commitments"]:
            if c["section"] == "Who does what":
                c["section"] = "Who does what, and who decides when it is done"
        self.assertEqual(len("Who does what, and who decides when it is done"), 46)
        out = subprocess.run(
            ["node", "-e", DRAWN, reconcile.SCRIPT],
            input=json.dumps(data),
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(out.returncode, 0, out.stderr[:600])
        secs = json.loads(out.stdout)["secs"]
        runs = []
        for c in data["gene"]["commitments"]:
            if not runs or runs[-1] != (c["arm"], c["section"]):
                runs.append((c["arm"], c["section"]))
        got, want = [s[0] for s in secs], [cut(name) for _, name in runs]
        self.assertEqual((len(got), got == want), (len(want), True))
        self.assertEqual(closer_than(secs, SEC_GAP), [])

    def test_the_gene_draws_a_bead_for_each_merge_no_criterion_cites_and_none_without_one(self):
        data = demo_data.demo()
        none = dict(data, merge_graph=dict(data["merge_graph"], uncited=[]))
        got = []
        for d in (data, none):
            out = subprocess.run(
                ["node", "-e", DRAWN, reconcile.SCRIPT],
                input=json.dumps(d),
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(out.returncode, 0, out.stderr[:600])
            drawn = json.loads(out.stdout)
            got.append((drawn["free"], drawn["free_say"]))
        self.assertEqual(got, [(1, ["1 merge of product code no criterion cites"]), (0, [])])

    def test_the_merge_graph_draws_a_mark_for_every_criterion_stop_loose_merge_and_finding_on_demo_data(
        self,
    ):
        data = demo_data.demo()
        out = subprocess.run(
            ["node", "-e", MRG, reconcile.SCRIPT],
            input=json.dumps(data),
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(out.returncode, 0, out.stderr[:600])
        g, drawn = data["merge_graph"], json.loads(out.stdout)
        loose = [m for m in g["merges"] if m["loose"]]
        self.assertGreater(len(g["events"]), 0, "the demo data has a stop to draw")
        self.assertEqual(
            drawn["all"],
            {
                "stripes": len(g["crit"]),
                "stops": len(g["events"]),
                "loose": len(loose),
                "badges": len(g["finds"]),
                "tiles": 6,
                "events": len(g["events"]),
                "nocite": 0,
                "nc": [f"{r['nocite']} drawn for a stop" for r in g["all"]["rows"] if r["nocite"]],
            },
        )
        day = g["days"][0]["day"]
        v = g["by_day"][str(day)]
        self.assertEqual(
            drawn["day"],
            {
                "stripes": sum(1 for c in g["crit"] if c["day"] == day),
                "stops": v["events"],
                "loose": len(v["loose"]),
                "badges": sum(len(x) for x in v["finds"].values()),
                "tiles": 6,
                "events": len(g["events"]),
                "nocite": len(v["nocite"]),
                "nc": [],
            },
        )

    def test_the_merge_graph_marks_every_row_no_criterion_cites_as_the_data_counts_them(self):
        g = MergeGraphTest().fixture()
        out = subprocess.run(
            ["node", "-e", MRG, reconcile.SCRIPT],
            input=json.dumps({"merge_graph": g}),
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(out.returncode, 0, out.stderr[:600])
        drawn = json.loads(out.stdout)
        # one Day row, its count beside "ran of drawn"; zoomed to the Day, one dashed row per merge
        self.assertEqual(drawn["all"]["nc"], [f"{len(g['all']['nocite'])} drawn for a stop"])
        self.assertEqual(drawn["day"]["nocite"], len(g["by_day"]["1"]["nocite"]))

    def test_a_days_count_of_merges_drawn_for_a_stop_ends_before_its_name(self):
        # by Day: the count at the row's left edge, 8 px italic, about 4.6 px a letter; the Day's name ends 54 px
        # before the row's marks, 11.5 px, about 6.6 px a letter. The count ends before the name begins.
        g = MergeGraphTest().fixture()
        out = subprocess.run(
            ["node", "-e", MRG, reconcile.SCRIPT],
            input=json.dumps({"merge_graph": g}),
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(out.returncode, 0, out.stderr[:600])
        at = json.loads(out.stdout)["at"]
        counts = [t for t in at if t[0] == "nc"]
        self.assertEqual(len(counts), 1)
        _, words, x, y, _ = counts[0]
        name = [t for t in at if t[0] == "day" and abs(t[3] - y) < 1 and t[4] == "end"]
        self.assertEqual(len(name), 1)
        _, day, end, _, _ = name[0]
        self.assertEqual((words, x + len(words) * 4.6 < end - len(day) * 6.6), (words, True))

    def test_the_merge_graphs_verdict_reconciles_with_the_promise_tiles_on_demo_data(self):
        agree, line = reconcile.merge_line(reconcile.model(demo_data.demo()))
        self.assertTrue(agree, line)
        self.assertRegex(
            line, r"^merge graph: \d+ criteria \(.*\) \| promise tiles: \d+ \(.*\): agree$"
        )

    def plan_bar(self, data):
        out = subprocess.run(
            ["node", "-e", PLANBAR, reconcile.SCRIPT],
            input=json.dumps(data),
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(out.returncode, 0, out.stderr[:600])
        return json.loads(out.stdout)

    def test_graph_12_draws_every_section_name_slanted_whole_and_apart(self):
        # each name is drawn, cut only where the gene cuts; the last of the original plan and the first added
        # later share a name and stay two; none sits on its neighbour
        secs = self.plan_bar(plan_bar_data())["secs"]
        names = [PLAN_LONG, "Narrow", "Tiny", "Thin", "Recovery", "Recovery", "Added later on"]
        got, want = [s[0] for s in secs], [cut(n) for n in names]
        self.assertEqual((len(got), got == want), (len(want), True))
        self.assertEqual(closer_than(secs, SEC_GAP), [])

    def test_graph_12_draws_each_chapter_once_under_added_later(self):
        # commitments added later in an order that comes back to chapter B: the bar draws them chapter by chapter,
        # each chapter in the order it first comes up, as the gene does
        def p(pid, section):
            return {"id": pid, "short": pid, "section": section, "owner_day": None, "rule": False,
                    "change": None, "text": "t."}  # fmt: skip

        data = plan_bar_data()
        order = [("P01", "A"), ("P02", "B"), ("N01", "B"), ("N02", "A"), ("N03", "C"), ("N04", "B")]
        data["plan"]["commitments"] = [p(pid, s) for pid, s in order]
        got = self.plan_bar(data)
        self.assertEqual([s[0] for s in got["secs"]], ["A", "B", "B", "A", "C"])
        # and inside a chapter in the order added: the stripes left to right
        added = [i for i, _ in sorted(got["bands"], key=lambda b: b[1]) if i.startswith("N")]
        self.assertEqual(added, ["N01", "N04", "N02", "N03"])

    def test_graph_12_holds_its_names_title_and_bends_inside_its_picture(self):
        # every slanted name's box and the right column's title lie inside the viewBox; a name moved off its
        # bracket's middle has a bent tick from that middle to its foot
        got = self.plan_bar(plan_bar_data())
        vx, vy, vw, vh = (float(v) for v in got["view"].split())
        out = [
            w
            for w, t in got["secs"]
            for x, y in slanted_corners(w, t)
            if not (vx <= x <= vx + vw and vy <= y <= vy + vh)
        ]
        title = [t for t in got["texts"] if t[0] == "Criteria in force per Day"]
        self.assertEqual(len(title), 1)
        self.assertEqual((len(set(out)), title[0][1] + 25 * 6.8 <= vx + vw), (0, True))
        self.assertEqual(len(got["brackets"]), len(got["secs"]))
        bends = [path_points(d) for d in got["bends"] if "L" in d]
        unbent = []
        for (w, t), (x1, x2) in zip(got["secs"], got["brackets"]):
            c, foot = (x1 + x2) / 2, float(re.match(r"translate\(([-\d.]+)", t).group(1))
            if abs(foot - c) > 0.5 and not any(
                abs(b[0][0] - c) < 0.2 and abs(b[-1][0] - foot) < 0.2 for b in bends
            ):
                unbent.append(w)
        moved = sum(
            abs(float(re.match(r"translate\(([-\d.]+)", t).group(1)) - (x1 + x2) / 2) > 0.5
            for (_, t), (x1, x2) in zip(got["secs"], got["brackets"])
        )
        self.assertEqual((moved > 0, len(unbent)), (True, 0))

    def test_graph_12_keeps_its_names_clear_of_the_quotes_lines(self):
        # twelve more sections added later, one commitment wide each, push names out under the quotes' three lines
        # at the right; each name's slanted box, sampled along its two long sides, stays out of their boxes
        got = self.plan_bar(plan_bar_data(12))
        quotes = [
            t
            for t in got["texts"]
            if t[0].startswith(("Quotes checked", "each one found", "checked again"))
        ]
        self.assertEqual(len(quotes), 3)
        boxes = [(x - len(w) * 6.2, x, y - 10, y + 4) for w, x, y, _ in quotes]
        hit = set()
        for w, t in got["secs"]:
            foot, start, foot_up, start_up = slanted_corners(w, t)
            for a, b in ((foot, start), (foot_up, start_up)):
                for k in range(41):
                    px, py = a[0] + (b[0] - a[0]) * k / 40, a[1] + (b[1] - a[1]) * k / 40
                    if any(x0 < px < x1 and y0 < py < y1 for x0, x1, y0, y1 in boxes):
                        hit.add(w)
        self.assertEqual(len(hit), 0)

    def test_graph_12_counts_only_criteria_in_force(self):
        m = reconcile.model(demo_data.demo())
        due = [c["key"] for c in m["g12"]["all"] if c["is"].get("due")]
        self.assertIn("P02", due, "C1.2 named P02 and was replaced by C5.2, which names none")


if __name__ == "__main__":
    unittest.main()
