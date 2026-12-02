"""The ring (the plan, a segment per Day) and the reading (every merge as a strand), counted and drawn. Needs node."""

import itertools
import json
import math
import os
import re
import shutil
import subprocess
import unittest

from tests.dashboard_views_common import ROOT, demo_data, load, path_points, ring_data

# ringDraw() and readingDraw() from dashboard.js on the data from stdin, on a document that keeps what is made: the
# marks each drew, counted by class, and what the reading's pointer box says of the first hand-off.
RING = r"""
const fs = require("fs"), vm = require("vm"), els = {};
const node = tag => { const n = { tag, attrs: {}, kids: [], style: {}, dataset: {}, hidden: false, textContent: "",
  classList: { add(c) { n.attrs.class = ((n.attrs.class || "") + " " + c).trim(); }, remove() {}, toggle() {}, contains() { return false; } },
  setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return this.attrs[k]; }, appendChild(c) { this.kids.push(c); return c; },
  append(...c) { this.kids.push(...c); }, replaceChildren(...c) { this.kids = c; }, addEventListener() {}, querySelectorAll() { return []; } };
  return n; };
const document = { createElementNS(ns, tag) { return node(tag); }, createElement: node, addEventListener() {} };
const $ = id => els[id] || (els[id] = node(id));
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")), document, $, els });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const all = n => [n, ...(n.kids || []).filter(k => k && typeof k === "object").flatMap(all)];
  const is = (root, sel) => all(root).filter(e => sel.every(c => ((e.attrs && e.attrs.class) || "").split(" ").includes(c))).length;
  const M = model(DATA);
  ringDraw(M.whr, $, [], () => {});
  readingDraw(M.rdg, $, []);
  const w = $("whr-fig"), r = $("rdg-fig");
  ({ whr: { segs: is(w, ["seg"]), gates: is(w, ["gate"]), arcs: is(w, ["parc"]), pins: is(w, ["pin"]), boxes: is(w, ["box"]) },
     rdg: { cells: is(r, ["cell"]), ivs: is(r, ["iv"]), arcs: is(r, ["ho"]), open: is(r, ["ho", "open"]), num: is(r, ["ho", "open", "num"]),
            q: is(r, ["q"]), gap: is(r, ["gap"]), ahead: is(r, ["todo-day"]), opens: $("rdg-opens").kids.length },
     tip: rdgTip(M.rdg, "h", 0) })`, ctx)));
"""

# ringDraw() on the same document, then Day 2 chosen on the page's buttons and let go: the segments that say they are
# the chosen Day (aria-current) before, with Day 2 chosen and after, and how many segments say whether they are.
RING_DAY = (
    RING[: RING.index("console.log(")]
    + r"""console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const all = n => [n, ...(n.kids || []).filter(k => k && typeof k === "object").flatMap(all)];
  const onDay = [], marks = () => all($("whr-fig")).filter(e => e.attrs && "aria-current" in e.attrs);
  const chosen = () => marks().filter(e => e.attrs["aria-current"] === "true").map(e => e.attrs["data-k"]);
  ringDraw(model(DATA).whr, $, onDay, () => {});
  const out = [chosen()];
  onDay.forEach(f => f(2)); out.push(chosen(), marks().length);
  onDay.forEach(f => f(null)); out.push(chosen());
  out`, ctx)));
"""
)

# ringDraw() or readingDraw() alone on the same document, for working out where each text's box falls: every text
# it drew, as [class, x, y, anchor, words with a tspan's own, whether it holds a tspan]; every lead, as [class, d];
# each stop's gate on the ring, as [its key, the angle it is turned to]; the words of the ring's facts; and the d of
# each stop sign's cap on the reading.
TEXTS = (
    RING[: RING.index("console.log(")]
    + r"""console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const all = n => [n, ...(n.kids || []).filter(k => k && typeof k === "object").flatMap(all)];
  const words = n => typeof n === "string" ? n : [n.textContent, ...(n.kids || []).map(words)].join("");
  const M = model(DATA), which = DATA.draw, fig = $(which + "-fig"), has = (e, c) => ((e.attrs && e.attrs.class) || "").split(" ").includes(c);
  if (which === "whr") ringDraw(M.whr, $, [], () => {}); else readingDraw(M.rdg, $, []);
  ({ texts: all(fig).filter(e => e.tag === "text").map(e => [e.attrs.class || "", +e.attrs.x, +e.attrs.y,
       e.attrs["text-anchor"] || "start", words(e), e.kids.some(k => k && k.tag === "tspan")]),
     leads: all(fig).filter(e => e.tag === "path" && has(e, "lead")).map(e => [e.attrs.class, e.attrs.d]),
     gates: all(fig).filter(e => /^s\\d+$/.test(e.attrs["data-k"] || "")).map(e => [e.attrs["data-k"], parseFloat(/rotate\\(([-\\d.]+)/.exec(e.attrs.transform)[1])]),
     facts: words($("whr-facts")).replace(/\\s+/g, " "),
     caps: all(fig).filter(e => e.tag === "path" && has(e, "termcap")).map(e => e.attrs.d) })`, ctx)));
"""
)


def through(points, box):
    """Whether the polyline runs inside the box (its edges shrunk by half a pixel), sampled every half pixel."""
    x0, x1, y0, y1 = box[0] + 0.5, box[1] - 0.5, box[2] + 0.5, box[3] - 0.5
    for (ax, ay), (bx, by) in itertools.pairwise(points):
        n = max(1, int(max(abs(bx - ax), abs(by - ay)) * 2))
        for k in range(n + 1):
            px, py = ax + (bx - ax) * k / n, ay + (by - ay) * k / n
            if x0 < px < x1 and y0 < py < y1:
                return True
    return False


def crossing(a, b):
    """Whether two polylines cross."""

    def turn(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    for p1, p2 in itertools.pairwise(a):
        for q1, q2 in itertools.pairwise(b):
            d1, d2 = turn(q1, q2, p1), turn(q1, q2, p2)
            d3, d4 = turn(p1, p2, q1), turn(p1, p2, q2)
            if d1 * d2 < 0 and d3 * d4 < 0:
                return True
    return False


def ring_nothing_closed():
    """ring_data_left with no Day closed: the work stands before Day 1, at the top of the ring, beside the first
    phase's name."""
    data = ring_data_left()
    for d in data["days"]:
        d["status"] = "ready"
    data["score"]["days"] = {}
    data["where_ring"] = load("spec_drift_views", "spec_drift_views.py").where_ring(data)
    return data


def text_box(t, per):
    """A text's box, by a rough width of `per` px a character, as the page estimates it: (x0, x1, y0, y1)."""
    _, x, y, anchor, words, _ = t
    w = len(words) * per
    x0 = x - w if anchor == "end" else x - w / 2 if anchor == "middle" else x
    return (x0, x0 + w, y - 10, y + 4)


def overlapping(boxes):
    """The pairs of boxes that overlap, as their words, sorted."""
    out = []
    for i, (a, wa) in enumerate(boxes):
        for b, wb in boxes[i + 1 :]:
            if a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]:
                out.append(sorted([wa, wb]))
    return sorted(out)


def ring_data_left():
    """The live plan's shape: twenty Days in five phases, stops after Days 2, 8 and 14 lifted and after Day 18 ahead,
    Days 1 to 15 closed and the work between Days 15 and 16. The stop after Day 14 then falls on the ring's left
    side, just under where the work stands."""
    data = ring_data()
    phases = [([1, 2], 2, True), (list(range(3, 9)), 8, True), (list(range(9, 15)), 14, True)]
    phases += [([15, 16, 17, 18], 18, False)]
    rows = [
        {"phase": p, "days": ds, "stop": s, "lifted": up, "from_day": None, "cut": False}
        for p, (ds, s, up) in enumerate(phases)
    ]
    rows.append(
        {"phase": 4, "days": [], "stop": None, "lifted": False, "from_day": 19, "cut": False}
    )
    kinds = [
        {"number": n, "kind": k, "title": "t"} for n, k in enumerate(("spec", "code", "close"))
    ]
    data["days"] = [
        {
            "day": n,
            "status": "done",
            "phase": next(p for p, (ds, _, _) in enumerate(phases) if n in ds),
            "title": f"Day {n}",
            "criteria": {"total": 2, "ticked": 2},
            "prs": kinds,
        }
        for n in range(1, 16)
    ]
    data["order"] = list(range(1, 19))
    data["criteria_index"] = []
    data["now"]["stop_after"] = 18
    data["now"]["next_step"] = "Day 16: write its day spec (plan.md lists it, specs/ has none)"
    names = ["The dry run", "Level 1: the driver starts steps, the maintainer merges"]
    names += ["Level 2: the driver merges", "Level 3: phases chain", "The Telegram remote"]
    data["meta"]["phases"] = names
    data["meta"]["where"] = {"rows": rows, "names": {}}
    data["score"]["days"] = {
        str(n): {"score": 90.0, "low": "proof", "parts": [{"key": "proof", "name": "Proven"}]}
        for n in range(1, 16)
    }
    data["where_ring"] = load("spec_drift_views", "spec_drift_views.py").where_ring(data)
    return data


class WhereRingTest(unittest.TestCase):
    """where_ring(): the plan as a ring, one segment per Day, as the ring draws it."""

    def ring(self, data=None):
        return load("spec_drift_views", "spec_drift_views.py").where_ring(data or ring_data())

    def test_the_ring_counts_the_days_closed_and_left_to_the_stop(self):
        w = self.ring()
        self.assertEqual((w["closed"], w["numbered"], w["left"], w["stop"]), (2, 4, [3, 4], 4))
        self.assertEqual((w["built"], w["written"]), (3, 4))
        slots = [(s["k"], s["state"]) for s in w["slots"]]
        expected = [
            ("d1", "done"),
            ("d2", "open"),
            ("d3", "next"),
            ("d4", "planned"),
            ("stub2", "stub"),
        ]
        self.assertEqual(slots, expected)
        self.assertEqual([(g["k"], g["passed"]) for g in w["gates"]], [("s2", True), ("s4", False)])
        self.assertEqual(w["now"], {"between": [2, 3], "day": None, "slot": 1})
        self.assertEqual(w["boxes"], [{"day": 2, "ticked": 1, "total": 2, "ids": ["C2.2"]}])

    def test_a_day_with_a_spec_that_has_not_closed_is_not_counted_closed(self):
        data = ring_data()
        data["days"][1]["status"] = "in progress"
        self.assertEqual(self.ring(data)["closed"], 1)

    def test_a_day_says_its_promises_its_pull_requests_and_its_score(self):
        w = self.ring()
        d1 = w["slots"][0]
        self.assertEqual((d1["ticked"], d1["total"], d1["score"], d1["low"]), (2, 2, 92, "proven"))
        self.assertEqual(d1["prs"], {"n": 3, "code": 1, "spec": 1, "close": 1})
        self.assertEqual(
            (w["score"], w["lo"], w["hi"]), (90, {"day": 2, "n": 80}, {"day": 1, "n": 92})
        )
        phases = [(p["k"], p["closed"], p["total"]) for p in w["phases"]]
        self.assertEqual(phases, [("p0", 2, 2), ("p1", 0, 2), ("p2", 0, 0)])

    def test_no_phase_rows_draw_no_ring(self):
        data = ring_data()
        data["meta"]["where"] = {"rows": [], "names": {}}
        self.assertIn("empty", self.ring(data))


class ReadingTest(unittest.TestCase):
    """reading(): every merge in order as a strand, the Days as blocks, the merges between them as stretches, and the
    hand-offs as arcs, as graph 1's reading draws it."""

    def reading(self):
        return load("spec_drift_views", "spec_drift_views.py").reading(ring_data())

    def test_the_merges_no_day_owns_are_stretches_between_the_days(self):
        r = self.reading()
        strand = [x.get("iv", x.get("m")) for x in r["strand"]]
        self.assertEqual(strand, [[0], 1, [2], 3, 4, [5, 6, 7], 8, 9, 10, 11, [12]])
        self.assertEqual((r["stretches"], r["between"], r["merges"]), (4, 6, 13))
        self.assertEqual(r["between_kinds"], {"origin": 1, "other": 4, "spec": 1})
        self.assertEqual([m["k"] for m in r["m"][:3]], ["origin", "spec", "other"])
        whose = [r["m"][i]["w"] for i in (0, 1, 2, 5)]
        self.assertEqual(
            whose,
            [
                "before Day 1",
                "Day 1",
                "outside any Day, merged while Day 1 was open",
                "outside any Day, merged after Day 1 closed",
            ],
        )
        self.assertEqual(r["m"][9]["g"], [["C1.2", "hold", 1]])

    def test_a_days_main_span_and_its_strays(self):
        days = {d["day"]: d for d in self.reading()["days"]}
        self.assertEqual(
            (days[1]["main"], days[1]["strays"], days[1]["frags"]), ([1, 4], [[9, 9]], 3)
        )
        self.assertEqual(
            (days[2]["main"], days[2]["strays"], days[2]["frags"]), ([10, 11], [[8, 8]], 2)
        )
        self.assertEqual((days[2]["ticked"], days[2]["total"]), (1, 2))

    def test_hand_offs_open_and_closed_the_numbered_open_ones_and_the_days_ahead(self):
        r = self.reading()
        arcs = [(h["o"], h["c"], h["how"], h["w"]) for h in r["h"]]
        self.assertEqual(
            arcs,
            [
                (4, 8, "picked", None),
                (4, None, None, 3),
                (11, None, None, 4),
                (0, 4, "lapsed", None),
            ],
        )
        self.assertEqual((r["open"], r["numbered"]), (2, 1))
        self.assertEqual(r["opens"], [{"h": 2, "id": "H2.1", "to": 4, "pr": 11, "x": "a hand-off"}])
        ahead = [(a["day"], a["n"], a["w"]) for a in r["ahead"]]
        self.assertEqual(ahead, [(3, "the third", ["unnumbered"]), (4, "the fourth", ["H2.1"])])
        self.assertEqual(r["gap"], [{"id": "C2.2", "d": 2, "at": 11, "x": "C2.2 never built"}])
        self.assertEqual(r["lifted"], [{"day": 2, "at": 11, "between": 1}])
        self.assertEqual(r["stop"], {"day": 4, "name": "the fourth"})


@unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
class RingAndReadingPageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global reconcile
        reconcile = load("dashboard_reconcile", "dashboard-reconcile.py")

    def drawn(self, data, script=RING):
        out = subprocess.run(
            ["node", "-e", script, reconcile.SCRIPT],
            input=json.dumps(data),
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(out.returncode, 0, out.stderr[:600])
        return json.loads(out.stdout)

    def test_the_ring_says_which_day_is_chosen_on_that_days_segment(self):
        # a Day chosen on the page's buttons is dimmed around on the ring, which a screen reader cannot see: its
        # segment says it is the current one, and no other does
        data = demo_data.demo()
        days = sum(1 for s in data["where_ring"]["slots"] if s.get("day") is not None)
        self.assertEqual(self.drawn(data, RING_DAY), [[], ["d2"], days, []])

    def test_the_ring_and_the_reading_draw_a_mark_for_each_day_gate_merge_stretch_and_hand_off(
        self,
    ):
        data = demo_data.demo()
        w, r, drawn = data["where_ring"], data["reading"], self.drawn(data)
        ring = {
            "segs": len(w["slots"]),
            # a stop passed is a gate standing open, in two halves
            "gates": sum(2 if g["passed"] else 1 for g in w["gates"]),
            "arcs": len(w["phases"]),
            "pins": 1,
            "boxes": len(w["boxes"]),
        }
        # one mark at a time, so a failure names the mark in a short line
        for k, want in ring.items():
            self.assertEqual((k, drawn["whr"][k]), (k, want))
        self.assertEqual(sorted(drawn["whr"]), sorted(ring))
        self.assertGreater(drawn["whr"]["gates"], 0)
        cells = sum(1 for x in r["strand"] if "m" in x)
        q = sum(len(m["g"]) for m in r["m"]) + len(r["gap"])
        marks = {
            "cells": cells,
            "ivs": r["stretches"],
            "arcs": len(r["h"]),
            "open": r["open"],
            "num": r["numbered"],
            "q": q,
            "gap": len(r["gap"]),
            "ahead": len(r["ahead"]),
            "opens": len(r["opens"]),
        }
        for k, want in marks.items():
            self.assertEqual((k, drawn["rdg"][k]), (k, want))
        self.assertEqual(sorted(drawn["rdg"]), sorted(marks))
        self.assertGreater(drawn["rdg"]["arcs"], 0)

    def test_every_closed_hand_off_is_drawn_always_and_a_pointer_or_a_day_only_lights_some(self):
        # the mockup's form: no rule hides a closed arc until it is lit; pointing dims the others, a Day dims those
        # not of it, and the hint under the picture says nothing of drawing them only then
        page = os.path.join(ROOT, "docs", "dashboard")
        with open(os.path.join(page, "dashboard.css"), encoding="utf-8") as f:
            css = f.read()
        with open(os.path.join(page, "index.html"), encoding="utf-8") as f:
            html = f.read()
        hides = re.findall(r"#rdg[^{}]*\.ho[^{}]*\{[^}]*display:\s*none", css)
        self.assertEqual(hides, [])
        self.assertIn("#rdg .fig.foc .ho:not(.lit){opacity:.12}", css)
        self.assertNotIn("drawn only then", html)

    def test_the_ring_and_the_reading_reconcile_with_the_days_counted_and_the_hand_off_ledger(self):
        data = demo_data.demo()
        m = reconcile.model(data)
        agree, line = reconcile.ring_line(m, data)
        self.assertTrue(agree, line)
        self.assertRegex(
            line,
            r"^where we are: ring \d+ of \d+ Days closed, \d+ of \d+ promises built \| "
            r"counted from the data: \d+ of \d+ Days, look-ahead \d+ of \d+: agree$",
        )
        agree, line = reconcile.reading_line(m)
        self.assertTrue(agree, line)
        self.assertRegex(
            line,
            r"^reading: \d+ arcs, \d+ open, \d+ numbered \| "
            r"look-ahead \d+ hand-offs, \d+ open, \d+ numbered: agree$",
        )

    def test_no_label_beside_the_ring_overlaps_another_or_the_ring(self):
        # the ring's labels at its sides (each line of them) clear of the disc, of each other and of the phase names
        # along its top (the texts with a tspan); the disc runs out to the outer edge of the phase arcs: radius 146,
        # half of a 3.5 px stroke more. With nothing closed the work stands at the top, beside the first phase's name.
        for name, data in (("left", ring_data_left()), ("top", ring_nothing_closed())):
            texts = self.drawn(dict(data, draw="whr"), TEXTS)["texts"]
            classes = ("t-gate", "t-now", "t-ph", "t-sub")
            side = [t for t in texts if t[0] in classes and t[3] in ("start", "end") and not t[5]]
            self.assertGreater(len(side), 6)
            boxes = [(text_box(t, 6.3), t[4]) for t in side]
            inside = []
            for (x0, x1, y0, y1), words in boxes:
                dx, dy = max(x0 - 280, 0, 280 - x1), max(y0 - 168, 0, 168 - y1)
                if dx * dx + dy * dy < 148 * 148:
                    inside.append(words)
            tops = [(text_box(t, 6.3), t[4]) for t in texts if t[5]]
            self.assertEqual(len(tops), 2)
            near = [
                p
                for p in overlapping(boxes + tops)
                if not all(w in [t[4] for t in texts if t[5]] for w in p)
            ]
            self.assertEqual((name, sorted(inside), near), (name, [], []))

    def test_a_stops_label_keeps_a_lead_to_its_gate_wherever_it_went(self):
        # a gate stands turned to its angle, its label's lead ends 155 px out from the ring's middle along it
        got = self.drawn(dict(ring_data_left(), draw="whr"), TEXTS)
        self.assertEqual(sorted(k for k, _ in got["gates"]), ["s14", "s18", "s2", "s8"])
        ends = [path_points(d)[-1] for _, d in got["leads"]]
        missing = []
        for k, a in got["gates"]:
            px, py = 280 + 155 * math.sin(math.radians(a)), 168 - 155 * math.cos(math.radians(a))
            if not any(abs(x - px) < 0.2 and abs(y - py) < 0.2 for x, y in ends):
                missing.append(k)
        self.assertEqual((len(got["leads"]), sorted(missing)), (4, []))

    def test_the_rings_score_says_the_days_own_scores_average_apart(self):
        data = dict(ring_data_left(), draw="whr")
        data["score"] = dict(data["score"], days_mean=87)
        facts = self.drawn(data, TEXTS)["facts"]
        said = "Score so far90 of 100, the finished Days together; their own scores average 87"
        self.assertEqual((facts.count("average"), said in facts), (1, True))
        del data["score"]["days_mean"]
        facts = self.drawn(data, TEXTS)["facts"]
        said = "Score so far90 of 100, the finished Days together"
        self.assertEqual((facts.count("average"), said in facts), (0, True))

    def test_the_labels_over_the_readings_right_end_do_not_overlap(self):
        # ring_data's stop after Day 2 was lifted at the merge just before today's
        data = ring_data()
        views = load("spec_drift_views", "spec_drift_views.py")
        data["where_ring"], data["reading"] = views.where_ring(data), views.reading(data)
        self.assertEqual(data["reading"]["lifted"][0]["at"], len(data["rows"]) - 2)
        self.assertEqual(overlapping(self.top_labels(data)[0]), [])

    def top_labels(self, data):
        """The reading's top labels as [(box, words)], and its leads as [(words of the label it starts at, its
        corners)]: a lead belongs to the label whose box its first corner touches."""
        got = self.drawn(dict(data, draw="rdg"), TEXTS)
        top = [t for t in got["texts"] if "t-top" in t[0].split()]
        boxes = [(text_box(t, 6.4 if "strong" in t[0] else 6.0), t[4]) for t in top]
        leads = []
        for _, d in got["leads"]:
            pts = path_points(d)
            (x, y), whose = pts[0], None
            for (x0, x1, y0, y1), words in boxes:
                if x0 - 3 <= x <= x1 + 3 and y0 - 1 <= y <= y1 + 6:
                    whose = words
            leads.append((whose, pts))
        return boxes, leads

    def reading_data(self, lifted=()):
        """ring_data's reading, with more stops lifted at the merges given (a Day each, counted down from 9)."""
        data = ring_data()
        views = load("spec_drift_views", "spec_drift_views.py")
        data["where_ring"], data["reading"] = views.where_ring(data), views.reading(data)
        data["reading"]["lifted"] += [
            {"day": 9 - k, "at": at, "between": 0} for k, at in enumerate(lifted)
        ]
        return data

    def test_every_label_over_the_reading_keeps_a_lead_and_none_runs_through_another(self):
        # ring_data's stop after Day 2 lifted at the merge before today's, and a crowded one: one more lifted two
        # merges before that. Each label has one lead from its own box; no lead runs through another label or
        # crosses another lead; the next stop's label stands on the upper row, at the right edge, over today's.
        for name, data in (("plain", self.reading_data()), ("crowded", self.reading_data([9]))):
            boxes, leads = self.top_labels(data)
            mine = sorted(w for w, _ in leads)
            self.assertEqual(
                (name, len(mine), mine == sorted(w for _, w in boxes)), (name, len(boxes), True)
            )
            through_other = sorted(
                [w, words]
                for w, pts in leads
                for box, words in boxes
                if words != w and through(pts, box)
            )
            crossed = sorted(
                sorted([a[0], b[0]])
                for i, a in enumerate(leads)
                for b in leads[i + 1 :]
                if crossing(a[1], b[1])
            )
            self.assertEqual((name, through_other, crossed), (name, [], []))
            stop = next(b for b, w in boxes if w.startswith("the next stop"))
            today = next(b for b, w in boxes if w.startswith("today"))
            self.assertEqual((name, stop[3] <= today[2], round(stop[1])), (name, True, 1238))

    def test_crowded_labels_over_the_reading_stay_near_their_marks(self):
        # two lifted stops and today within three merges: one goes up a row rather than far along one; each label's
        # lead runs at most 170 px along, but the next stop's, whose label ends at the right edge
        boxes, leads = self.top_labels(self.reading_data([9]))
        near = [(w, p) for w, p in leads if not w.startswith("the next stop")]
        far = sorted(w for w, pts in near if abs(pts[0][0] - pts[-1][0]) > 170)
        rows = sorted({round(b[2]) for b, w in boxes if not w.startswith("the next stop")})
        self.assertEqual((far, len(rows)), ([], 2))

    def full_strand(self, later_phase):
        # ring_data with 40 more merges of Day 2, so the strand fills the picture; [the cap's right end, the next
        # stop's label]. Without the phase that has no number yet the cap ends 4 px short of the picture's right
        # edge, as on the real page; with it, that phase's 56 px stand between the cap and the edge.
        data = ring_data()
        if not later_phase:
            data["meta"]["where"]["rows"] = data["meta"]["where"]["rows"][:2]
        last = data["look_ahead"]["columns"][-1]
        for i in range(len(data["rows"]), len(data["rows"]) + 40):
            data["rows"].append(
                dict(data["rows"][-1], i=i, pr=i, title=f"PR {i}", kind="code", own_day=2)
            )
            data["look_ahead"]["columns"].append(dict(last, pr=i, got=[]))
        views = load("spec_drift_views", "spec_drift_views.py")
        data["where_ring"], data["reading"] = views.where_ring(data), views.reading(data)
        got = self.drawn(dict(data, draw="rdg"), TEXTS)
        self.assertEqual(len(got["caps"]), 1)
        stop = [t for t in got["texts"] if t[4].startswith("the next stop")]
        self.assertEqual(len(stop), 1)
        return float(re.match(r"M([-\d.]+)", got["caps"][0]).group(1)) + 18, stop[0]

    def test_the_next_stops_label_ends_with_its_sign_at_the_pictures_right_end(self):
        cap_end, stop = self.full_strand(later_phase=False)
        self.assertEqual(cap_end, 1234.0)
        self.assertEqual((stop[3], float(stop[1])), ("end", cap_end))

    def test_the_next_stops_label_stays_at_the_edge_when_a_later_phase_stands_past_its_sign(self):
        # the sign is 60 px from the edge, the later phase between them: the label keeps the edge, over that phase
        cap_end, stop = self.full_strand(later_phase=True)
        self.assertEqual(cap_end, 1178.0)
        self.assertEqual((stop[3], float(stop[1])), ("end", 1238.0))

    def test_a_hand_off_quoting_a_script_tag_stays_text_in_the_page_and_in_the_pointer_box(self):
        data = ring_data()
        text = "<!-- PROJECT: x --> a second `<script>` </script>"
        data["look_ahead"]["hand_offs"][0]["text"] = text
        views = load("spec_drift_views", "spec_drift_views.py")
        data["where_ring"], data["reading"] = views.where_ring(data), views.reading(data)
        page = load("spec_drift", "spec-drift.py").build(json.dumps(data))
        lines = re.findall(r"^window\.SPEC_DRIFT = (.*);$", page, re.MULTILINE)
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0].count("<"), 0)
        self.assertEqual(json.loads(lines[0])["reading"]["h"][0]["x"], text)
        self.assertEqual(page.count("window.SPEC_DRIFT = "), 1)
        self.assertEqual(self.drawn(data)["tip"]["q"], text)


if __name__ == "__main__":
    unittest.main()
