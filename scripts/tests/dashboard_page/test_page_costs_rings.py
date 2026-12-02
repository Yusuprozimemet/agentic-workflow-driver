"""Graph 8 as an energy budget and graph 9 as growth rings, drawn by the page."""

import re
import unittest

from page_harness import data, demo_data, node, page_script, read, texts, views


# atpDraw() and rngDraw() on the model of the data from stdin, on a document that keeps every node it is given: how
# many marks of each kind they drew, their words, the banner, and openFolds() on a link into a fold.
ATP_RNG = r"""
const fs = require("fs"), vm = require("vm"), els = {};
const node = tag => { const n = { tag, attrs: {}, kids: [], style: {}, hidden: false, textContent: "", open: false, parentNode: null,
  classList: { add(c) { n.attrs.class = ((n.attrs.class || "") + " " + c).trim(); }, remove() {}, toggle() {}, contains() { return false; } },
  setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return this.attrs[k]; }, appendChild(c) { this.kids.push(c); return c; },
  append(...c) { this.kids.push(...c); }, replaceChildren(...c) { if (c.some(Array.isArray)) throw new Error("replaceChildren() given an array: a browser writes it as text"); this.kids = c; }, addEventListener() {}, scrollIntoView() { n.scrolled = true; } };
  Object.defineProperty(n, "className", { set(v) { n.attrs.class = v; }, get() { return n.attrs.class || ""; } });
  return n; };
const document = { createElementNS: (ns, tag) => node(tag), createElement: node, addEventListener() {}, getElementById: id => els[id] || null };
const $ = id => els[id] || (els[id] = node(id));
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")), document, $ });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const all = n => [n, ...(n.kids || []).filter(k => k && typeof k === "object").flatMap(all)];
  const is = (root, sel) => all(root).filter(e => sel.every(c => ((e.attrs && e.attrs.class) || "").split(" ").includes(c))).length;
  const words = n => typeof n === "string" ? n : [n.textContent, ...(n.kids || []).map(words)].join(" ");
  const keyed = (root, re) => all(root).filter(e => e.attrs && re.test(e.attrs["data-k"] || "")).length;
  const M = model(DATA), days = [];
  const drew = k => !M[k].error && !M[k].empty;
  if (drew("atp")) atpDraw(M.atp, $, days);
  if (drew("rng")) rngDraw(M.rng, $, days);
  const a = $("atp-fig"), r = $("rng-fig");
  // a link into a fold: the details around it open, and it is scrolled to
  const fold = document.createElement("details"), inner = document.createElement("div"), target = document.createElement("div");
  fold.tagName = "DETAILS"; inner.tagName = "DIV"; target.tagName = "DIV"; inner.parentNode = fold; target.parentNode = inner;
  openFolds(target);
  ({ atp: { drew: drew("atp"), error: M.atp.error || null, cols: is(a, ["b", "col"]), beads: is(a, ["q"]), rails: is(a, ["rail"]), pills: is(a, ["pill"]),
            parts: [0, 1, 2, 3, 4, 5].map(i => is(a, ["q", "p" + i])), avg: is(a, ["avgl"]), share: $("atp-share").kids.map(k => k.attrs.class),
            words: [a, $("atp-figs"), $("atp-bought"), $("atp-key"), $("atp-finds"), $("atp-round"), $("atp-split")].map(words).join(" ").replace(/\\s+/g, " ") },
     rng: { drew: drew("rng"), error: M.rng.error || null, days: keyed(r, /^d\\d+$/), outside: keyed(r, /^o\\d+$/), sides: keyed(r, /^(all|out)$/),
            hatched: is(r, ["b", "out"]), leads: is(r, ["lead"]), words: [r, $("rng-figs"), $("rng-finds")].map(words).join(" ").replace(/\\s+/g, " ") },
     missing: M.head.missing, onDay: days.length, fold: [fold.open, !!target.scrolled] })`, ctx)));
"""


# rngDraw() on the same document: every word it set in the figure, with its x, y and anchor, and the path of every lead.
RNG_TEXTS = ATP_RNG[:ATP_RNG.index("console.log(")] + r"""console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const all = n => [n, ...(n.kids || []).filter(k => k && typeof k === "object").flatMap(all)];
  rngDraw(model(DATA).rng, $, []);
  ({ texts: all($("rng-fig")).filter(e => e.tag === "text").map(e => ({ w: [e.textContent, ...e.kids.map(k => k.textContent)].join(""),
       x: +e.attrs.x, y: +e.attrs.y, a: e.attrs["text-anchor"] || "start" })),
     leads: all($("rng-fig")).filter(e => e.attrs && e.attrs.class === "lead").map(e => e.attrs.d) })`, ctx)));
"""


def thin_rings():
    """Rings with Day 1 just wide enough for its head label and Day 2 too thin for one: Day 2's name goes under the
    strip, where the pith's and the bark's labels already are. Outside the Days, one thin ring and one wide."""
    def row(pr, own, kind, **work):
        w = dict.fromkeys(("spec", "context", "prod", "test", "tooling"), 0)
        w.update(work)
        return dict(pr=pr, own_day=own, kind=kind, work=w, date=f"2026-01-0{pr}", branch="")
    data = dict(rows=[row(1, 1, "code", prod=600), row(2, 2, "code", test=200), row(3, 3, "code", test=10000),
                      row(4, 4, "code", prod=10000), row(5, None, "other", tooling=30), row(6, None, "other", tooling=9000)],
                days=[dict(day=d, status="done", title=str(d)) for d in (1, 2, 3, 4)],
                now=dict(head="abc", last_pr=6, generated="2026-01-07T00:00+00:00"))
    return dict(data, rings=views.rings(data))


def word_box(t):
    """A word's box as the page estimates it: about 5.6 px a character, from 9 px above its baseline to 2 below."""
    width = 5.6 * len(t["w"])
    x0 = t["x"] - width if t["a"] == "end" else t["x"] - width / 2 if t["a"] == "middle" else t["x"]
    return (t["w"], x0, x0 + width, t["y"] - 9, t["y"] + 2)


class CostAndRingsPageTest(unittest.TestCase):
    """Graph 8 as an energy budget and graph 9 as growth rings, drawn by the page."""

    def test_the_budget_draws_a_column_for_each_day_a_block_for_each_part_between_them_and_a_column_for_each_date(self):
        data = demo_data()
        B, out = data["budget"], node(ATP_RNG, data)
        cols, atp = B["cols"], out["atp"]
        blocks = [c for c in cols["between"] if c["b"]]
        self.assertEqual((atp["drew"], atp["error"]), (True, None))
        self.assertEqual([c["label"] for c in blocks], ["dashboard", "tooling", "stayed on main"])
        self.assertEqual(atp["cols"], len(cols["date"]) + len(cols["day"]) + len(blocks))
        self.assertEqual(atp["beads"], 2 * B["beads"])
        # each part's beads: a Day's column and a block by Day, and its share of each date's column
        by_day = [sum(c["b"] for c in cols["day"])] + [sum(c["b"] for c in blocks if c["part"] == i) for i in range(1, 6)]
        self.assertEqual(atp["parts"], [by_day[i] + sum(c["pb"][i] for c in cols["date"]) for i in range(6)])
        self.assertEqual((atp["rails"], atp["avg"]), (0, 1))  # no rail past 150k any more; one line at the average Day
        self.assertEqual(atp["share"], ["p0", "p1", "p2", "p4"])  # the bar of shares: a piece for each part with dollars
        self.assertEqual(atp["pills"], len(B["pills"]))
        self.assertIn("one bead is $2 , rounded", atp["words"])
        self.assertIn("of tokens at list prices Not a bill", atp["words"])
        self.assertIn(f"${B['mean']:.2f} for a Day, on average Over {B['mean_over']} closed Days.", atp["words"])
        self.assertIn(f"${B['on_days']:.2f} {B['on_days_pct']}% on the Days", atp["words"])
        self.assertIn(f"${B['between']:.2f} {B['between_pct']}% between the Days Dashboard $", atp["words"])
        self.assertIn(f"Shared over the {B['closed']} closed Days, it is ${B['per_closed']:.2f} each.", atp["words"])
        self.assertEqual(out["onDay"], 2)  # each hooks into the page's Day buttons

    def test_with_no_day_closed_the_budget_has_no_average_and_draws_no_line(self):
        data = demo_data()
        for day in data["days"]:
            day["status"] = "active"
        data["budget"] = views.budget(data)
        atp = node(ATP_RNG, data)["atp"]
        self.assertEqual((atp["drew"], atp["error"], atp["avg"]), (True, None, 0))
        self.assertIn("– for a Day, on average No Day with a token row is closed yet.", atp["words"])
        self.assertNotIn("the average closed Day", atp["words"])

    def test_the_rings_draw_a_ring_for_each_day_and_for_the_work_beside_it(self):
        data = demo_data()
        R, out = data["rings"], node(ATP_RNG, data)
        self.assertEqual((out["rng"]["drew"], out["rng"]["error"]), (True, None))
        self.assertEqual((out["rng"]["days"], out["rng"]["outside"]), (len(R["days"]), len(R["outside"])))
        # work on no Day's branch: one thin ring and one wide one, both hatched, the thin one named under a lead
        def row(pr, own, kind, **work):
            w = dict.fromkeys(("spec", "context", "prod", "test", "tooling"), 0)
            w.update(work)
            return dict(pr=pr, own_day=own, kind=kind, work=w, date=f"2026-01-0{pr}", branch="")
        data = dict(rows=[row(1, 1, "code", prod=300, test=500), row(2, None, "other", tooling=900), row(3, 2, "code", test=40, spec=10),
                          row(4, None, "other", tooling=5)],
                    days=[dict(day=1, status="done", title="One"), dict(day=2, status="active", title="Two")],
                    now=dict(head="abc", last_pr=4, generated="2026-01-05T00:00+00:00"))
        out = node(ATP_RNG, dict(data, rings=views.rings(data)))["rng"]
        self.assertEqual((out["days"], out["outside"], out["sides"], out["hatched"]), (2, 2, 2, 3))
        self.assertGreaterEqual(out["leads"], 1)
        self.assertIn("at Day 2: 5", out["words"])
        self.assertIn("850 inside the 2 Days, 905 outside any Day", out["words"])

    def test_no_label_under_a_strip_of_rings_overlaps_another(self):
        texts = node(RNG_TEXTS, thin_rings())["texts"]
        low = next(t for t in texts if t["w"].startswith("Outside any Day"))["y"]
        for top, bottom in ((47 + 120, low - 9), (low + 120 + 37, 10000)):  # under the upper strip, under the lower
            boxes = [word_box(t) for t in texts if top < t["y"] < bottom]
            over = [(a[0], b[0]) for i, a in enumerate(boxes) for b in boxes[i + 1:] if a[1] < b[2] and b[1] < a[2] and a[3] < b[4] and b[3] < a[4]]
            self.assertEqual(over, [])
        # and the upper strip's labels stay clear of the lower strip's heading
        self.assertEqual([t["w"] for t in texts if 47 + 120 < t["y"] < low and t["y"] + 2 > low - 9], [])

    def test_a_lead_to_a_label_a_line_lower_is_not_drawn_through_the_words_above_it(self):
        # Day 2's label sits a line under the pith's: its lead runs down to it, and stops where the pith's words are
        drawn = node(RNG_TEXTS, thin_rings())
        boxes = [word_box(t) for t in drawn["texts"]]
        day2 = next(b for b in boxes if b[0] == "Day 2: 200")
        pith = next(b for b in boxes if b[0].startswith("pith"))
        self.assertGreaterEqual(day2[3], pith[4])  # a line lower: its words start under the pith's
        # the lead's strokes down from the bracket under the ring (the bracket itself is 3 px high)
        down = [(float(x), float(a), float(b)) for d in drawn["leads"] for x, a, b in re.findall(r"M([\d.]+) ([\d.]+) V([\d.]+)", d) if float(b) - float(a) > 3]
        self.assertEqual(len(down), 1)
        self.assertEqual(round(day2[3] - down[0][2], 1), 1.0)  # it ends 1 px above its own words
        self.assertEqual([w for w, x0, x1, y0, y1 in boxes for x, a, b in down if x0 <= x <= x1 and a < y1 and y0 < b], [])

    def test_without_token_usage_json_the_budget_is_not_drawn_and_the_banner_says_so(self):
        for source in (dict(branch="dashboard-data", commit="abc", at=None, absent=["token-usage.json"]),
                       dict(branch="dashboard-data", commit=None, at=None, absent=[])):
            data = demo_data()
            data["data"] = source
            data["budget"] = views.budget(data)
            out = node(ATP_RNG, data)
            self.assertEqual((out["atp"]["drew"], out["atp"]["cols"], out["atp"]["beads"]), (False, 0, 0))
            self.assertIn("The energy budget is not drawn.", out["missing"])
            self.assertTrue(out["rng"]["drew"])  # the rings need nothing from the data branch

    def test_a_link_to_a_folded_graph_opens_its_fold(self):
        self.assertEqual(node(ATP_RNG, demo_data())["fold"], [True, True])
        script = page_script()
        self.assertIn('addEventListener("hashchange", go)', script)
        # given the switch between the two pages, so that a link first turns to the page that holds its target
        self.assertRegex(script[script.index("function draw(M, DATA)"):], r"foldLinks\(\w+\);")


if __name__ == "__main__":
    unittest.main()
