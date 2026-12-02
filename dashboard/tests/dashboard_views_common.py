"""What the tests of the dashboard's newer views share: the loaders, the node harnesses and the
made-up data more than one of tests/test_views_*.py reads. Those views are
dashboard/build/pipeline/counts/spec_drift_views.py's; the tests were one file, tests/test_dashboard_views.py,
until they were split by view."""

import importlib.util
import itertools
import math
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
SCRIPTS = os.path.join(ROOT, "dashboard", "build")
sys.path.insert(0, SCRIPTS)
import pipeline  # importing it puts the pipeline's three folders on the path
from spec_drift_common import page_script, page_style  # noqa: F401  (for the tests that read the page's script and style)


def load(name, file):
    spec = importlib.util.spec_from_file_location(
        name, pipeline.path(file) if file.startswith("spec_drift_") else os.path.join(SCRIPTS, file)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


specs = load("spec_drift_specs", "spec_drift_specs.py")
demo_data = load("demo_data", "demo-data.py")

# C10.12's lines as Day 10's spec has them, cut down: its `seen red:` quote holds "#5", a test's output.
C10_12 = """- [x] C10.12 **new** — As C10.11, the probe printing `refused /state/refusals`.
      Test: `ReachCheckTest.test_unwritable_log_refuses`.
      Evidence: `ReachCheckTest.test_unwritable_log_refuses` (#152; two breaks recorded again in #153).
      seen red: python -m unittest tests.test_reach_check on main → AssertionError: (0, 'opened: #5 from `x`\\n') (#152)
      broken: a refused folder that must write not read (C10.12) → AssertionError: (1, 'park') (#154)
"""

# The state promises() in docs/dashboard/dashboard.js gave each criterion up to e12b504 (#232), kept here word for
# word so the state spec_drift_views.py gives now can be held to it.
OLD_STATUS = r"""
const fs = require("fs"), DATA = JSON.parse(fs.readFileSync(0, "utf8"));
const REPLAY_LOOK = %s;
const finished = d => d.status === "done" || d.status === "closed" || d.status === "cut";
const rp = DATA.replay || {}, index = DATA.criteria_index || [], byDay = new Map(DATA.days.map(d => [d.day, d]));
const cells = [...(rp.cells || [])].sort((a, b) => a.n - b.n), latest = new Map(cells.map(c => [c.criterion, c]));
console.log(JSON.stringify(index.map(c => {
  const day = byDay.get(c.day), cell = latest.get(c.id), look = (cell && REPLAY_LOOK[cell.state]) || {};
  return [c.id, !day || !finished(day) ? "building" : (c.replaced_by || []).length ? "replaced" : c.ticked === false ? "open" : look.group || "unchecked"];
})));
"""


# geneDraw() from dashboard.js on the data from stdin, on a document that only keeps what is made: the marks it
# drew, counted by class, and how many of them it handed to the Day filter.
DRAWN = r"""
const fs = require("fs"), vm = require("vm"), made = [];
const node = tag => ({ tag, attrs: {}, kids: [], style: {}, dataset: {}, classList: { add() {}, remove() {} },
  setAttribute(k, v) { this.attrs[k] = String(v); }, appendChild(c) { this.kids.push(c); return c; },
  replaceChildren(...c) { this.kids = c; }, addEventListener() {}, querySelectorAll() { return []; } });
const document = { createElementNS(ns, tag) { const n = node(tag); made.push(n); return n; },
  createElement: node, addEventListener() {} };
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")), document, made, node });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const drawn = [], is = cls => made.filter(e => (e.attrs.class || "").split(" ").includes(cls)).length;
  geneDraw(model(DATA).gene, node("div"), node("div"), (n, days) => { drawn.push(days); return n; });
  ({ bands: is("b"), quotes: is("rd") - is("rg"), cells: is("tc"), beads: is("bead"), ring: is("rg"), inner: is("rk"),
     dated: drawn.length, names: is("t-row"), box: made[0].attrs.viewBox.split(" ").length, secdiv: is("secdiv"),
     sizes: [...new Set(made.filter(e => (e.attrs.class || "").split(" ").includes("b")).map(e => e.attrs.width + "x" + e.attrs.height))],
     free: is("free"), free_say: made.filter(e => / no criterion cites$/.test(e.textContent || "")).map(e => e.textContent),
     secs: made.filter(e => e.attrs.class === "t-sec").map(e => [e.textContent, e.attrs.transform || ""]) })`, ctx)));
"""


# mergeDraw() from dashboard.js on the data from stdin, on the same kind of document, in each of its views: the
# criteria's stripes, the red marks of the stops, the uncited merges' marks and the numbered badges it drew.
MRG = r"""
const fs = require("fs"), vm = require("vm"), els = {};
const node = tag => ({ tag, attrs: {}, kids: [], style: {}, dataset: {}, classList: { add() {}, remove() {} }, hidden: false,
  setAttribute(k, v) { this.attrs[k] = String(v); }, appendChild(c) { this.kids.push(c); return c; },
  append(...c) { this.kids.push(...c); }, replaceChildren(...c) { this.kids = c; }, addEventListener() {} });
const document = { createElementNS(ns, tag) { return node(tag); }, createElement: node, addEventListener() {} };
const $ = id => els[id] || (els[id] = node(id));
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")), document, $, els });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const all = n => [n, ...n.kids.filter(k => typeof k === "object").flatMap(all)];
  const count = () => {
    const made = all($("mrg-g")), clip = p => made.filter(e => e.tag === "g" && (e.attrs["clip-path"] || "").startsWith("url(#" + p));
    return { stripes: clip("mrg-cp-d").reduce((s, g) => s + g.kids.length, 0) - clip("mrg-cp-d").length,
      loose: clip("mrg-cp-loose").reduce((s, g) => s + g.kids.length - 1, 0),
      stops: made.filter(e => e.tag === "rect" && e.attrs.stroke === "var(--c-bad)" && e.attrs.rx === "1").length,
      badges: made.filter(e => e.tag === "circle" && e.attrs.r !== "2.4" && e.attrs.r !== "3.2").length,
      tiles: $("mrg-verdict").kids.length, events: $("mrg-ev").kids.length,
      nocite: made.filter(e => (e.attrs.class || "").split(" ").includes("nocite")).length,
      nc: made.filter(e => e.attrs.class === "nc").map(e => e.textContent) };
  };
  const days = [];
  mergeDraw(model(DATA).mrg, $, days);
  const out = { all: count() };
  // where the by-Day view put its counts of merges drawn for a stop and its Days' names: [class, words, x, y, anchor]
  out.at = all($("mrg-g")).filter(e => e.tag === "text" && ["nc", "day"].includes(e.attrs.class))
    .map(e => [e.attrs.class, e.textContent, +e.attrs.x, +e.attrs.y, e.attrs["text-anchor"] || "start"]);
  days.forEach(f => f(DATA.merge_graph.days[0].day));
  out.day = count();
  out`, ctx)));
"""


# The least distance, in px along the plan, between the feet of two slanted section names (the gene's and graph
# 12's): at 52 degrees a 10.5 px line of text needs about 15 px across its slant, so 19 px along the plan.
SEC_GAP = 19


def cut(name):
    """A section name as the gene cuts it: at 38 characters."""
    return name if len(name) <= 38 else name[:37] + "…"


def closer_than(secs, gap):
    """The pairs of neighbouring slanted names whose feet are closer than `gap`, as their words: `secs` is
    [[words, "translate(x y) rotate(a)"]] as drawn."""
    feet = []
    for words, transform in secs:
        m = re.match(r"translate\(([-\d.]+)[ ,]", transform)
        feet.append((float(m.group(1)) if m else 0.0, words))
    feet.sort()
    return [[a[1], b[1]] for a, b in itertools.pairwise(feet) if b[0] - a[0] < gap - 0.05]


def crit(cid, state, replaced_by=()):
    return {
        "id": cid,
        "day": int(cid[1]),
        "state": state,
        "replaced_by": list(replaced_by),
        "tag": "new",
    }


# planBar() from dashboard.js on graph 12's model of the data from stdin, as dashboard/tests/dashboard_page/page_harness.py's
# PLAN_BAR runs it: the section names under the plan, as [words, transform], in the order drawn; the svg's viewBox;
# every other text, as [words, x, y, anchor]; each section's bracket, as [x1, x2]; and each bent tick, as its d.
PLANBAR = r"""
const fs = require("fs"), vm = require("vm");
const node = tag => { const n = { tag, attrs: {}, kids: [], textContent: "", hidden: false,
  setAttribute(k, v) { this.attrs[k] = String(v); }, appendChild(c) { this.kids.push(c); return c; }, append(...c) { c.forEach(x => this.kids.push(x)); },
  replaceChildren(...c) { this.kids = c.flat(); }, addEventListener() {}, getBoundingClientRect: () => ({ left: 0, top: 0, width: 0, height: 0 }) };
  n.style = { set cssText(v) { n.attrs.style = v; } }; Object.defineProperty(n, "className", { set(v) { this.attrs.class = v; }, get() { return this.attrs.class || ""; } });
  return n; };
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")), document: { createElementNS: (ns, tag) => node(tag), createElement: tag => node(tag) },
  window: {}, console, box: node("div"), tip: node("div"), panel: node("div"), forDays: el => el, resets: [] });
vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + "\nplanBar(model(DATA).g12, box, tip, panel, forDays, resets);", ctx);
const all = n => typeof n === "object" && n ? [n, ...n.kids.flatMap(all)] : [];
const made = all(ctx.box), named = n => n.tag === "text" && n.attrs.style === "font-size:10.5px";
console.log(JSON.stringify({ secs: made.filter(named).map(n => [n.textContent, n.attrs.transform || ""]),
  view: (made.find(n => n.tag === "svg" && n.attrs.class === "pc-svg") || { attrs: {} }).attrs.viewBox || "",
  texts: made.filter(n => n.tag === "text" && !named(n) && n.attrs.x != null).map(n => [String(n.textContent), +n.attrs.x, +n.attrs.y, n.attrs["text-anchor"] || "start"]),
  brackets: made.filter(n => n.tag === "line" && n.attrs["stroke-width"] === "1.5").map(n => [+n.attrs.x1, +n.attrs.x2]),
  bends: made.filter(n => n.tag === "path" && n.attrs["stroke-width"] === "0.75").map(n => n.attrs.d),
  bands: made.filter(n => n.tag === "rect" && n.attrs.class === "band").map(n => [n.attrs["data-slot"], +n.attrs.x]) }));
"""


def plan_bar_data(added_singles=0):
    """Graph 12's plan: a name over 38 characters, three sections one commitment wide side by side, a wide one, and
    after it an added section of the same name (the arms keep apart), then one more; `added_singles` more added
    sections one commitment wide each, after those."""

    def p(pid, section):
        return {"id": pid, "short": pid, "section": section, "owner_day": None, "rule": False,
                "change": None, "text": "t."}  # fmt: skip

    sections = [PLAN_LONG] * 4 + ["Narrow", "Tiny", "Thin"] + ["Recovery"] * 6
    commitments = [p(f"P{i + 1:02d}", s) for i, s in enumerate(sections)]
    commitments += [p("N01", "Recovery"), p("N02", "Added later on"), p("N03", "Added later on")]
    commitments += [p(f"N{k + 4:02d}", f"Single {k}") for k in range(added_singles)]
    plan = {"reference": "x", "quotes": 0, "unlined": [], "rewrites": [], "said": {}, "links": {},
            "commitments": commitments}  # fmt: skip
    return {
        "now": {"generated": "2026-01-03T09:30+00:00", "head": "abcdef1234", "last_pr": 9,
                "current_day": 3, "next_step": "x", "stop_after": 3, "open_prs": []},
        "days": [{"day": n, "title": f"Day {n}", "status": "done" if n < 3 else "active",
                  "defects": [], "relabel": None, "worked": None} for n in (1, 2, 3)],
        "meta": {"project": "toy", "caveats": []},
        "plan": plan,
    }  # fmt: skip


PLAN_LONG = "What the driver needs from the kit, and what it reads"
SLANT = math.radians(52)


def slanted_corners(words, transform):
    """The four corners of a slanted section name's box: it ends at its foot and runs down to the left, 5.8 px a
    letter, 8 px tall across its slant, as the page estimates it."""
    m = re.match(r"translate\(([-\d.]+) ([-\d.]+)\)", transform)
    fx, fy = float(m.group(1)), float(m.group(2))
    n = len(words) * 5.8
    sx, sy = fx - n * math.cos(SLANT), fy + n * math.sin(SLANT)
    ux, uy = -8 * math.sin(SLANT), -8 * math.cos(SLANT)
    return [(fx, fy), (sx, sy), (fx + ux, fy + uy), (sx + ux, sy + uy)]


def path_points(d):
    """The corners of a path of M, L, H and V steps, absolute, as [(x, y)]."""
    out, x, y = [], 0.0, 0.0
    for cmd, args in re.findall(r"([MLHV])\s*([-\d.\s,]*)", d):
        nums = [float(v) for v in re.findall(r"-?[\d.]+", args)]
        if cmd in "ML":
            x, y = nums[0], nums[1]
        elif cmd == "H":
            x = nums[0]
        else:
            y = nums[0]
        out.append((x, y))
    return out


def ring_data():
    """Four Days in three phases: Days 1 and 2 closed (2 with a promise not built), Day 3 next with no spec, Day 4
    the stop; between them, merges no Day owns, a stray of Day 1 inside Day 2, and four hand-offs."""

    def row(i, pr, kind, own):
        return {
            "i": i,
            "pr": pr,
            "kind": kind,
            "own_day": own,
            "day": 0,
            "title": f"PR {pr}",
            "branch": "",
            "date": "2026-01-01",
        }

    rows = [row(0, None, "origin", None), row(1, 1, "spec", 1), row(2, 2, "code", None)]
    rows += [
        row(3, 3, "code", 1),
        row(4, 4, "close", 1),
        row(5, 5, "other", None),
        row(6, 6, "spec", None),
    ]
    rows += [
        row(7, 7, "other", None),
        row(8, 8, "spec", 2),
        row(9, 9, "code", 1),
        row(10, 10, "code", 2),
    ]
    rows += [row(11, 11, "close", 2), row(12, 12, "other", None)]
    got = {3: ["C1.1"], 9: ["C1.2"], 10: ["C2.1"]}
    built, cols = 0, []
    for r in rows:
        built += len(got.get(r["i"], []))
        cols.append(
            {
                "pr": r["pr"],
                "built": built,
                "written": 4,
                "got": got.get(r["i"], []),
                "open": 0,
                "open_numbered": 0,
            }
        )
    cols[-1].update(open=2, open_numbered=1)

    def ho(hid, to, o, c, how):
        closed = rows[c]["pr"] if c is not None else None
        return {
            "id": hid,
            "source": "Day 01 Notes",
            "to": to,
            "opened": o,
            "closed": c,
            "how": how,
            "text": "a hand-off",
            "opened_pr": rows[o]["pr"],
            "closed_pr": closed,
        }

    hand_offs = [
        ho("H1.1", [2], 4, 8, "picked"),
        ho(None, [3], 4, None, None),
        ho("H2.1", [4], 11, None, None),
    ]
    hand_offs.append(ho(None, [1], 0, 4, "lapsed"))

    def crit(cid, day, tag, ticked=True):
        return {
            "id": cid,
            "day": day,
            "tag": tag,
            "ticked": ticked,
            "claim": f"{cid} never built",
            "replaced_by": [],
        }

    index = [
        crit("C1.1", 1, "new"),
        crit("C1.2", 1, "hold"),
        crit("C2.1", 2, "new"),
        crit("C2.2", 2, "new", False),
    ]

    def prs(*kinds):
        return [{"number": n, "kind": k, "title": "t"} for n, k in enumerate(kinds)]

    days = [
        {
            "day": 1,
            "status": "done",
            "phase": 0,
            "title": "One",
            "criteria": {"total": 2, "ticked": 2},
            "prs": prs("spec", "code", "close"),
        },
        {
            "day": 2,
            "status": "closed",
            "phase": 0,
            "title": "Two",
            "criteria": {"total": 2, "ticked": 1},
            "prs": prs("spec", "code", "close"),
        },
    ]
    where = {
        "rows": [
            {"phase": 0, "days": [1, 2], "stop": 2, "lifted": True, "from_day": None, "cut": False},
            {
                "phase": 1,
                "days": [3, 4],
                "stop": 4,
                "lifted": False,
                "from_day": None,
                "cut": False,
            },
            {"phase": 2, "days": [], "stop": None, "lifted": False, "from_day": 5, "cut": False},
        ],
        "names": {"3": "the third", "4": "the fourth"},
    }
    score_days = {
        "1": {"score": 91.5, "low": "proof", "parts": [{"key": "proof", "name": "Proven"}]},
        "2": {"score": 80.0, "low": "plan", "parts": [{"key": "plan", "name": "On the plan"}]},
    }
    return {
        "rows": rows,
        "days": days,
        "order": [1, 2, 3, 4],
        "criteria_index": index,
        "look_ahead": {
            "columns": cols,
            "hand_offs": hand_offs,
            "built": 3,
            "written": 4,
            "pending": None,
        },
        "now": {
            "generated": "2026-01-02T10:00+00:00",
            "head": "abcdef1",
            "last_pr": 12,
            "current_day": None,
            "next_step": "Day 3: write its day spec",
            "stop_after": 4,
            "open_prs": [],
        },
        "score": {"all": {"score": 90.4, "low": "proof", "parts": []}, "days": score_days},
        "meta": {
            "phases": ["Ground", "Build", "Chain"],
            "stops": [2, 4],
            "where": where,
            "repo_url": None,
        },
    }


def prt_data():
    """Six abilities and nine criteria: one replaced, one written and not built, one naming no ability, one that
    grows two; and the driver's five steps: two merged, a crash that parked on a fault, the park when every Day was
    done, and one still open."""
    names = {
        "rehearse": "Shows",
        "stop": "Stops",
        "loop": "Loops",
        "park": "Parks",
        "recover": "Recovers",
        "see": "Sees",
    }
    abilities = [
        {"key": k, "name": v, "role": "rail" if k == "see" else "rung"} for k, v in names.items()
    ]

    def crit(cid, abilities, state, **more):
        c = {
            "id": cid,
            "day": int(cid[1]),
            "tag": "new",
            "plain": f"{cid} holds.",
            "abilities": abilities,
            "state": state,
            "back": False,
            "replaced_by": [],
            "prs": [],
            "seen": {"last": None, "stops": []},
            "ticked": True,
        }
        return {**c, **more}

    index = [
        crit("C1.10", ["loop"], "proven"),
        crit("C1.1", ["loop"], "proven", back=True),
        crit("C1.2", ["see", "loop"], "unproven"),
        crit("C1.3", ["park"], "proven"),
        crit("C2.1", ["loop"], "replaced", replaced_by=["C2.3"]),
        crit("C2.2", ["park"], "open", ticked=False),
        crit("C2.3", ["loop"], "skipped"),
        crit("C2.4", [], "repair"),
        crit("C2.5", ["see"], "proven"),
    ]
    stories = [
        {"number": n, "day": day, "ability": a}
        for n, day, a in ((1, 1, "loop"), (2, 2, "loop"), (3, None, "loop"), (4, 1, "park"))
    ]

    def step(pr, ended, crashes=0, parks=()):
        return {
            "step": f"Step {pr}",
            "day": 13 if pr else None,
            "pr": pr,
            "ended": ended,
            "crashes": crashes,
            "sessions": [{}] * (1 + crashes),
            "parks": [{"by": b, "line": f"park: {b}"} for b in parks],
        }

    steps = [
        step(90, "merged"),
        step(91, "merged"),
        step(96, "parked", 1, ["fault"]),
        step(None, "parked", 0, ["maintainer"]),
        step(101, "open"),
    ]
    return {
        "criteria_index": index,
        "user_stories": {"abilities": abilities, "stories": stories},
        "driver_runs": {"steps": steps},
        "score": {"abilities": {"loop": {"score": 81.6}}},
        "now": {"head": "abc", "last_pr": 9},
    }


def budget_data(absent=(), commit="abc"):
    """Five token rows over three dates. Priced again with token-usage.py's list prices
    (claude-opus-5-5: 4, 5, 8, 0.20, 20 a million): A is 0.41% off its cost and is split; B, an
    auditor's cache write at the five-minute price, is 2% off and is not; C, the implementer's, is
    exact; D's model has no price; E has no cost_past_150k, so its date's rail is unknown."""

    def tok(date, day, agent, model, cost, past=None, **n):
        row = {"date": date, "day": day, "agent": agent, "model": model, "cost": cost, "replies": 3}
        row.update({k: n.get(k, 0) for k in ("input", "cache_write", "cache_read", "output")})
        if past is not None:
            row["cost_past_150k"] = past
        return row

    opus = "claude-opus-5-5"
    return {
        "tokens": [
            tok(
                "2026-01-01",
                1,
                "main",
                opus,
                1.21,
                0.5,
                input=1000,
                cache_write=100000,
                cache_read=1000000,
                output=10000,
            ),
            tok("2026-01-01", None, "spec-auditor", opus, 1.02, 0.0, cache_write=200000),
            tok(
                "2026-01-02",
                2,
                "implementer",
                opus,
                4.0,
                0.0,
                cache_write=400000,
                cache_read=5000000,
                output=50000,
            ),
            tok("2026-01-02", None, "main", "a-model-with-no-price", 3.0, 1.0, output=10),
            tok("2026-01-03", 2, "defect-rater", opus, 2.0, output=100000),
        ],
        "refusals": [{"date": "2026-01-01", "guard": "read-guard", "refused": 2}],
        "days": [
            {"day": 1, "status": "done", "worked": ["2026-01-01", "2026-01-01"]},
            {"day": 2, "status": "active", "worked": ["2026-01-02", "2026-01-03"]},
        ],
        "data": {"branch": "dashboard-data", "commit": commit, "at": None, "absent": list(absent)},
        "now": {"head": "abcdef1234", "last_pr": 2, "generated": "2026-01-04T09:00+00:00"},
    }


def rings_data():
    """A start with lines before Day 1, two Days and two pull requests on no Day's branch: #3
    merged while Day 1 was open, #6 while Day 2 was."""

    def row(pr, own, kind, **work):
        w = dict.fromkeys(("spec", "context", "prod", "test", "tooling"), 0)
        w.update(work)
        branch = f"day-0{own}/x" if own else "tooling/x" if pr else ""
        return {
            "pr": pr,
            "own_day": own,
            "kind": kind,
            "branch": branch,
            "work": w,
            "date": "2026-01-0" + str(pr or 1),
            "title": f"#{pr}",
        }

    return {
        "rows": [
            row(None, None, "origin", spec=5),
            row(1, 1, "spec", spec=30, context=10),
            row(2, 1, "code", prod=40, test=60),
            row(3, None, "other", tooling=100, test=20),
            row(4, 1, "close", spec=2),
            row(5, 2, "code", prod=10, test=30, context=5),
            row(6, None, "other", tooling=7),
        ],
        "days": [
            {"day": 1, "status": "done", "title": "One"},
            {"day": 2, "status": "active", "title": "Two"},
        ],
        "now": {"head": "abcdef1234", "last_pr": 6, "generated": "2026-01-07T09:00+00:00"},
    }


def main_session(a, b):
    """A main session of clock_data()'s Day 1, busy from `a` to `b`."""
    return {"date": a[:10], "day": 1, "agent": "main", "replies": 3, "from": a, "to": b}


def the_checks(start, end, failed=0, spans=None):
    """A pull request's checks as GitHub's times give them; `spans` only when the stretches were kept."""
    checks = {"start": start, "end": end, "runs": 4, "failed": failed, "pushes": 1}
    if spans:
        checks["spans"] = spans
    return checks


def open_pr(number, kind, opened, merged=None, closed=None, checks=None):
    """A pull request of clock_data()'s Day 1: merged, closed without a merge, or still open."""
    p = {
        "number": number,
        "day": 1,
        "kind": kind,
        "branch": f"b{number}",
        "opened": opened,
        "checks": checks or {"start": None, "end": None, "runs": 0, "failed": 0},
    }
    if merged:
        p["merged"] = merged
    if closed:
        p["closed"] = closed
    return p


def keys_in(rows, keys):
    # one bool per row: a row without one of the keys fails as an assertion, not as a KeyError
    return [all(k in r for k in keys) for r in rows]


def short(stderr):
    """The last line of a node error, its paths taken out, so a failure prints the same on any machine."""
    lines = [x for x in (stderr or "").splitlines() if x.strip()]
    return re.sub(r"\S*[\\/]\S*", "<path>", lines[-1] if lines else "")[:200]
