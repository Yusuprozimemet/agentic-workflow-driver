"""The gel and the proteins, drawn by the page on the example data."""

import importlib.util
import os
import unittest

from page_harness import GEL_PRT, HERE, data, demo_data, node, page_script, read, spec


# protDraw() on the same document: where its group headings, cards, names and figures sit, and the figure's height.
PRT_GEO = GEL_PRT[:GEL_PRT.index("console.log(")] + r"""console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const all = n => [n, ...(n.kids || []).filter(k => k && typeof k === "object").flatMap(all)];
  protDraw(model(DATA).prt, $, []);
  const made = all($("prt-fig")), of = c => made.filter(e => e.attrs && e.attrs.class === c);
  ({ titles: of("t-grp").map(e => +e.attrs.y), boxes: of("tl").map(e => ({ y: +e.attrs.y, h: +e.attrs.height })),
     names: of("t-name").map(e => ({ x: +e.attrs.x, y: +e.attrs.y, lines: e.kids.length })), subs: of("t-sub").map(e => ({ x: +e.attrs.x, y: +e.attrs.y })),
     height: +$("prt-fig").attrs.viewBox.split(" ")[3] })`, ctx)));
"""


class GelAndProteinPageTest(unittest.TestCase):
    """The gel and the proteins, drawn by the page on the example data."""

    def test_the_gel_and_the_proteins_draw_a_mark_for_every_panel_lane_chain_and_cell(self):
        spec = importlib.util.spec_from_file_location("demo_data", os.path.join(HERE, "demo-data.py"))
        demo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(demo)
        data = demo.demo()
        G, P, out = data["gel"], data["protein"], node(GEL_PRT, data)
        ladder = sum((p["average"] is not None) + (p["kit"] is not None) for p in G["panels"])
        self.assertEqual(out["gel"], dict(pans=len(G["panels"]), lanes=len(G["panels"]) * len(G["days"]), ladder=ladder, figs=2 + len(G["kit"])))
        self.assertEqual(out["prt"]["prot"], len(P["chains"]))
        self.assertEqual(out["prt"]["cells"], P["written"])
        self.assertEqual(out["prt"]["rings"], len(P["chains"]))
        self.assertEqual(out["prt"]["runs"], sum(1 for c in P["chains"] if c["run"]))
        self.assertIn(f"{P['proven']} of {P['rechecked']} promises proven, of those re-checked", out["prt"]["figs"])
        outside = [x["id"] for c in P["chains"] for x in c["cells"] if x["state"] == "open"]
        self.assertTrue(outside)
        self.assertIn(f"{len(outside)} was written and not built ({', '.join(outside)})", out["prt"]["all"])
        self.assertEqual(out["onDay"], 2)  # each hooks into the page's Day buttons

    def test_the_proteins_say_how_many_promises_every_day_or_the_chosen_day_made(self):
        data = demo_data()
        P, said = data["protein"], node(GEL_PRT, data)["prt"]["said"]
        days = sorted({x["day"] for c in P["chains"] for x in c["cells"]})
        self.assertEqual(said[0], f"Every Day: {P['written']} promises, Days {days[0]} to {days[-1]}.")
        two = [(c["name"], sum(1 for x in c["cells"] if x["day"] == 2)) for c in P["chains"]]
        two = [(name, k) for name, k in two if k]
        self.assertEqual(said[1], f"Day 2: {sum(k for _, k in two)} promises, " + ", ".join(f"{k} in “{name}”" for name, k in two) + ".")

    def test_a_proteins_figures_sit_right_under_its_own_name(self):
        # the first chain's name wraps onto two lines and the second's, in the same row, does not: no empty line
        # between the second's name and its figures, as in the mockup
        data = demo_data()
        data["protein"]["chains"][0]["name"] = "A name long enough to wrap onto a second line"
        g = node(PRT_GEO, data)
        under = [(t["y"], t["x"], round(s["y"] - t["y"], 1), t["lines"]) for t in g["names"] for s in g["subs"] if s["x"] == t["x"] and 0 < s["y"] - t["y"] < 40]
        self.assertEqual([u[2:] for u in sorted(under)][:2], [(29.0, 2), (14.0, 1)])

    def test_a_group_heading_of_the_proteins_sits_clear_of_the_cards_above_it(self):
        g = node(PRT_GEO, demo_data())
        rows = sorted({(r["y"], r["y"] + r["h"]) for r in g["boxes"]})
        gaps = [round(title - max(b for t, b in rows if t < title), 1) for title in g["titles"][1:]]
        self.assertTrue(gaps)
        self.assertEqual([x for x in gaps if x < 28.5], [])  # the mockup's: 28.5 under the cards, 8.5 over the next

    def test_the_proteins_leave_no_blank_under_their_last_row(self):
        g = node(PRT_GEO, demo_data())
        self.assertLessEqual(g["height"] - max(r["y"] + r["h"] for r in g["boxes"]), 3)

    def test_the_gel_and_the_proteins_build_no_html_from_text(self):
        script = page_script()
        for name in ("function pointerBox", "function gelDraw", "function protDraw", "function prfDraw", "function atpDraw",
                     "function rngDraw", "function actDraw", "function openFolds", "function foldLinks"):
            body = script[script.index(name):]
            body = body[:body.index("\n}\n") if "\n}\n" in body else body.index("\r\n}\r\n")]
            self.assertNotIn("innerHTML", body, name)


if __name__ == "__main__":
    unittest.main()
