"""The table under graph 10 as the page draws it: a row a pull request, its red cells, its links. Needs node."""

import os
import re
import unittest

from page_harness import node, page_script, read, views

# prTimesShow() on the table from stdin, on a document that keeps every node it is given.
DRAW = r"""
const fs = require("fs"), vm = require("vm"), els = {};
const node = tag => ({ tag, attrs: {}, kids: [], hidden: false, textContent: "", setAttribute(k, v) { this.attrs[k] = String(v); },
  append(...c) { this.kids.push(...c); }, appendChild(c) { this.kids.push(c); return c; },
  replaceChildren(...c) { if (c.some(k => k == null || Array.isArray(k))) throw new Error("a browser writes it as text"); this.kids = c; },
  set className(v) { this.attrs.class = v; }, get className() { return this.attrs.class || ""; } });
const document = { createElement: node, createElementNS: (ns, t) => node(t), createTextNode: t => t, addEventListener() {}, getElementById: () => null };
const IN = JSON.parse(fs.readFileSync(0, "utf8")), logged = [];
const ctx = vm.createContext({ IN, document, console: { error: t => logged.push(t) }, $: id => els[id] || (els[id] = node(id)) });
const out = vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  prTimesShow(IN.table, $, IN.blob);
  const all = n => typeof n === "object" && n ? [n, ...n.kids.flatMap(all)] : [];
  const words = n => typeof n !== "object" ? String(n) : [n.textContent, ...n.kids.map(words)].join("");
  const N = all($("pr-times")), tag = t => N.filter(e => e.tag === t), cls = c => N.filter(e => (e.attrs.class || "").split(" ").includes(c));
  ({ words: words($("pr-times")), rows: cls("ptm-row").map(r => r.kids.map(words)), usual: cls("ptm-usual").map(r => r.kids.map(words)),
     head: tag("th").map(words), red: cls("ptm-red").map(words), why: cls("ptm-red").map(e => e.attrs.title),
     flags: cls("ptm-flags").flatMap(u => u.kids.map(words)), links: tag("a").map(a => a.attrs.href) })`, ctx);
console.log(JSON.stringify(Object.assign(out, { logged })));
"""


def row(number, **over):
    own = {"pre-push.py": 100, "session's own work": 30}
    return dict(dict(number=number, title=f"Change <{number}>", kind="code", lines=10, ci=200, rerun=0,
                     jobs={"Driver tests, shard 1": 90}, sessions=1, total=400, to_open=200, steps=own, own=own,
                     merged="2026-12-25T10:00:00Z"), **over)


def drawn(rows, blob="https://example.com/o/r/blob/main/"):
    return node(DRAW, dict(table=views.pr_times(rows) if rows is not None else None, blob=blob))


class PrTimesTableTest(unittest.TestCase):
    def test_a_row_each_with_its_red_cells_and_the_flag_in_words(self):
        out = drawn([row(437), row(438, ci=400)])
        self.assertEqual([r[0] for r in out["rows"]], ["#438", "#437"])
        self.assertTrue(all(len(r) == len(out["head"]) for r in out["rows"]))
        self.assertEqual(out["red"], ["1", "6:40"])
        self.assertEqual(out["why"], ["CI took 6:40, over its limit of 5:00"] * 2)
        self.assertEqual(out["flags"], ["#438CI took 6:40, over its limit of 5:00"])
        self.assertEqual([r[2] for r in out["rows"]], ["1", "too few yet"])
        self.assertEqual(out["logged"], [])

    def test_a_usual_row_for_each_kind(self):
        out = drawn([row(437), row(438), row(439), row(440, kind="spec")])
        self.assertEqual([u[0] for u in out["usual"]], ["usual, code", "usual, spec"])

    def test_it_links_each_pull_request_and_the_data_file(self):
        out = drawn([row(437)])
        self.assertIn("https://example.com/o/r/pull/437", out["links"])
        self.assertIn("https://example.com/o/r/blob/dashboard-data/docs/dashboard/pr-times.json", out["links"])
        self.assertEqual(drawn([row(437)], blob=None)["links"], [])

    def test_without_the_file_it_says_not_measured_yet(self):
        for rows in ([], None):
            out = drawn(rows)
            self.assertIn("Not measured yet", out["words"])
            self.assertEqual((out["rows"], out["logged"]), ([], []))

    def test_the_page_has_its_place_under_graph_10_and_draw_fills_it(self):
        html = read("index.html")
        act = re.search(r'<section class="graph" id="act">.*?</section>', html, re.S).group(0)
        self.assertLess(act.index('id="act-scroll"'), act.index('id="pr-times"'))
        self.assertLess(act.index('id="pr-times"'), act.index('id="act-under"'))  # not inside a closed fold
        self.assertIn("prTimesShow(DATA.pr_times, $, howBlob(DATA))", page_script())


if __name__ == "__main__":
    unittest.main()
