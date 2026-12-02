"""What index.html, the stylesheet (css/) and the script (js/) must hold, read as text."""

import importlib.util
import json
import os
import re
import unittest
from html.parser import HTMLParser

from page_harness import PAGE, ANCHORS, CARDS, EYEBROWS, FOLDED, FOLDS, GONE_IDS, HERE, boot, data, model, page_script, page_style, read, sd, spec, views


VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def page_tree():
    """index.html's elements by id: each a dict of its tag, attributes, children (elements and text) and parent."""
    ids, at = {}, [dict(tag=None, attrs={}, kids=[], up=None)]

    class Tree(HTMLParser):
        def handle_starttag(self, tag, attrs):
            e = dict(tag=tag, attrs=dict(attrs), kids=[], up=at[-1])
            at[-1]["kids"].append(e)
            if e["attrs"].get("id"):
                ids[e["attrs"]["id"]] = e
            if tag not in VOID:
                at.append(e)

        def handle_endtag(self, tag):
            while len(at) > 1 and at.pop()["tag"] != tag:
                pass

        def handle_data(self, data):
            at[-1].setdefault("text", []).append(data)

    Tree().feed(read("index.html"))
    return ids


def text_of(e):
    """The text inside an element, whitespace collapsed."""
    return " ".join(" ".join((e.get("text") or []) + [text_of(k) for k in e.get("kids", [])]).split())


class PageFilesTest(unittest.TestCase):
    """What index.html, the stylesheet (css/) and the script (js/) must hold, read as text."""

    def test_every_graph_has_its_plot_its_readout_and_its_exact_numbers_folded_under_it(self):
        html = read("index.html")
        for n in CARDS:
            section = re.search(rf'<(?:section class="graph"|div) id="g{n}">.*?</section>', html, re.S)
            self.assertIsNotNone(section, f"graph {n}")
            order = [section.group(0).index(f'id="g{n}-{part}"') for part in ("plot", "read", "table")]
            self.assertEqual(order, sorted(order), f"graph {n}")
            self.assertRegex(section.group(0), rf'<details class="exact"><summary>Exact numbers</summary>\s*(<p [^>]*>[^<]*</p>\s*)?<div class="scroll-x"><table id="g{n}-table">')
            self.assertIn(f'id="g{n}-read" aria-live="polite"', section.group(0))
        self.assertNotIn("<details open", html)

    def test_what_left_the_page_has_no_element_on_it(self):
        html = read("index.html")
        self.assertEqual([i for i in GONE_IDS if f'id="{i}"' in html], [])
        self.assertEqual(re.findall(r'id="([\w-]+-fold)"', html), FOLDS)

    def test_a_link_to_a_graph_that_left_lands_on_the_drawing_in_its_place(self):
        html = read("index.html")
        for section, ids in ANCHORS:
            body = re.search(rf'<section class="graph" id="{section}"[ >].*?</section>', html, re.S).group(0)
            self.assertEqual((section, [i for i in ids if f'<span class="anchor" id="{i}"></span>' in body]), (section, list(ids)))
        self.assertEqual(sorted(re.findall(r'id="(g[34589])"', html)), ["g3", "g4", "g5", "g8", "g9"])
        # out of the card's flex column, so an anchor adds no gap above the eyebrow
        css = page_style()
        rules = (r"(?m)^\.graph \{[^}]*position: relative", r"(?m)^\.graph > \.anchor \{[^}]*position: absolute")
        self.assertEqual([bool(re.search(rule, css)) for rule in rules], [True, True])

    def test_an_eyebrow_names_a_fold_only_where_one_is_under_it(self):
        html = read("index.html")
        eyebrow = lambda i: re.search(rf'<section class="graph" id="{i}"[ >].*?<p class="graph-n">([^<]*)</p>', html, re.S).group(1)  # noqa: E731
        self.assertEqual(eyebrow("rfx"), EYEBROWS["rfx"])
        self.assertEqual({i: eyebrow(i) for i in EYEBROWS}, EYEBROWS)
        self.assertEqual([i for i in ("rdg", "gel", "mrg", "prf", "act") if "folded below" not in eyebrow(i)], [])

    def test_the_sections_that_stand_alone_point_at_no_graph_folded_under_them(self):
        # what the ring, the proteins, the budget, the rings and the reflex arcs print: their markup and the function that draws each
        html, script, gone = read("index.html"), page_script(), r"folded (?:graph|below)|old (?:graphs?|tiles)|trust strip|graph \d+['’]s"
        said = []
        for section, draw in (("whr", "ringDraw"), ("prt", "protDraw"), ("atp", "atpDraw"), ("rng", "rngDraw"), ("rfx", "rfxDraw")):
            body = script[script.index(f"function {draw}("):]
            body = body[:body.index("\n}\n") if "\n}\n" in body else body.index("\r\n}\r\n")]
            markup = re.search(rf'<section class="graph" id="{section}"[ >].*?</section>', html, re.S).group(0)
            said += [(section, hit) for hit in re.findall(gone, markup)] + [(draw, hit) for hit in re.findall(gone, body)]
        self.assertEqual(said, [])
        # and nothing anywhere in the script credits a count to graph 3, 4 or 5, which are the proteins now
        self.assertEqual(re.findall(r"graph [345]['’]s \w+", script), [])
        self.assertEqual(re.findall(r"\w+ graph [345]\b", html), [])

    def test_no_graph_sits_inside_anything_collapsed(self):
        html = read("index.html")
        for plot in [f"g{n}-plot" for n in CARDS if n not in FOLDED] + ["mrg-scroll", "whr-scroll", "rdg-scroll", "gel-scroll", "prt-scroll",
                                                                             "prf-scroll", "atp-scroll", "rng-scroll", "act-scroll",
                                                                             "rfx-figs"]:
            self.assertIn(f'id="{plot}"', html, plot)
            before = html[:html.index(f'id="{plot}"')]
            self.assertEqual(before.count("<details"), before.count("</details>"), plot)
        for n in FOLDED:
            # each old card is a plain block, last in its graph's closed line: its own fold closes it
            fold = re.search(rf'<div class="mock-fold" id="g{n}-fold">\s*<details class="exact">.*?\n    </details>\n  </div>', html, re.S)
            self.assertIsNotNone(fold, f"graph {n}'s card")
            for part in ("plot", "read", "table"):
                self.assertIn(f'id="g{n}-{part}"', fold.group(0), f"graph {n}'s {part} is in its fold")
        # and drawn there, on the example data, as before it was folded
        spec = importlib.util.spec_from_file_location("demo_data", os.path.join(HERE, "demo-data.py"))
        demo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(demo)
        data = demo.demo()
        for n in FOLDED:
            g = model(data)[f"g{n}"]
            self.assertNotIn("error", g)
            self.assertGreater(len(g.get("merges") or g.get("rows") or g.get("bars") or g.get("dates") or []), 0, f"graph {n}")
        out = boot(data)
        self.assertEqual((out["error"], out["logged"]), (None, []))

    def test_what_graph_6_would_mislead_without_stays_visible_beside_it(self):
        # folded under the merge graph: what shows when its fold is opened
        section = re.search(r'<div id="g6">.*?\n  </div>', read("index.html"), re.S).group(0)
        visible = re.sub(r"<details.*?</details>", "", section, flags=re.S)
        self.assertIn("The angle matches names, not meaning", visible)
        self.assertIn('href="#cannot-see"', visible)
        self.assertIn('id="cannot-see"', read("index.html"))

    def test_the_page_says_what_a_day_and_a_date_are_and_keeps_the_two_words_apart(self):
        page = read("index.html")
        self.assertIn("<dt>Day</dt><dd>A numbered step of the plan", page)
        self.assertIn("<dt>Date</dt><dd>A calendar date", page)
        self.assertIn('id="words-took"', page)
        self.assertIn("<h2>Where does a date's time go, and who waits for whom?</h2>", page)
        self.assertIn("Dollars are API list prices, as in graph 8, and not what was paid.", page)
        # The plan's step is written "Day": a lower-case "a day" or "each day" would read as a calendar day.
        text = re.sub(r"<[^>]+>", " ", page)
        self.assertEqual(re.findall(r"\b(?:a|an|each|one|the|any|every|later|next|earlier) days?\b", text), [])

    # The front page, chapter by chapter: each graph's section and where its old card is folded (g1, g7, g6).
    FRONT = {"rdg": 0, "g1": 0, "cell": 1, "prf": 1, "g7": 1, "prt": 2, "g3": 2, "gene": 2, "mrg": 2, "g6": 2, "rfx": 3, "atp": 4, "g8": 4}
    FRONT_HEADS = ["Where is it going?", "What happens inside a Day?", "What can it do, and can it be trusted?", "Can it be left alone?",
                   "What does it take?"]
    BACK = {"gel": 0, "g2": 0, "g12": 1, "rng": 2, "g9": 2, "act": 2, "g10": 2, "fil": 3}
    BACK_HEADS = ["Is it on the plan's yardsticks?", "Do the specs follow the plan?", "Where did the work and the time go?",
                  "Where does each file belong?"]

    def chapters(self, part, heads, ids):
        """{id: the index of the chapter it sits under} in `part`, -1 for an id not in it."""
        starts = [part.find(f'<h2 class="chapter">{h}<small>') for h in heads]
        at = {n: (m.start() if (m := re.search(f'id="{n}"[ >]', part)) else -1) for n in ids}
        return {n: max((i for i, s in enumerate(starts) if -1 < s < a), default=-1) for n, a in at.items()}

    def test_the_front_page_holds_its_graphs_in_order_under_five_chapters(self):
        html = read("index.html")
        self.assertEqual(re.findall(r'<div class="view" id="(v-front|v-back)"', html), ["v-front", "v-back"])
        front = html[html.index('<div class="view" id="v-front"'):html.index('<div class="view" id="v-back"')]
        self.assertEqual(re.findall(r'<section class="graph(?: foot)?" id="([\w-]+)"[ >]', front),
                         ["rdg", "cell", "prf", "prt", "gene", "mrg", "rfx", "atp", "cannot-see"])
        self.assertEqual(re.findall(r'<h2 class="chapter">([^<]*)<small>', front), self.FRONT_HEADS)
        self.assertEqual(self.chapters(front, self.FRONT_HEADS, self.FRONT), self.FRONT)
        self.assertLess(front.index('id="atp"'), front.find('<div class="to-back">'))
        self.assertLess(front.find('<div class="to-back">'), front.index('id="cannot-see"'))
        for part in ("say", "ladder", "key", "plot", "read", "table"):
            self.assertIn(f'id="g1-{part}"', front)

    def test_the_back_page_holds_graphs_2_12_9_and_10_and_the_file_map_and_opens_on_a_button(self):
        html = read("index.html")
        self.assertEqual(re.findall(r'<div class="view" id="v-back" hidden>', html), ['<div class="view" id="v-back" hidden>'])
        back = html[html.index('<div class="view" id="v-back" hidden>'):html.index("<footer>")]
        self.assertEqual(re.findall(r'<section class="graph[^"]*" id="([\w-]+)"', back), ["gel", "g12", "rng", "act", "fil"])
        self.assertEqual(re.findall(r'<h2 class="chapter">([^<]*)<small>', back), self.BACK_HEADS)
        self.assertEqual(self.chapters(back, self.BACK_HEADS, self.BACK), self.BACK)
        # the switch in the header, and the way to the back page from the foot of the front one
        header = html[html.index("<header"):html.index("</header>")]
        self.assertEqual(re.findall(r'<button type="button" data-view="(\w+)" aria-pressed="(\w+)">', header), [("front", "true"), ("back", "false")])
        self.assertIn('<small id="back-n"></small>', header)
        to_back = re.findall(r'<div class="to-back">\s*<p>(\w+) more graphs[^<]*</p>\s*<button type="button" data-view="back">', html)
        self.assertEqual((to_back, len(re.findall(r'<section class="graph"', back))), (["Five"], 5))

    def test_graph_11_is_a_table_closed_until_opened_and_the_cell_it_borrowed_is_gone(self):
        ids = page_tree()
        fold = ids.get("rfx-steps") or {}
        self.assertEqual((fold.get("tag"), "open" in fold.get("attrs", {"open": ""})), ("details", False))
        inside = lambda e: e["attrs"].get("id") == "rfx-table" or any(inside(k) for k in e.get("kids", []) if isinstance(k, dict))  # noqa: E731
        self.assertEqual((ids.get("rfx-table") or {}).get("tag"), "table")
        self.assertEqual(inside(fold), True)
        # the cell's driver mode left with it: the script, the cell's template and the styles name none of it
        script, html, css = page_script(), read("index.html"), page_style()
        names = ("rfxCellMount", "cellDriverStations", "CELL_DRIVER_AT", "opts.steps", "showDDay", "pickDay")
        self.assertEqual([n for n in names if n in script] + [n for n in (".drv ", "body-only", ".x-end", ".cellbtn.", ".pk{") if n in html + css], [])

    # Each picture's container, and the lead of its closed line where it is not "Under the picture".
    UNDER = ("rdg", "prf-all", "one", "fil", "prt", "gene", "mrg-all", "rew", "rfx", "atp", "gel", "g12", "rng", "act")
    UNDER_LEAD = {"one": "Under this Day's picture", "rew": "Under the rewrites", "rfx": "Under the table"}
    OLD_CARDS = {"g1-fold": "rdg-under", "g2-fold": "gel-under", "g6-fold": "mrg-all-under", "g7-fold": "prf-all-under", "g10-fold": "act-under"}

    def test_every_picture_has_one_closed_line_after_it(self):
        ids = page_tree()
        self.assertEqual([c for c in self.UNDER if c not in ids], [])
        cls = lambda e: e["attrs"].get("class", "").split()  # noqa: E731
        picture = lambda e: re.search(r"-(scroll|plot)$|^one-strand$|^rfx-steps$", e["attrs"].get("id", "")) or {"pc-fig", "readout", "duo"} & set(cls(e))  # noqa: E731
        moves = lambda e: (e["tag"] == "details" and "under" not in cls(e) and not picture(e)) or (e["tag"] == "p" and {"hint", "rng-hint", "act-hint", "ci"} & set(cls(e))) \
            or (e["tag"] == "div" and {"find", "notes"} & set(cls(e)))  # noqa: E731
        for c in self.UNDER:
            kids = ids[c]["kids"]
            unders = [i for i, e in enumerate(kids) if e["tag"] == "details" and "under" in cls(e)]
            self.assertEqual((c, len(unders)), (c, 1))
            fold = kids[unders[0]]
            self.assertEqual((fold["attrs"].get("id"), "open" in fold["attrs"]), (f"{c}-under", False))
            summary = fold["kids"][0] if fold["kids"] else {}
            self.assertEqual((summary.get("tag"), [e["attrs"].get("id") for e in summary.get("kids", []) if "under-n" in cls(e)]), ("summary", [f"{c}-under-n"]), c)
            self.assertEqual(text_of(summary.get("kids", [{}])[0]), self.UNDER_LEAD.get(c, "Under the picture"), c)
            pictures = [i for i, e in enumerate(kids) if picture(e)]
            self.assertEqual((c, bool(pictures) and max(pictures) < unders[0]), (c, True))
            self.assertEqual([(c, e["tag"], e["attrs"].get("class", "")) for e in kids if moves(e)][:1], [])
        # the five old cards, each last in its graph's fold
        for card, fold in self.OLD_CARDS.items():
            e = ids.get(card, dict(tag=None, attrs={}, up=None))
            self.assertEqual((card, e["tag"], cls(e), e["up"] is not None and e["up"]["attrs"].get("id"), e["up"] is not None and e["up"]["kids"][-1] is e),
                             (card, "div", ["mock-fold"], fold, True))
        self.assertNotIn('<section class="graph mock-fold"', read("index.html"))

    def test_the_build_inlines_one_stylesheet_and_one_script_and_fills_one_data_line(self):
        page = sd.build(json.dumps(dict(now=dict(next_step="x"))))
        self.assertNotIn('<link rel="stylesheet" href="css/', page)
        # every part, in index.html's order, and not the comment over their list
        self.assertTrue(f"<style>\n{page_style()}</style>\n" in page, "the built page does not hold every stylesheet part in order")
        self.assertFalse("page_styles" in page, "the comment over the stylesheet list reached the built page")
        self.assertNotIn('<script src=', page)
        self.assertIn("function boot(DATA)", page)
        self.assertIn("--proven:", page)
        self.assertEqual(re.findall(r"^window\.SPEC_DRIFT = (.*);$", page, re.M), ['{"now": {"next_step": "x"}}'])

    def test_no_text_in_the_data_can_keep_its_script_open(self):
        # Bearing's twelfth Day's spec quoted "<!--" and "<script>": in a browser the data script then ran to the end
        # of the page, and the live dashboard showed nothing. With no "<" on the line, no tag or comment
        # can start there, whatever the text.
        text = "<!-- PROJECT: x --> <!-- a second `<script>` </script> <SCRIPT src=x>"
        payload = dict(now=dict(next_step=text), specs=[dict(title=text)])
        line = re.search(r"^window\.SPEC_DRIFT = (.*);$", sd.build(json.dumps(payload)), re.M).group(1)
        self.assertNotIn("<", line)
        self.assertEqual(json.loads(line), payload)

    def test_the_graphs_put_data_on_the_page_as_text_never_as_html(self):
        script = page_script()
        # Nothing builds HTML from text: an excerpt of a spec is a text node too. (The failure names the lines, not
        # the script: a break's report goes in a pull request whole.)
        self.assertEqual([line.strip()[:60] for line in script.splitlines() if "innerHTML" in line], [])

    def test_every_colour_has_a_dark_value_and_both_dark_scopes_agree(self):
        css = page_style()
        light = re.search(r":root \{(.*?)\n\}", css, re.S).group(1)
        by_os = re.search(r':root:not\(\[data-theme="light"\]\) \{(.*?)\n  \}', css, re.S).group(1)
        by_choice = re.search(r':root\[data-theme="dark"\] \{(.*?)\n\}', css, re.S).group(1)
        colours = lambda block: dict(re.findall(r"(--[\w-]+): (#[0-9a-f]{6})", block))
        self.assertGreaterEqual(len(colours(light)), 30)
        self.assertEqual(sorted(colours(by_os)), sorted(colours(light)))
        self.assertEqual(colours(by_os), colours(by_choice))

    def test_graph_10_says_in_one_sentence_that_a_date_runs_from_05_00_to_05_00(self):
        section = re.search(r'<div class="mock-fold" id="g10-fold">.*?</section>', read("index.html"), re.S).group(0)
        self.assertIn("A date runs from 05:00 to 05:00, so work after midnight stays on the evening it belongs to.", section)

    def test_needs_attention_is_a_section_in_the_header_folded_until_it_is_opened(self):
        html, js = read("index.html"), page_script()
        header = html[html.index("<header"):html.index("</header>")]
        self.assertIn('<section class="attention" id="attention" aria-labelledby="attention-h" hidden>', header)
        panel = header[header.index('id="attention"'):]
        # one fold, closed (no `open`), around everything but the title and the count beside it
        fold = re.findall(r'<details class="at-all" id="attention-all"( open)?>\s*<summary><h2 id="attention-h">([^<]+)</h2>'
                          r'<span class="at-peek" id="attention-peek"></span></summary>', panel)
        self.assertEqual(fold, [("", "What needs attention today?")])
        self.assertLess(panel.index('id="attention-all"'), panel.index('id="attention-n"'))
        self.assertEqual(panel.count("</details>"), 3)
        # the count beside the title is the rule's headline, and a chip's link is the fold, which openFolds() opens
        self.assertIn('put("attention-peek", A.head);', js)
        self.assertEqual(re.findall(r'class: "chip", href: "#([\w-]+)"', js), ["attention-all"])
        # inside it, what is not counted is folded again: never proved, and expected
        self.assertEqual(re.findall(r'<details class="at-fold" id="([\w-]+)" hidden>', panel), ["attention-never", "attention-known"])

    def test_each_graph_a_line_can_name_has_a_chip_slot_beside_its_title(self):
        html, js = read("index.html"), page_script()
        titles = dict(re.findall(r'(\w+): "([^"]+)"', re.search(r"const NEEDS_TITLES = \{(.*?)\};", js, re.S).group(1)))
        self.assertEqual(tuple(titles), views.NEEDS_GRAPHS)
        for g, title in titles.items():
            section = html[html.index(f'<section class="graph" id="{g}"'):]
            first = section[:section.index("</h2>") + 200]
            self.assertRegex(first, rf'<h2>{re.escape(title)}</h2>\s*<p class="chips" id="{g}-chips" hidden></p>', g)
        self.assertEqual(len(re.findall(r'class="chips"', html)), len(titles))

    def test_every_mark_the_rule_can_give_is_drawn_and_named(self):
        css, js = page_style(), page_script()
        marks = sorted({why[1] for why in views.NEEDS_WHY.values()})
        self.assertEqual(marks, ["bad", "due", "exp", "hnd", "rep", "stl", "unp"])
        self.assertEqual([m for m in marks if not re.search(rf"\.o\.{m} \{{", css)], [])
        named = re.search(r"const NEEDS_MARKS = \{(.*?)\};", js, re.S).group(1)
        self.assertEqual(sorted(re.findall(r"(\w+): \"", named)), marks)
        of_group = dict(re.findall(r'(\w+): "(\w+)"', re.search(r"const NEEDS_GROUP_MARK = \{(.*?)\};", js, re.S).group(1)))
        self.assertEqual(sorted(of_group), sorted(g[0] for g in views.NEEDS_GROUPS))

    def test_graph_12_has_a_swatch_for_a_commitment_owned_by_a_later_day(self):
        self.assertRegex(page_style(), r"\.pc-sw\.later \{[^}]*border")

    def test_every_swatch_a_key_names_has_a_rule_in_the_stylesheet(self):
        # A key's swatch is drawn by its class alone ("sw spec"): one whose rule left with a graph that shared it shows
        # nothing. Graph 10's key shares spec, prod and tooling with the bars of graphs 8 and 9, which left the page.
        used = sorted(set(re.findall(r'(?<![\w-])sw ([a-z][\w-]*)["`]', page_script())))
        css = page_style()
        self.assertEqual([k for k in used if not re.search(rf"\.sw\.{re.escape(k)}[ ,{{]", css)], [])
        self.assertGreaterEqual(len(used), 14)
        # and no rule is kept for a fold that left
        self.assertEqual(re.findall(r"\.mock-top\b|--unproven-2\b|\.s(?:w|eg)\.past\b", css), [])

    def test_the_page_needs_no_script_or_style_from_anywhere_but_its_own_two_files(self):
        html = read("index.html")
        # every script is a part in js/, and every part in js/ is in index.html's list
        srcs = re.findall(r'<script src="([^"]+)"', html)
        self.assertEqual([s for s in srcs if not re.fullmatch(r"js/[\w-]+\.js", s)], [])
        self.assertEqual(sorted(srcs), sorted(f"js/{n}" for n in os.listdir(os.path.join(PAGE, "js"))))
        # every stylesheet is a part in css/, and every part in css/ is in index.html's list
        hrefs = [h for h in re.findall(r'<link rel="stylesheet" href="([^"]+)"', html) if not h.startswith("https://fonts.googleapis.com/")]
        self.assertEqual([h for h in hrefs if not re.fullmatch(r"css/[\w-]+\.css", h)], [])
        self.assertTrue(sorted(hrefs) == sorted(f"css/{n}" for n in os.listdir(os.path.join(PAGE, "css"))), "index.html's stylesheet list is not the parts in css/")

    def test_graph_7_opens_one_day_beside_its_stream_from_a_key_the_page_data_holds(self):
        html = read("index.html")
        want = ['id="prf-v-all"', 'id="prf-v-one"', 'id="prf-all"', 'id="one" hidden', 'id="one-pick"', 'id="one-rfig"', 'id="one-fig"',
                'id="one-out" aria-live="polite"', 'id="one-who"']
        # the first one missing, so that the failure stays short
        self.assertEqual([w for w in want if w not in html][:1], [])
        # the page wires the switch and draws the view when it boots: the drawing tests call both by hand
        wired = ["prfViews($);", '[["one", oneDraw]]']
        self.assertEqual([w for w in wired if w not in page_script()][:1], [])
        section = re.search(r'<section class="graph" id="prf"[ >].*?</section>', html, re.S)
        self.assertIsNotNone(section)
        self.assertTrue('<div id="one" hidden>' in section.group(0), "#one stands inside graph 7's section")
        # the key is written into the page's data, by the real build and by the demo's
        written = []
        for name in ("spec-drift.py", "demo-data.py"):
            with open(os.path.join(HERE, name), encoding="utf-8") as f:
                written.append('["one_day"] = one_day(' in f.read())
        self.assertEqual(written, [True, True])

    def test_graph_6_turns_to_the_promises_rewritten_from_a_key_the_page_data_holds(self):
        html = read("index.html")
        section = re.search(r'<section class="graph" id="mrg"[ >].*?</section>', html, re.S)
        self.assertIsNotNone(section)
        want = ['id="mrg-v-rew"', 'id="mrg-all"', 'id="rew" hidden', 'id="rew-rfig"', 'id="rew-out" aria-live="polite"', 'id="rew-figs"',
                'id="rew-frame-h"']
        # the first one missing from graph 6's section, so that the failure stays short
        self.assertEqual([w for w in want if w not in section.group(0)][:1], [])
        # the switch is wired before the merge graph's own listeners, and the view is drawn when the page boots
        script = page_script()
        wired = ["mrgViews($);", '[["rew", rewDraw]]']
        self.assertEqual([w for w in wired if w not in script][:1], [])
        self.assertTrue(script.find("mrgViews($);") < script.find("mergeDraw(m, $, onDay)"), "mrgViews($); stands before mergeDraw")
        written = []
        for name in ("spec-drift.py", "demo-data.py"):
            with open(os.path.join(HERE, name), encoding="utf-8") as f:
                written.append('["rewrites"] = rewrites(' in f.read())
        self.assertEqual(written, [True, True])
        # and the real build prints its line for the console
        with open(os.path.join(HERE, "spec-drift.py"), encoding="utf-8") as f:
            self.assertTrue("print(rewrites_line(" in f.read(), "spec-drift.py prints no rewrites line")


if __name__ == "__main__":
    unittest.main()
