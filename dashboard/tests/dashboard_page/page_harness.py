"""The harnesses the dashboard page's tests share: docs/dashboard/dashboard.js run in node, its model() on
small made-up data and the page booted on a document that accepts anything, and the data more than
one test file reads. dashboard/tests/test_dashboard_page.py runs every test_page_*.py beside this file."""
import datetime
import importlib.util
import json
import os
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser

HERE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "build"))  # dashboard/build/
PAGE = os.path.join(HERE, "..", "page")
spec = importlib.util.spec_from_file_location("spec_drift", os.path.join(HERE, "spec-drift.py"))
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)
import spec_drift_views as views  # noqa: E402  (spec-drift.py put scripts/ on the path)
from spec_drift_common import page_script, page_script_file, page_style  # noqa: E402

SCRIPT = page_script_file()  # dashboard/page/js/ joined in index.html's order

# model() on the data from stdin, printed as JSON.
MODEL = r"""
const fs = require("fs"), vm = require("vm");
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")) });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\nmodel(DATA)", ctx)));
"""

# boot() on the data from stdin, with a document that accepts anything: the error that stopped it, what
# went to console.error (a graph that could not be drawn says so there), and the banner and eyebrow it wrote.
BOOT = r"""
const fs = require("fs"), vm = require("vm"), els = {}, logged = [];
const stub = () => new Proxy(function () {}, {
  get: (t, k) => k === Symbol.toPrimitive ? () => "" : k === Symbol.iterator ? [][Symbol.iterator] : k in t ? t[k] : (t[k] = stub()),
  apply: () => stub(), construct: () => stub() });
const document = new Proxy({}, { get: (t, k) => k === "getElementById" ? id => els[id] || (els[id] = stub()) : stub() });
const ctx = vm.createContext({ document, window: {}, location: { hash: "" }, matchMedia: () => ({ matches: false, addEventListener() {} }),
  console: { error: e => logged.push(String(e)) }, DATA: JSON.parse(fs.readFileSync(0, "utf8")) });
let error = null;
try { vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\nboot(DATA);", ctx); } catch (e) { error = e.message; }
const shown = el => el ? { hidden: el.hidden, text: el.textContent } : null;
console.log(JSON.stringify({ error, logged, eyebrow: els.eyebrow ? els.eyebrow.textContent : null,
  banner: shown(els["demo-banner"]), missing: shown(els["data-banner"]), quality: shown(els.quality),
  now: shown(els.now), whr: shown(els.whr), attention: shown(els.attention), attentionAll: shown(els["attention-all"]), sticks: shown(els.sticks),
  chips: { prt: shown(els["prt-chips"]), g12: shown(els["g12-chips"]) } }));
"""

# BOOT, then the first Day's button pressed: its document records each element's listeners and every line written
# under the big score (`qof`, in order), and `pressed` is the error the press threw, if any.
BOOT_PRESS = r"""
const fs = require("fs"), vm = require("vm"), els = {}, logged = [], qof = [];
const stub = () => new Proxy(function () {}, {
  get: (t, k) => k === Symbol.toPrimitive ? () => "" : k === Symbol.iterator ? [][Symbol.iterator] : k in t ? t[k]
    : k === "addEventListener" ? (t[k] = (type, fn) => { (t.on = t.on || {})[type] = fn; }) : (t[k] = stub()),
  apply: () => stub(), construct: () => stub() });
els["q-of"] = stub(); els["q-of"].replaceChildren = (...k) => { qof.push(k.map(String).join("")); };
els.days = stub(); els.days.replaceChildren = (...k) => { els.days.kids = k; };
const document = new Proxy({}, { get: (t, k) => k === "getElementById" ? id => els[id] || (els[id] = stub()) : stub() });
const ctx = vm.createContext({ document, window: {}, location: { hash: "" }, matchMedia: () => ({ matches: false, addEventListener() {} }),
  console: { error: e => logged.push(String(e)) }, DATA: JSON.parse(fs.readFileSync(0, "utf8")) });
let error = null, pressed = null;
try { vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\nboot(DATA);", ctx); } catch (e) { error = e.message; }
try { const chip = (els.days.kids || [])[2]; if (chip && chip.on && chip.on.click) chip.on.click(); } catch (e) { pressed = e.message; }
console.log(JSON.stringify({ error, pressed, qof }));
"""

# flipTheme() on each [saved, systemDark] pair of the list from stdin.
FLIP = r"""
const fs = require("fs"), vm = require("vm");
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")) });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\nDATA.map(c => flipTheme(c[0], c[1]))", ctx)));
"""

# howBlob() on the data from stdin: where the page's links to the repository's files point.
HOW_BLOB = r"""
const fs = require("fs"), vm = require("vm");
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")) });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\nhowBlob(DATA)", ctx)));
"""

# underLine() on each list of a fold's items from stdin; null when the page has no underLine, so the test fails by its assertion.
UNDER_LINE = r"""
const fs = require("fs"), vm = require("vm");
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")) });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\ntypeof underLine !== 'function' ? null : DATA.map(items => underLine(items))", ctx)));
"""

# foldItems() on a fold built from the tree on stdin: each node is its tag, classes, children and the text after them
# (`post`), with only what foldItems asks of an element. A selector is tags, comma-separated, each a descendant chain
# ("table tr"). Null when the page has no foldItems.
FOLD_ITEMS = r"""
const fs = require("fs"), vm = require("vm");
const below = n => n.kids.flatMap(k => [k, ...below(k)]);
const match = (n, chain) => { const tags = chain.trim().split(/\s+/), last = tags.pop();
  return n.tag === last && (!tags.length || below(n.root).some(a => a.tag === tags[tags.length - 1] && below(a).includes(n))); };
const build = (s, root) => { const n = { tag: s.tag, kids: [], root: null, post: s.post || "", text: s.text || "" };
  n.root = root || n; n.kids = (s.kids || []).map(k => build(k, n.root));
  n.tagName = s.tag.toUpperCase(); n.classList = { contains: c => (s.cls || []).includes(c) }; n.children = n.kids;
  n.querySelectorAll = sel => below(n).filter(d => sel.split(",").some(c => match(d, c)));
  n.querySelector = sel => n.querySelectorAll(sel)[0] || null;
  Object.defineProperty(n, "textContent", { get: () => n.text + n.kids.map(k => k.textContent).join("") + n.post });
  return n; };
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")), build });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\ntypeof foldItems !== 'function' ? null : foldItems(build(DATA))", ctx)));
"""

# viewFor() on each [hash, ids of the back page] pair from stdin; null when the page has no viewFor.
VIEW_FOR = r"""
const fs = require("fs"), vm = require("vm");
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")) });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\ntypeof viewFor !== 'function' ? null : DATA.map(c => viewFor(c[0], new Set(c[1])))", ctx)));
"""


# planBar() on the graph 12 model from stdin: the nodes it puts in its box, as the page would hold them (a
# node is its tag, attributes, text and children; a string child is text).
PLAN_BAR = r"""
const fs = require("fs"), vm = require("vm");
const node = tag => { const n = { tag, attrs: {}, kids: [], textContent: "", hidden: false,
  setAttribute(k, v) { this.attrs[k] = String(v); }, appendChild(c) { this.kids.push(c); return c; }, append(...c) { c.forEach(x => this.kids.push(x)); },
  replaceChildren(...c) { if (c.some(Array.isArray)) throw new Error("replaceChildren() given an array: a browser writes it as text"); this.kids = c.flat(); }, addEventListener() {}, getBoundingClientRect: () => ({ left: 0, top: 0, width: 0, height: 0 }) };
  n.style = { set cssText(v) { n.attrs.style = v; } }; Object.defineProperty(n, "className", { set(v) { this.attrs.class = v; }, get() { return this.attrs.class || ""; } });
  return n; };
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")), document: { createElementNS: (ns, tag) => node(tag), createElement: tag => node(tag) },
  window: {}, console, box: node("div"), tip: node("div"), panel: node("div"), forDays: el => el, resets: [] });
vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\nplanBar(model(DATA).g12, box, tip, panel, forDays, resets);", ctx);
const dump = n => typeof n === "string" ? n : { tag: n.tag, attrs: n.attrs, text: n.textContent, kids: n.kids.map(dump) };
console.log(JSON.stringify(dump(ctx.box)));
"""


def node(harness, data):
    return json.loads(subprocess.run(["node", "-e", harness, SCRIPT], input=json.dumps(data), capture_output=True,
                                     encoding="utf-8", check=True).stdout)


def model(data):
    """What the page would draw and say for this data, each criterion given its state as spec-drift.py gives it."""
    if isinstance(data.get("criteria_index"), list):
        views.criterion_states(data["criteria_index"], data.get("days") or [], data.get("replay"))
    # Graph 7's gates, phases and cost per catch, as spec-drift.py writes them (spec_drift_views.proofreading).
    if isinstance(data.get("days"), list) and "proofreading" not in data:
        data = dict(data, proofreading=views.proofreading(data))
    # Graph 8's beads and graph 9's rings, as spec-drift.py writes them (spec_drift_views.budget, rings).
    if "budget" not in data:
        data = dict(data, budget=views.budget(data))
    if isinstance(data.get("days"), list) and "rings" not in data:
        data = dict(data, rings=views.rings(data))
    # Graph 10's figures per date and the actogram, as spec-drift.py writes them (spec_drift_views.actogram).
    if "actogram" not in data:
        data = dict(data, actogram=views.actogram(data))
    return node(MODEL, data)


def boot(data):
    """What booting the page on this data reported."""
    return node(BOOT, data)


def read(name):
    with open(os.path.join(PAGE, name), encoding="utf-8") as f:
        return f.read()


def a_day(n, status="done", **more):
    return dict(dict(day=n, title=f"Day {n}: `thing`", status=status, defects=[], relabel=None, worked=None), **more)


def data(**more):
    """Three Days, the third in progress, and nothing else; `more` adds or replaces fields."""
    return dict(dict(now=dict(generated="2026-01-03T09:30+00:00", head="abcdef1234", last_pr=9, current_day=3,
                              next_step="Day 03 Track A: `run`", stop_after=3, open_prs=[]),
                     days=[a_day(1), a_day(2), a_day(3, "active")], meta=dict(project="toy", caveats=["Names, not meaning."])), **more)


def promise(cid, ticked=True, **more):
    return dict(dict(id=cid, day=int(cid[1]), tag="new", claim=f"`{cid}` holds.", ticked=ticked, cited=True, test_found=True,
                     seen_red=dict(state=True, lines=[], none=[]), replaced_by=[], abilities=[]), **more)


def cell(cid, n, state):
    return dict(criterion=cid, day=f"0{cid[1]}", n=n, state=state, mixed=False, checks=[])


def run_step(n, day, ended, fixes=0, crashes=0, parks=()):
    """One step the driver started, as driver_runs.json holds it: `ended` is how it ended, `parks` its parks."""
    return dict(step=f"Step {n}.", day=day, prefix=n, sessions=[], fixes=fixes, crashes=crashes, pr=None, merged=None,
                parks=list(parks), ended=ended)


def park(issue, by, line="Waiting for a decision."):
    return dict(at="2026-01-02T09:00:00Z", line=line, by=by, issue=issue)


def an_issue(number, opened, closed=None):
    return dict(number=number, title=f"Park {number}", url=f"https://example.com/issues/{number}", opened=opened, closed=closed)


ABILITIES = dict(abilities=[dict(key="a", name="Runs", role="rung"), dict(key="b", name="Stops", role="rung")])
# One promise in each state a tile can be in: C1.1's newest re-check found the code broken, and C1.3 was
# re-checked before C2.1 replaced it.
PROMISES = dict(
    criteria_index=[promise("C1.1", abilities=["a"]), promise("C1.2", abilities=["b", "a"]), promise("C1.3", replaced_by=["C2.1"]),
                    promise("C1.4", ticked=False), promise("C1.5"), promise("C2.1", abilities=["a"]), promise("C2.2", tag="hold"),
                    promise("C2.3"), promise("C3.1", ticked=False)],
    replay=dict(state="loaded", merges=[dict(n=1, pr=5), dict(n=2, pr=8)], cells=[
        cell("C1.1", 1, "holds"), cell("C1.3", 1, "holds"), cell("C1.1", 2, "code broken"), cell("C1.2", 2, "holds"), cell("C2.1", 2, "holds, never broken"),
        cell("C2.2", 2, "break no longer applies"), cell("C2.3", 2, "live only")]))


# "Needs attention" as spec_drift_views.needs_attention() gives it: one broken on Day 1, one hand-off on Day 2 that no
# graph draws, eight never proved that share a sentence, nothing to repair and nothing expected.
NEEDS = dict(
    head="abcdef1", last_pr=9, count=2,
    groups=[dict(key="broken", name="broken", sub="a check that fails today", n=1), dict(key="repair", name="to repair", sub="a missing test", n=0),
            dict(key="waiting", name="waiting for you", sub="hand-offs nobody has picked up", n=1)],
    folded=[dict(key="never", name="hold, never proved", n=8), dict(key="expected", name="expected, not counted", n=0)],
    lines=[dict(group="broken", mark="bad", why="replay_failed", text="The replay fails: `x`.", graphs=["prt", "mrg"], ids=[dict(id="C1.1", day=1)]),
           dict(group="waiting", mark="hnd", why="handoff_unpicked", text="Hand-off H2.1.", graphs=[], ids=[dict(id="H2.1", day=2)]),
           dict(group="never", mark="unp", why="unproven", text="Holds.", graphs=["prt"], ids=[dict(id=f"C1.{n}", day=1) for n in range(2, 10)])],
    chips=dict(prt=[dict(mark="bad", name="broken", n=1), dict(mark="unp", name="never proved", n=8)], mrg=[dict(mark="bad", name="broken", n=1)]),
    days=[dict(day=1, n=1, marks=[dict(mark="bad", id="C1.1")] + [dict(mark="unp", id=f"C1.{n}") for n in range(2, 10)]),
          dict(day=2, n=1, marks=[dict(mark="hnd", id="H2.1")]), dict(day=3, n=0, marks=[]), dict(day=None, n=0, marks=[])],
    unread=[dict(text="Replay report: absent", n=3)])


def texts(t):
    """Every string a drawn node holds, its own text and its children's, in order."""
    if isinstance(t, str):
        return [t]
    return ([t["text"]] if t.get("text") else []) + [s for k in t["kids"] for s in texts(k)]


def lane(date, name):
    """The lane of graph 10's date named `name`, or an empty one, so a missing lane fails the test by its assertion."""
    return next((x for x in date.get("lanes", []) if x.get("name") == name), {})


def nodes(t):
    """Every drawn node under t, t first."""
    if isinstance(t, dict):
        yield t
        for k in t["kids"]:
            yield from nodes(k)


# The cards with a plot of their own, each folded under the drawing that took its place: graph 6 under the merge graph,
# graph 1 under the plan being read, graph 2 under its gel, graph 7 under its error-correction stream and graph 10 under
# its actogram. Graphs 3 to 5, 8, 9 and 11 and the "Where we are" tiles have left the page: the proteins, the energy
# budget, the growth rings, the reflex arcs and the ring stand alone (GONE_IDS, GONE_KEYS, which list everything that left).
CARDS = (1, 2, 6, 7, 10)
FOLDED = (6, 1, 2, 7, 10)
FOLDS = ["g1-fold", "g7-fold", "g6-fold", "g2-fold", "g10-fold"]  # in the page's order, front page first
GONE_IDS = ("where-fold", "where", "g3-fold", "g8-fold", "g9-fold", "g3-hist", "g11-fold", "g11", "g11-plot", "g11-table", "cel",
            "cel-fig", "how-fold", "how-this-works", "lrn", "lrn-figs", "lrn-scroll", "lrn-epi", "lrn-dmb", "lrn-under", "lrn-stamp",
            "lrn-finds", "lrn-bends", "lrn-days", "lrn-fixes", "lrn-tip", "rfx-fig", "rfx-scroll", "rfx-tip", "rfx-cell-host",
            "rfx-cell-none")
GONE_KEYS = ("where", "g3", "g4", "g5", "map", "g8", "g9", "g11", "cel", "how", "lrn")
# Links to the graphs that left still land on the drawing in their place: an empty anchor in its section.
ANCHORS = (("prt", ("g3", "g4", "g5")), ("atp", ("g8",)), ("rng", ("g9",)))
EYEBROWS = {"whr": "Where we are · the plan as one turn of the cell cycle, a checkpoint at each stop", "prt": "Graphs 3–5 · drawn as proteins",
            "atp": "Graph 8 · drawn as an energy budget", "rng": "Graph 9 · drawn as growth rings",
            "rfx": "Graph 11 · every step the driver started, one row each"}

# gelDraw() and protDraw() on the model of the data from stdin, on a document that keeps every node it is given: how
# many marks of each kind they drew, and the words of the proteins' figures.
GEL_PRT = r"""
const fs = require("fs"), vm = require("vm"), els = {};
const node = tag => { const n = { tag, attrs: {}, kids: [], style: {}, hidden: false, textContent: "",
  classList: { add(c) { n.attrs.class = ((n.attrs.class || "") + " " + c).trim(); }, remove() {}, toggle() {} },
  setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return this.attrs[k]; }, appendChild(c) { this.kids.push(c); return c; },
  append(...c) { this.kids.push(...c); }, replaceChildren(...c) { if (c.some(Array.isArray)) throw new Error("replaceChildren() given an array: a browser writes it as text"); this.kids = c; }, addEventListener() {} };
  Object.defineProperty(n, "className", { set(v) { n.attrs.class = v; }, get() { return n.attrs.class || ""; } });
  return n; };
const document = { createElementNS: (ns, tag) => node(tag), createElement: node };
const $ = id => els[id] || (els[id] = node(id));
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")), document, $ });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const all = n => [n, ...(n.kids || []).filter(k => k && typeof k === "object").flatMap(all)];
  const is = (root, sel) => all(root).filter(e => sel.every(c => ((e.attrs && e.attrs.class) || "").split(" ").includes(c))).length;
  const words = n => typeof n === "string" ? n : [n.textContent, ...(n.kids || []).map(words)].join(" ");
  const M = model(DATA), days = [];
  gelDraw(M.gel, $, days); protDraw(M.prt, $, days);
  // what the proteins say with no Day chosen, then with Day 2
  const said = [$("prt-say").textContent]; days[1](2); said.push($("prt-say").textContent); days[1](null);
  const g = $("gel-fig"), p = $("prt-fig");
  ({ gel: { pans: is(g, ["pan"]), lanes: is(g, ["b", "ln"]), ladder: is(g, ["b", "rb"]), figs: $("gel-figs").kids.length },
     prt: { prot: is(p, ["prot"]), cells: all(p).filter(e => e.attrs && e.attrs.tabindex != null && is(e, ["rs"])).length, rings: is(p, ["b", "arc"]),
            runs: is(p, ["b", "run"]), figs: words($("prt-figs")).replace(/\\s+/g, " "), all: $("prt-k-all").textContent, said }, onDay: days.length })`, ctx)));
"""


def demo_data():
    spec = importlib.util.spec_from_file_location("demo_data", os.path.join(HERE, "demo-data.py"))
    demo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(demo)
    return demo.demo()
