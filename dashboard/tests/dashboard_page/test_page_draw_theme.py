"""Graph 12's bar as the page draws it, and the light or dark switch."""

import re
import shutil
import unittest

from page_harness import FLIP, PLAN_BAR, data, node, nodes, page_script, read, texts


@unittest.skipUnless(shutil.which("node"), "needs node to draw the page's plan bar")
class DrawTest(unittest.TestCase):
    """What graph 12's bar draws, read from the nodes planBar() puts in its box."""

    # Eight commitments under one long section (40 px wide), one under a short one (5 px), and six added later (30 px).
    PLAN = dict(reference="x", quotes=0, unlined=[], rewrites=[], said={}, links={}, commitments=[
        *[dict(id=f"P0{i}", short=f"P{i}", section="A long section name that cannot fit", owner_day=None, rule=False, change=None, text="t.")
          for i in range(1, 9)],
        dict(id="P09", short="Late", section="Narrow", owner_day=3, rule=False, change=None, text="t."),
        *[dict(id=f"N0{i}", short=f"N{i}", section="Later", owner_day=None, rule=False, change=None, text="t.") for i in range(1, 7)]])

    def box(self):
        return node(PLAN_BAR, data(plan=self.PLAN))

    def labels(self, box):
        """The section labels: the text nodes at the font size they are drawn at."""
        return [n for n in nodes(box) if n["tag"] == "text" and n["attrs"].get("style") == "font-size:10.5px"]

    def test_graph_12_folds_its_key_under_a_summary_after_the_show_only_chips(self):
        kids = self.box()["kids"]
        self.assertEqual([(k["tag"], k["attrs"].get("class")) for k in kids], [("div", "pc-chiprow"), ("details", "pc-key"), ("div", "scroll-x")])
        key = next((k for k in kids if k["tag"] == "details"), {"kids": []})
        self.assertIn("Key: what each colour and sign means", texts(key))
        self.assertEqual(len([k for k in key["kids"] if isinstance(k, dict) and k["attrs"].get("class") == "pc-legend"]), 4)

    def test_graph_12_draws_the_added_commitments_section_label_under_the_added_arm(self):
        # each section's label in the plan's order, and the added arm's own one stands on that arm's bracket
        box = self.box()
        labels = self.labels(box)
        self.assertEqual([n["text"] for n in labels], ["A long section name that cannot fit", "Narrow", "Later"])
        brackets = [n["attrs"] for n in nodes(box) if n["tag"] == "line" and n["attrs"].get("stroke-width") == "1.5"]
        self.assertEqual(len(brackets), 3)
        foot = float(re.match(r"translate\(([-\d.]+) ", labels[-1]["attrs"]["transform"]).group(1))
        self.assertEqual(float(brackets[-1]["x1"]) <= foot <= float(brackets[-1]["x2"]), True)

    def test_graph_12_draws_every_section_label_slanted_and_whole_with_its_name_in_a_title(self):
        box = self.box()
        labels = self.labels(box)
        # slanted as the gene slants its own, so a narrow section keeps its name too; none is near the gene's cut at 38
        self.assertEqual([n["text"] for n in labels], ["A long section name that cannot fit", "Narrow", "Later"])
        self.assertEqual([[k["text"] for k in n["kids"] if isinstance(k, dict) and k["tag"] == "title"] for n in labels],
                         [["A long section name that cannot fit"], ["Narrow"], ["Later"]])
        self.assertEqual([(n["attrs"].get("transform") or "").endswith("rotate(-52)") for n in labels], [True, True, True])
        # Each group still has its tick: the two plan sections and the added one.
        self.assertEqual(len([n for n in nodes(box) if n["tag"] == "line" and n["attrs"].get("stroke-width") == "0.75"]), 3)

    def test_graph_12_draws_a_later_commitment_as_a_dotted_outline(self):
        outlines = [n["attrs"]["stroke-dasharray"] for n in nodes(self.box()) if n["tag"] == "rect" and "stroke-dasharray" in n["attrs"]]
        self.assertEqual(outlines, ["1 1.2"])

    def test_graph_12_legend_names_the_later_stripe_and_keeps_the_safety_check_apart_from_no_criterion(self):
        drawn = texts(self.box())
        for words in ["no criterion yet, owned by a later Day", "safety check (Plan: none, a row mark)", "no criterion names it (a stripe of the bar)"]:
            self.assertIn(words, drawn)


class ThemeTest(unittest.TestCase):
    def test_the_switch_flips_what_shows_the_saved_choice_first_then_the_systems(self):
        cases = [[None, False], [None, True], ["dark", False], ["light", True], ["junk", True]]
        self.assertEqual(node(FLIP, cases), ["dark", "light", "light", "dark", "light"])

    def test_the_header_has_the_switch_and_the_page_wires_it_before_it_draws(self):
        self.assertIn('<button type="button" class="theme" id="theme" aria-pressed="false">Dark mode</button>', read("index.html"))
        start = re.search(r"function start\(\) \{(.*?)\n\}", page_script(), re.S).group(1)
        self.assertEqual(start.strip().splitlines()[0], "themeToggle();")


if __name__ == "__main__":
    unittest.main()
