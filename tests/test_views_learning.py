"""Does it learn: the repeats per Day, the times before and after each fix, and graph 1's row of old problems back. Needs node."""

import json
import os
import re
import shutil
import subprocess
import unittest

from tests.dashboard_views_common import ROOT, keys_in, load, prt_data, ring_data, short, specs


def learn_data():
    """Four Days whose specs merged at noon on 1 to 4 January and a fifth not begun. One problem is a chain of three
    links (D1.1 <- D2.1 <- D3.1, and D4.1 back to D1.1), another one link (D1.2 <- D3.2); D2.2 and D4.2 repeat
    nothing. Four fixes: #10 between Day 2's spec and Day 3's, naming the chain's middle; #11 before Day 4's, naming
    D2.2; #12 before Day 2's, naming D1.2 and an ID no Day has; #14 after the last spec."""

    def defect(i, same=None, found=None):
        return {"id": i, "same_as": same, "problem": None, "found": found}

    def spec(day):
        return {"number": day, "kind": "spec", "day": day, "merged": f"2026-01-0{day}T12:00:00Z"}

    def fix(pr, when, stops):
        return {"pr": pr, "title": f"fix {pr}", "merged": when, "stops": stops}

    reps = [("D2.1", "D1.1"), ("D3.1", "D2.1"), ("D3.2", "D1.2"), ("D4.1", "D1.1")]
    return {
        "now": {"head": "abc1234def", "last_pr": 14},
        "days": [
            {"day": 1, "status": "done", "defects": [defect("D1.1"), defect("D1.2")]},
            {"day": 2, "status": "done", "defects": [defect("D2.1", "D1.1"), defect("D2.2")]},
            {
                "day": 3,
                "status": "done",
                "defects": [
                    defect("D3.1", "D2.1", "track-reviewer"),
                    defect("D3.2", "D1.2", "evidence replay"),
                ],
            },
            {
                "day": 4,
                "status": "done",
                "defects": [defect("D4.1", "D1.1", "Track A"), defect("D4.2")],
            },
            {"day": 5, "defects": []},
        ],
        "defect_recurrence": {"recurrences": [{"id": i, "same_as": s} for i, s in reps]},
        "clock": {
            "prs": [
                spec(1),
                spec(2),
                spec(3),
                spec(4),
                {"number": 9, "kind": "code", "day": 4, "merged": "2026-01-04T20:00:00Z"},
            ]
        },
        "fixes": {
            "problems": ["specs/fixes.json: #99 is not a merged pull request"],
            "fixes": [
                fix(10, "2026-01-02T18:00:00Z", ["D2.1"]),
                fix(11, "2026-01-03T18:00:00Z", ["D2.2"]),
                fix(12, "2026-01-01T18:00:00Z", ["D1.2", "D9.9"]),
                fix(14, "2026-01-04T18:00:00Z", ["D4.2"]),
            ],
        },
    }


class LearningTest(unittest.TestCase):
    """learning(): "Does it learn?", the repeats per Day and the times before and after each fix (specs/fixes.json)."""

    def learn(self, data=None):
        return load("spec_drift_views", "spec_drift_views.py").learning(data or learn_data())

    def test_each_fix_counts_its_chains_before_and_after_the_first_day_after_it(self):
        got = self.learn()
        self.assertEqual(
            [
                (f["pr"], f["from_day"], f["before"], f["after"], f["after_ids"], f["days_since"])
                for f in got["fixes"]
            ],
            [
                (12, 2, 1, 1, ["D3.2"], 3),
                (10, 3, 2, 2, ["D3.1", "D4.1"], 2),
                (11, 4, 1, 0, [], 1),
                (14, None, 1, 0, [], 0),
            ],
        )
        self.assertEqual(got["held"], 1)

    def test_a_repeat_past_a_fix_of_its_chain_is_counted_apart(self):
        got = self.learn()
        # one short line per Day, "day:before/past fix", so a failure prints it whole
        said = " ".join(
            f"{r['day']}:{','.join(r['before'])}/{','.join(r['past_fix'])}" for r in got["days"]
        )
        self.assertEqual(said, "1:/ 2:D2.1/ 3:/D3.1,D3.2 4:/D4.1")
        self.assertEqual(
            [(r["day"], r["n"], r["fixes"]) for r in got["days"]],
            [(1, 0, []), (2, 1, [12]), (3, 2, [10]), (4, 1, [11])],
        )
        self.assertEqual((got["repeats"], got["past_fix"]), (4, 3))

    def test_a_day_says_what_share_of_its_defects_came_back(self):
        got = self.learn()
        self.assertEqual(keys_in(got["days"], ("defects", "share")), [True] * 4)
        self.assertEqual(
            [(r["day"], r["defects"], r["share"]) for r in got["days"]],
            [(1, 2, 0), (2, 2, 50), (3, 2, 100), (4, 2, 50)],
        )

    def test_a_repeat_past_a_fix_is_split_by_whether_a_gate_caught_it(self):
        got = self.learn()
        self.assertEqual(keys_in(got["days"], ("gated", "leaked")), [True] * 4)
        self.assertIn("past_gated", sorted(got))
        self.assertIn("past_leaked", sorted(got))
        # one short line per Day, "day:gated/leaked", so a failure prints it whole
        said = " ".join(
            f"{r['day']}:{','.join(r['gated'])}/{','.join(r['leaked'])}" for r in got["days"]
        )
        # D3.2 was found by the evidence replay, after the close: past the gates, as D4.1 noticed in the work
        self.assertEqual(said, "1:/ 2:/ 3:D3.1/D3.2 4:/D4.1")
        self.assertEqual((got["past_gated"], got["past_leaked"]), (1, 2))
        fixes = {f["pr"]: f for f in got["fixes"]}
        self.assertEqual(sorted(fixes), [10, 11, 12, 14])
        self.assertEqual(keys_in(list(fixes.values()), ("gated", "leaked")), [True] * 4)
        self.assertEqual((fixes[10]["gated"], fixes[10]["leaked"]), (["D3.1"], ["D4.1"]))
        self.assertEqual((fixes[12]["gated"], fixes[12]["leaked"]), ([], ["D3.2"]))

    def test_a_day_still_open_is_no_day_since(self):
        data = learn_data()
        data["clock"]["prs"].append(
            {"number": 5, "kind": "spec", "day": 5, "merged": "2026-01-05T12:00:00Z"}
        )
        got = self.learn(data)
        self.assertEqual(keys_in(got["fixes"], ("days_since", "rate_after")), [True] * 4)
        # fix 14 now counts from Day 5, whose spec merged but which has not finished
        self.assertEqual(
            [(f["pr"], f["days_since"], f["rate_after"]) for f in got["fixes"]],
            [(12, 3, 0.33), (10, 2, 1.0), (11, 1, 0.0), (14, 0, None)],
        )

    def test_a_fix_is_rated_by_the_day_before_and_after(self):
        got = self.learn()
        self.assertEqual(
            keys_in(got["fixes"], ("first_day", "days_before", "rate_before", "rate_after")),
            [True] * 4,
        )
        self.assertEqual(
            [
                (f["pr"], f["first_day"], f["days_before"], f["rate_before"], f["rate_after"])
                for f in got["fixes"]
            ],
            [
                (12, 1, 1, 1.0, 0.33),
                (10, 1, 2, 1.0, 1.0),
                (11, 2, 2, 0.5, 0.0),
                (14, 4, 1, 1.0, None),
            ],
        )

    def test_a_verdict_waits_for_enough_days(self):
        got = self.learn()
        self.assertIn("wait", sorted(got))
        self.assertEqual(got["wait"], 5)
        self.assertEqual(keys_in(got["fixes"], ("verdict",)), [True] * 4)
        self.assertEqual([f["verdict"] for f in got["fixes"]], [None] * 4)
        # the module's own LRN_WAIT, read when learning() is called: one Day is enough here
        # (the learning view's module, which spec_drift_views.py only imports it from)
        module = load("spec_drift_view_learning", "spec_drift_view_learning.py")
        module.LRN_WAIT = 1
        got = module.learning(learn_data())
        self.assertEqual(
            [f["verdict"] for f in got["fixes"]], ["reduced", "not reduced", "gone", None]
        )

    def test_a_repeat_under_two_fixes_is_named(self):
        got = self.learn()
        self.assertIn("shared", sorted(got))
        self.assertEqual(got["shared"], [])
        data = learn_data()
        data["fixes"]["fixes"].append(
            {"pr": 13, "title": "fix 13", "merged": "2026-01-02T19:00:00Z", "stops": ["D1.1"]}
        )
        self.assertEqual(self.learn(data)["shared"], ["D3.1", "D4.1"])

    def test_a_stop_no_day_has_is_a_problem_beside_the_records(self):
        got = self.learn()
        self.assertEqual(
            got["problems"],
            [
                "specs/fixes.json: #99 is not a merged pull request",
                "#12: stops D9.9 names no Defect line",
            ],
        )
        self.assertEqual(self.learn({"now": {}})["fixes"], [])

    def test_the_record_keeps_good_rows_and_names_each_bad_one(self):
        record = load("spec_drift_metrics", "spec_drift_metrics.py").fixes_record
        prs = {
            1: {"title": "one", "mergedAt": "2026-01-01T00:00:00Z"},
            2: {"title": "two", "mergedAt": None},
        }
        rows = [
            {"pr": 1, "stops": ["D1.1", "D1.1", "D2.3"]},
            {"pr": 1, "stops": ["D1.2"]},
            {"pr": 2, "stops": ["D1.2"]},
            {"pr": "3", "stops": ["D1.2"]},
            {"pr": 4, "stops": []},
            {"pr": 5, "stops": ["D1"]},
        ]
        got = record(json.dumps(rows), prs)
        self.assertEqual(
            got["fixes"],
            [
                {
                    "pr": 1,
                    "title": "one",
                    "merged": "2026-01-01T00:00:00Z",
                    "stops": ["D1.1", "D2.3"],
                }
            ],
        )
        bad = "row {} is not {{pr: a number, stops: [IDs like D21.2]}}"
        self.assertEqual(
            [p.removeprefix("specs/fixes.json").lstrip(": ") for p in got["problems"]],
            ["#1 is named twice", "#2 is not a merged pull request"]
            + [bad.format(i) for i in (4, 5, 6)],
        )
        self.assertEqual(record("", prs)["problems"], ["specs/fixes.json is missing"])
        self.assertEqual(record("{}", prs)["problems"], ["specs/fixes.json is not a list"])

    def test_the_committed_record_names_only_defect_lines_the_days_have(self):
        with open(os.path.join(ROOT, "specs", "fixes.json"), encoding="utf-8") as f:
            rows = json.load(f)
        ids = set()
        for name in os.listdir(os.path.join(ROOT, "specs")):
            m = re.fullmatch(r"day-(\d+)-.*\.md", name)
            if m:
                with open(os.path.join(ROOT, "specs", name), encoding="utf-8") as f:
                    ids |= {x["id"] for x in specs.defect_lines(f.read(), int(m.group(1)))}
        self.assertEqual(len({r["pr"] for r in rows}), len(rows))
        self.assertEqual([s for r in rows for s in r["stops"] if s not in ids], [])


# a document that keeps each node's listeners, a click that fires them, and a querySelectorAll("button") over a node's
# own children: enough for readingDraw(), and for draw() to make the page's Day buttons and press them
LINK_DOC = r"""
const fs = require("fs"), vm = require("vm"), els = {};
const node = tag => { const n = { tag, attrs: {}, kids: [], style: {}, dataset: {}, hidden: false, textContent: "", on: {}, value: "",
  classList: { toggle(c, on) { const k = new Set((n.attrs.class || "").split(" ").filter(Boolean)); if (on === undefined ? !k.has(c) : on) k.add(c); else k.delete(c); n.attrs.class = [...k].join(" "); },
    add(c) { this.toggle(c, true); }, remove(c) { this.toggle(c, false); }, contains(c) { return (n.attrs.class || "").split(" ").includes(c); } },
  setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }, removeAttribute(k) { delete this.attrs[k]; },
  appendChild(c) { this.kids.push(c); return c; }, append(...c) { this.kids.push(...c); }, prepend(...c) { this.kids.unshift(...c); }, replaceChildren(...c) { this.kids = c; },
  addEventListener(type, fn) { (n.on[type] = n.on[type] || []).push(fn); }, click() { (n.on.click || []).forEach(f => f({ key: "", target: n, preventDefault() {} })); },
  querySelectorAll(s) { return s === "button" ? n.kids.filter(k => k && k.tag === "button") : []; }, querySelector() { return null; }, closest() { return null; } };
  Object.defineProperty(n, "className", { set(v) { n.attrs.class = v; }, get() { return n.attrs.class || ""; } });
  return n; };
const $ = id => els[id] || (els[id] = node(id));
const document = { createElementNS(ns, tag) { return node(tag); }, createElement: node, createTextNode: t => String(t), addEventListener() {}, getElementById: $,
  querySelectorAll: () => [], querySelector: () => null, documentElement: node("html"), body: node("body") };
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")), document, $, els, window: {}, location: { hash: "" },
  matchMedia: () => ({ matches: false, addEventListener() {} }), console: { error() {}, log() {} } });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const all = n => [n, ...(n.kids || []).filter(k => k && typeof k === "object").flatMap(all)];
  const has = (e, c) => ((e.attrs && e.attrs.class) || "").split(" ").includes(c);
  const fire = (e, type, ev) => (e.on[type] || []).forEach(f => f(Object.assign({ key: "", target: e, preventDefault() {} }, ev || {})));
  BODY`, ctx)));
"""

# readingDraw() on the data from stdin: graph 1's row of old problems back (a group per Day, each part's top and height
# over the bars' base, its count), its words and the marks that are links, and the Days its links opened in the cell.
REP = LINK_DOC.replace(
    "BODY",
    r"""
  const M = model(DATA), days = [], opened = [];
  readingDraw(M.rdg, $, days, d => opened.push(d));
  const r = $("rdg-fig"), reps = all(r).filter(e => has(e, "rep")), base = +r.attrs.viewBox.split(" ")[3] - 2;
  const PARTS = ["bk-before", "bk-gate", "bk-gateh", "bk-past", "bk-pasth"];
  const out = { reps: reps.map(g => g.attrs["data-v"]), height: +r.attrs.viewBox.split(" ")[3],
    n: reps.map(g => all(g).filter(e => has(e, "bk-n") || has(e, "bk-n0")).map(e => (has(e, "bk-n0") ? "faint " : "") + e.textContent).join(" ")),
    parts: reps.map(g => all(g).filter(e => PARTS.some(c => has(e, c))).map(e => [e.attrs.class, +(base - e.attrs.y).toFixed(2), +e.attrs.height])),
    ticks: reps.filter(g => all(g).some(e => has(e, "bk-fix"))).map(g => g.attrs["data-v"]),
    label: all(r).filter(e => e.tag === "text" && e.textContent === "Old problems back").length,
    none: all(r).filter(e => has(e, "bk-none")).map(e => e.textContent),
    total: $("rdg-k-back").textContent, tips: reps.map(g => rdgTip(M.rdg, "rep", g.attrs["data-v"])),
    links: all(r).filter(e => e.attrs && e.attrs["data-day"] != null).map(e => [e.attrs.class.split(" ")[0], e.attrs.tabindex, e.attrs.role, e.attrs["aria-label"]]) };
  days.forEach(f => f(2)); out.dim = reps.filter(g => has(g, "mk-dim")).map(g => g.attrs["data-v"]);
  // a Day's label and its strays clicked, then Enter, Space and another key on each group of the row
  all(r).filter(e => (has(e, "t-dayn") || has(e, "t-stray")) && e.attrs["data-day"] != null).forEach(e => fire(e, "click"));
  reps.forEach(g => { fire(g, "keydown", { key: "Enter" }); fire(g, "keydown", { key: " " }); fire(g, "keydown", { key: "x" }); });
  out.opened = opened;
  // drawn with no way to the cell: nothing is a button
  readingDraw(M.rdg, $, []);
  out.plain = all($("rdg-fig")).filter(e => e.attrs && (e.attrs.role === "button" || e.attrs["data-day"] != null)).length;
  out
""",
)

# draw() itself, the whole page on the same document: Day 2's label in graph 1 clicked, then Day 1's number on a chain
# of graph 3, each time the page's Day buttons' aria-pressed (All Days first); graph 3's tab stops as drawn on the page
# and as protDraw() alone draws them with no link to the cell, and the tabindex of its Day numbers.
DRAW_LINK = LINK_DOC.replace(
    "BODY",
    r"""
  const M = model(DATA);
  draw(M, DATA);
  const pressed = () => $("days").kids.filter(k => k && k.tag === "button").map(b => b.attrs["aria-pressed"]).join(" ");
  const out = { before: pressed() };
  const lab = all($("rdg-fig")).find(e => has(e, "t-dayn") && e.attrs["data-day"] === "2");
  if (lab) fire(lab, "click");
  out.rdg = pressed();
  const num = all($("prt-fig")).find(e => has(e, "t-day") && e.attrs["data-d"] === "1");
  if (num) fire(num, "click");
  out.prt = pressed();
  const stops = () => all($("prt-fig")).filter(e => e.attrs && e.attrs.tabindex === "0").length;
  out.days = [...new Set(all($("prt-fig")).filter(e => has(e, "t-day") && e.attrs["data-d"] != null).map(e => e.attrs.tabindex))];
  out.stops = stops();
  protDraw(M.prt, $, []);
  out.stopsPlain = stops();
  out
""",
)


def back_learning():
    """A learning of three Days: Day 1 with two back before any fix and a fix counted from it; Day 2 with one back
    before any fix, two caught at a gate and one that got past although a fix was in place; Day 3, which graph 1 does
    not draw, with six back and a fix of its own."""

    def day(n, before, gated, leaked, defects, fixes):
        return {
            "day": n,
            "n": len(before) + len(gated) + len(leaked),
            "before": before,
            "past_fix": gated + leaked,
            "gated": gated,
            "leaked": leaked,
            "defects": defects,
            "share": None,
            "fixes": fixes,
        }

    days = [
        day(1, ["D1.1", "D1.2"], [], [], 3, [5]),
        day(2, ["D2.1"], ["D2.2", "D2.4"], ["D2.3"], 5, []),
        day(3, ["D3.1", "D3.2"], [], ["D3.3", "D3.4", "D3.5", "D3.6"], 6, [9]),
    ]
    return {
        "head": "abc1234",
        "last_pr": 12,
        "generated": "2026-01-02",
        "repeats": 12,
        "past_fix": 7,
        "past_gated": 2,
        "past_leaked": 5,
        "held": 0,
        "wait": 5,
        "shared": [],
        "problems": [],
        "days": days,
        "fixes": [],
    }


class ImmunityRowTest(unittest.TestCase):
    """Graph 1's row of old problems back: a bar per Day it draws, what it says with nothing counted, and its links."""

    def run_page(self, script, learning="keep", protein=False):
        data = ring_data()
        views = load("spec_drift_views", "spec_drift_views.py")
        data["reading"] = views.reading(data)
        if learning == "keep":
            data["learning"] = back_learning()
        elif learning is not None:
            data["learning"] = learning
        if protein:
            data["protein"] = views.protein(prt_data())
        reconcile = load("dashboard_reconcile", "dashboard-reconcile.py")
        out = subprocess.run(
            ["node", "-e", script, reconcile.SCRIPT],
            input=json.dumps(data),
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual((out.returncode, short(out.stderr)), (0, ""))
        return json.loads(out.stdout)

    def drawn(self, learning="keep"):
        return self.run_page(REP, learning)

    @unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
    def test_the_row_draws_a_bar_per_day_graph_1_draws_its_parts_stacked_and_scaled(self):
        out = self.drawn()
        # Days 1 and 2 have a span on the strand; Day 3 has no merge, so no bar
        self.assertEqual(out["reps"], ["1", "2"])
        self.assertEqual(out["n"], ["2", "4"])
        # [part, its top over the bars' base, its height]: Day 2, the tallest drawn, is the full 22 px, 5.5 a repeat
        # (Day 3's 6 is not drawn and sets no scale); Day 1's 2 is half of it. Stacked from the base: 1 before, 2
        # caught at a gate, 1 got past, both parts past a fix with their hatch over them
        self.assertEqual(len(out["parts"]), 2)
        self.assertEqual(out["parts"][0], [["bk-before", 11, 11]])
        self.assertEqual(out["parts"][1][:2], [["bk-before", 5.5, 5.5], ["bk-gate", 16.5, 11]])
        self.assertEqual(out["parts"][1][2:3], [["bk-gateh", 16.5, 11]])
        self.assertEqual(out["parts"][1][3:], [["bk-past", 22, 5.5], ["bk-pasth", 22, 5.5]])
        # the part that got past is red, the one a gate caught amber
        with open(os.path.join(ROOT, "docs", "dashboard", "dashboard.css"), encoding="utf-8") as f:
            css = f.read()
        colours = [
            "#rdg .bk-past{fill:var(--broken)}" in css,
            "#rdg .bk-gate{fill:var(--repair)}" in css,
        ]
        self.assertEqual(colours, [True, True])
        # ring_data's picture ends 299 high (two open hand-offs, the last at 272.6): the row adds 8 and 34
        self.assertEqual(out["height"], 341)
        self.assertEqual(out["ticks"], ["1"])
        self.assertEqual((out["label"], out["none"]), (1, []))
        # Day 2 chosen on the page's buttons dims Day 1's bar
        self.assertEqual(out["dim"], ["1"])

    @unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
    def test_a_day_with_nothing_back_draws_a_faint_0(self):
        learning = back_learning()
        learning["days"][0] = dict(learning["days"][0], n=0, before=[])
        out = self.drawn(learning)
        self.assertEqual(len(out["parts"]), 2)
        self.assertEqual((out["n"], out["parts"][0]), (["faint 0", "4"], []))

    @unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
    def test_a_bars_tip_says_its_parts_its_fixes_and_where_a_click_goes(self):
        tips = self.drawn()["tips"]
        self.assertEqual(len(tips), 2)
        self.assertEqual([("t" in t, "l" in t) for t in tips], [(True, True), (True, True)])
        self.assertEqual(tips[1]["t"], "Day 2 · old problems back: 4 of its 5 defects")
        want = {
            0: ["2 with no fix yet", "0 although a fix was in place, caught at a gate", "0 got past",
                "Fixes counted from this Day: #5", "Click to open Day 1 in the cell."],
            1: ["1 with no fix yet", "2 although a fix was in place, caught at a gate", "1 got past",
                "Click to open Day 2 in the cell."],
        }  # fmt: skip
        # line by line, so a failure prints one short line whole
        for k, lines in want.items():
            self.assertEqual((k, len(tips[k]["l"])), (k, len(lines)))
            for i, line in enumerate(lines):
                self.assertEqual((k, i, tips[k]["l"][i]), (k, i, line))

    @unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
    def test_with_nothing_counted_the_row_and_the_key_say_so(self):
        for name, learning, said in (
            ("missing", None, "Old problems back: not counted yet."),
            ("error", {"error": "x"}, "Old problems back: not counted yet. x"),
            (
                "error and days",
                dict(back_learning(), error="x"),
                "Old problems back: not counted yet. x",
            ),
            ("no days", dict(back_learning(), days=[]), "Old problems back: not counted yet."),
        ):
            out = self.drawn(learning)
            self.assertEqual((name, out["reps"], out["none"]), (name, [], [said]))
            self.assertEqual((name, out["total"]), (name, said))

    @unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
    def test_the_key_says_the_totals_from_the_counts(self):
        # 12 repeats of 3 + 5 + 6 = 14 defects; 7 past a fix: 2 gated, 5 leaked
        total = self.drawn()["total"].split("; ")
        self.assertEqual(len(total), 2)
        self.assertEqual(total[0], "12 of 14 defects repeat an earlier one")
        self.assertEqual(
            total[1], "7 came back although a fix was in place: 2 caught at a gate, 5 got past."
        )

    @unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
    def test_a_days_label_its_stray_and_its_bar_open_it_in_the_cell(self):
        out = self.drawn()
        # clicks on Day 1's label, its stray (#9, inside Day 2), Day 2's label and its stray (#8, cut off by #9); then
        # Enter and Space on each bar, and another key that opens nothing
        self.assertEqual(out["opened"], [1, 1, 2, 2, 1, 1, 2, 2])
        self.assertEqual(out["plain"], 0)
        # each link a tab stop and a button; a label named by its link, a bar by its counts, in three short parts
        links = out["links"]
        self.assertEqual(len(links), 6)
        self.assertEqual(
            [x[0] for x in links], ["t-dayn", "t-stray", "t-dayn", "t-stray", "b", "b"]
        )
        self.assertEqual([x[1:3] for x in links], [["0", "button"]] * 6)
        named = [x[3] for x in links[:4]]
        self.assertEqual(named[:2], ["Open Day 1 in the cell", "Open Day 1 in the cell"])
        self.assertEqual(named[2:], ["Open Day 2 in the cell", "Open Day 2 in the cell"])
        bar = links[5][3].split(", ")
        self.assertEqual(bar[0], "Day 2: 4 old problems back")
        self.assertEqual(bar[1:], ["2 although a fix was in place caught at a gate", "1 got past"])

    @unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
    def test_the_page_presses_the_days_button_from_graph_1s_label_and_graph_3s_number(self):
        out = self.run_page(DRAW_LINK, protein=True)
        # the page's buttons: All Days, Day 1, Day 2
        self.assertEqual(out["before"], "true false false")
        self.assertEqual(out["rdg"], "false false true")
        self.assertEqual(out["prt"], "false true false")
        # graph 3's Day numbers are links out of the Tab order: its tab stops are what protDraw makes without them
        self.assertEqual(out["days"], ["-1"])
        self.assertEqual(out["stops"], out["stopsPlain"])


if __name__ == "__main__":
    unittest.main()
