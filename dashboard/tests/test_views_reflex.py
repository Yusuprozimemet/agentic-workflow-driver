"""Graph 11: one row per step the driver started, counted and drawn. Needs node."""

import json
import re
import subprocess
import unittest

from dashboard.tests.dashboard_views_common import demo_data, load


def runs_data(absent=(), commit="abc"):
    """The example data with the driver's run log as the trial's first five steps had it: two merged untouched, one
    parked by a fault after its first session crashed and merged after the next, one parked for the maintainer
    with no session, one still open."""
    data = demo_data.demo()

    def ses(a, b, cost, denials=0):
        return {
            "session": f"s-{a}",
            "start": a,
            "end": b,
            "cost": cost,
            "denials": denials,
            "fixes": 0,
            "crashed": b is None,
        }

    steps = [
        {
            "step": "Day 13 Track A: C13.1–C13.3, C13.8–C13.9: `bearing/cli.py`, `tests/test_stderr.py`",
            "day": 13,
            "prefix": "day-13/track-a",
            "sessions": [ses("2026-11-10T23:16:41Z", "2026-11-10T23:31:48Z", 0.896, 1)],
            "fixes": 0,
            "crashes": 0,
            "pr": 90,
            "merged": "2026-11-10T23:32:54Z",
            "parks": [],
            "ended": "merged",
        },
        {
            "step": "Day 13 Track B: C13.4–C13.6: `bearing/cli.py`, `tests/test_ingest_limit.py`",
            "day": 13,
            "prefix": "day-13/track-b",
            "sessions": [ses("2026-11-10T23:35:00Z", "2026-11-10T23:44:40Z", 0.7278)],
            "fixes": 0,
            "crashes": 0,
            "pr": 91,
            "merged": "2026-11-10T23:46:18Z",
            "parks": [],
            "ended": "merged",
        },
        {
            "step": "Day 13: the closing PR",
            "day": 13,
            "prefix": "day-13/close-the-day",
            "sessions": [
                ses("2026-11-10T23:47:55Z", None, 0.0),
                ses("2026-11-11T00:00:59Z", "2026-11-11T00:20:40Z", 1.1593),
            ],
            "fixes": 0,
            "crashes": 1,
            "pr": 96,
            "merged": "2026-11-11T00:31:46Z",
            "ended": "parked",
            "parks": [
                {
                    "at": "2026-11-10T23:56:17Z",
                    "by": "fault",
                    "line": "park: the run log names session `s-1` for this step, with no end",
                }
            ],
        },
        {
            "step": "Every day is done.",
            "day": None,
            "prefix": None,
            "sessions": [],
            "fixes": 0,
            "crashes": 0,
            "pr": None,
            "merged": None,
            "parks": [
                {
                    "at": "2026-11-11T00:33:55Z",
                    "line": "park: every day is done",
                    "by": "maintainer",
                }
            ],
            "ended": "parked",
        },
        {
            "step": "Day 14 Track A: C14.1–C14.3: `bearing/ingest/text.py`, `tests/test_sentences.py`",
            "day": 14,
            "prefix": "day-14/track-a",
            "sessions": [ses("2026-11-12T23:14:39Z", "2026-11-12T23:21:05Z", 0.5558, 1)],
            "fixes": 0,
            "crashes": 0,
            "pr": 101,
            "merged": None,
            "parks": [],
            "ended": "open",
        },
    ]
    data["driver_runs"] = {
        "source": "docs/dashboard/driver-runs.json",
        "counted": "2026-11-16T15:06:00+01:00",
        "level_2": {"run": 0, "of": 15},
        "steps": steps,
        "parks": None,
    }
    data["data"] = dict(
        data.get("data") or {}, branch="dashboard-data", commit=commit, absent=list(absent)
    )
    views = load("spec_drift_views", "spec_drift_views.py")
    data["protein"], data["reflex"] = views.protein(data), views.reflex(data)
    return data


class ReflexTest(unittest.TestCase):
    """reflex(): graph 11, one row per step the driver started, counted from its run log."""

    def views(self):
        return load("spec_drift_views", "spec_drift_views.py")

    def test_its_counts_are_the_proteins_in_real_runs(self):
        v = self.views()
        for data in (demo_data.demo(), runs_data()):
            r = v.reflex(data)
            run = next(c["run"] for c in v.protein(data)["chains"] if c["run"])
            c = r["counts"]
            self.assertEqual(
                [c["steps"], c["parks"], c["crashed"], c["open"], c["merged"]],
                [
                    run["of"],
                    len(run["parks"]),
                    len(run["crashes"]),
                    len(run["open"]),
                    len(run["merged"]),
                ],
            )
        self.assertEqual(
            [c["steps"], c["parks"], c["crashed"], c["open"], c["merged"]], [5, 2, 1, 1, 2]
        )

    def test_one_row_per_step_in_run_log_order_with_its_sessions_parks_and_pull_request(self):
        r = self.views().reflex(runs_data())
        self.assertEqual(r["zone"], "UTC+1")
        self.assertEqual(
            [[x["label"], x["sub"]] for x in r["rows"]],
            [
                ["Day 13 Track A", "project's Day 13 · C13.1–C13.3, C13.8–C13.9"],
                ["Day 13 Track B", "project's Day 13 · C13.4–C13.6"],
                ["Day 13: the closing PR", "project's Day 13"],
                ["Every day is done.", "no project Day"],
                ["Day 14 Track A", "project's Day 14 · C14.1–C14.3"],
            ],
        )
        self.assertEqual(
            [[s["crashed"] for s in x["sessions"]] for x in r["rows"]],
            [[False], [False], [True, False], [], [False]],
        )
        self.assertEqual(
            [[[p["by"], p["up"], p["back"]] for p in x["parks"]] for x in r["rows"]],
            [[], [], [["fault", 0, 1]], [["maintainer", None, None]], []],
        )
        self.assertEqual(
            [[x["pr"]["number"], x["pr"]["state"]] if x["pr"] else None for x in r["rows"]],
            [[90, "merged"], [91, "merged"], [96, "merged"], None, [101, "open"]],
        )
        self.assertEqual(
            [x["fin"] for x in r["rows"]], ["merged", "merged", "fault", "maint", "still"]
        )
        self.assertEqual(
            [x["end"] for x in r["rows"]],
            [
                "Merged, with no park",
                "Merged, with no park",
                "Parked by a fault, then merged",
                "Parked for the maintainer",
                "Still open, no park so far",
            ],
        )
        self.assertEqual(r["rows"][2]["end_sub"], "2 sessions, 1 crashed · 20 min · $1.16")

    def test_a_park_says_when_the_next_session_started_and_never_a_wait(self):
        r = self.views().reflex(runs_data())
        self.assertEqual(
            [re.findall(r"\d+ minutes? later", p["later"]) for x in r["rows"] for p in x["parks"]],
            [["5 minutes later"], []],
        )
        self.assertEqual(
            [p["later"] for x in r["rows"] for p in x["parks"]],
            [
                "the next session started 5 minutes later",
                "no session started after it in this step",
            ],
        )
        self.assertEqual(r["tips"]["s2p0"]["t"], "Parked by a fault · 11 Nov 00:56 (UTC+1)")
        # the replay says these lines at its Park beat: a park is where the step parked and went on, not a climb
        self.assertEqual(
            [r["tips"]["s2p0"]["l"][0].split(". ")[1], r["tips"]["s2p0"]["l"][1][:24]],
            ["It parked after session 1 of 2, which crashed.", "It went on at session 2:"],
        )
        self.assertEqual(
            r["tips"]["s2p0"]["l"],
            [
                "The driver or the kit was at fault. It parked after session 1 of 2, which crashed.",
                "It went on at session 2: the next session started 5 minutes later.",
                "How long a person was needed is not known: the park names no issue.",
            ],
        )
        self.assertEqual(
            r["tips"]["s3p0"]["l"][:2],
            [
                "A decision that is the maintainer's. It parked before any session ran.",
                "It did not go on: no session started after it in this step.",
            ],
        )
        words = json.dumps(r, ensure_ascii=False).lower()
        self.assertEqual(re.findall(r"\bwait(?:ed|ing)?\b|\banswer\w*", words), [])

    def test_the_figures_line_counts_steps_parks_sessions_and_merges(self):
        r = self.views().reflex(runs_data())
        self.assertEqual(
            [[f["num"], f["small"], f["what"]] for f in r["figs"]],
            [
                ["5", None, "steps the driver started"],
                ["2", "of 4 ended", "finished without a park"],
                ["1", None, "session a step, at the median"],
                ["3", "of 4 opened", "pull requests merged"],
            ],
        )
        self.assertEqual(
            r["figs"][0]["sub"],
            "3 on the project's Day 13, 1 on Day 14 and 1 with no Day. All on 2 dates: too few to judge by.",
        )
        self.assertEqual(r["level_2"], {"run": 0, "of": 15})

    def test_its_words_say_one_row_a_step_and_name_the_table(self):
        # four steps: a track and a close on Day 13, a step with no Day, a step on Day 22; then the step with no
        # Day alone
        data = runs_data()
        steps = data["driver_runs"]["steps"]
        steps[4]["day"] = 22
        data["driver_runs"]["steps"] = [steps[0], steps[2], steps[3], steps[4]]
        r = self.views().reflex(data)
        days = re.findall(r", on (\d+ Days?) of the trial project, one row each\.", r["aria"])
        self.assertEqual(days, ["2 Days"])
        self.assertEqual(
            r["aria"],
            "4 steps the driver started, on 2 Days of the trial project, one row each. "
            "1 of the 3 that ended needed no park; 2 parks stopped a step for a person.",
        )
        self.assertEqual(r["hint"][:40], "Open the table for every step: its sessi")
        self.assertEqual(
            r["hint"],
            "Open the table for every step: its sessions, its minutes, its parks and its pull request. "
            "Only 4 steps on 2 dates are counted: the table is true, and proves little yet.",
        )
        data["driver_runs"]["steps"] = [steps[3]]
        aria = self.views().reflex(data)["aria"]
        self.assertEqual(aria.split(". ")[0], "1 step the driver started, in one row")
        self.assertEqual(
            aria,
            "1 step the driver started, in one row. "
            "0 of the 1 that ended needed no park; 1 park stopped a step for a person.",
        )

    def test_the_table_has_one_row_a_step_in_run_log_order_and_a_row_of_totals(self):
        t = self.views().reflex(runs_data()).get("table")
        self.assertIsNotNone(t, "reflex() gives no table")
        self.assertEqual(t["summary"], "The 5 steps, one row each")
        self.assertEqual(
            t["head"],
            [
                "#",
                "Project's Day",
                "Step",
                "Sessions",
                "Minutes",
                "Parked",
                "Pull request",
                "How it ended",
            ],
        )
        # a row is first when the project's Day changes; a cell with nothing to say is None, drawn as a dash
        self.assertEqual(
            [(r["first"], r["fin"], r["cells"]) for r in t["rows"]],
            [
                (
                    True,
                    "merged",
                    [1, "Day 13", "Track A", "1", 15, None, "#90 merged", "Merged, with no park"],
                ),
                (
                    False,
                    "merged",
                    [2, "Day 13", "Track B", "1", 10, None, "#91 merged", "Merged, with no park"],
                ),
                (
                    False,
                    "fault",
                    [
                        3,
                        "Day 13",
                        "Closing PR",
                        "2, 1 crashed",
                        20,
                        "by a fault, went on",
                        "#96 merged",
                        "Parked by a fault, then merged",
                    ],
                ),
                (
                    True,
                    "maint",
                    [
                        4,
                        "no Day",
                        "Every day is done.",
                        None,
                        None,
                        "for the maintainer, stayed",
                        None,
                        "Parked for the maintainer",
                    ],
                ),
                (True, "still", [5, "Day 14", "Track A", "1", 6, None, "#101 open", "Still open"]),
            ],
        )
        self.assertEqual(
            t["foot"],
            [None, "5 steps", "5, 1 crashed", 51, "2 parks, 1 stayed", "3 merged, 1 open", None],
        )

    def test_the_table_names_a_spec_step_and_a_review_and_says_when_nothing_parked(self):
        data = runs_data()
        steps = data["driver_runs"]["steps"][:2]
        steps[0]["prefix"], steps[1]["prefix"] = "day-13/spec-limits", "review"
        data["driver_runs"]["steps"] = steps
        t = self.views().reflex(data).get("table")
        self.assertIsNotNone(t, "reflex() gives no table")
        self.assertEqual(
            [r["cells"][2] for r in t["rows"]],
            ["Spec read against the code", "Track B, the review"],
        )
        self.assertEqual(t["foot"], [None, "2 steps", "2", 25, "no park", "2 merged", None])

    def test_a_last_park_whose_pull_request_merged_went_on_in_the_table_and_in_the_findings(self):
        # no session after the park, but the step's pull request merged: the step went on
        data = runs_data()
        step = data["driver_runs"]["steps"][2]
        step["sessions"] = step["sessions"][:1]
        data["driver_runs"]["steps"] = [step]
        r = self.views().reflex(data)
        self.assertIsNotNone(r.get("table"), "reflex() gives no table")
        self.assertEqual(r["table"]["rows"][0]["cells"][5], "by a fault, went on")
        self.assertEqual(
            [f[1][-22:] for f in r["finds"] if f[0] == "fault"], [" a fault, and went on."]
        )

    def test_the_table_of_one_step_with_no_session_says_so_in_its_totals(self):
        data = runs_data()
        data["driver_runs"]["steps"] = [data["driver_runs"]["steps"][3]]
        t = self.views().reflex(data).get("table")
        self.assertIsNotNone(t, "reflex() gives no table")
        self.assertEqual(t["summary"], "The 1 step, in one row")
        self.assertEqual(
            t["foot"],
            [None, "1 step", "no session", 0, "1 park, 1 stayed", "no pull request", None],
        )

    def test_with_the_run_log_or_the_data_branch_missing_it_says_so_and_draws_nothing(self):
        v = self.views()
        self.assertEqual(
            [
                bool(v.reflex(runs_data(**k))["missing"])
                for k in ({}, {"commit": None}, {"absent": ["driver-runs.json"]})
            ],
            [False, True, True],
        )
        self.assertEqual(
            v.reflex(runs_data(commit=None))["missing"],
            "the dashboard-data branch is missing, so no step of the driver is drawn.",
        )
        self.assertEqual(
            v.reflex(runs_data(absent=["driver-runs.json"]))["missing"],
            "the dashboard-data branch has no driver-runs.json, so no step of the driver is drawn.",
        )
        data = runs_data()
        data["driver_runs"] = {
            "source": "docs/dashboard/driver-runs.json",
            "counted": None,
            "level_2": None,
            "steps": None,
            "parks": None,
        }
        self.assertEqual(
            v.reflex(data)["missing"],
            "the driver's run log is not counted for this project yet, so no step is drawn.",
        )
        self.assertEqual(v.reflex(data)["rows"], [])
        self.assertIsNone(v.reflex(runs_data())["missing"])

    def test_each_step_has_its_kind_from_its_branch_prefix(self):
        prefixes = [
            "day-20/spec",
            "day-21/spec-the-premise",
            "day-13/track-a",
            "day-13/close-the-day",
            "review",
            None,
            "hotfix/x",
            "day-13/close-other",
            "day-13/spec-x",
            "day-13/track-a/b",
        ]
        data = runs_data()
        data["driver_runs"]["steps"] = [
            {
                "step": f"Step {i}.",
                "day": 13,
                "prefix": p,
                "sessions": [],
                "parks": [],
                "pr": None,
                "ended": "open",
            }
            for i, p in enumerate(prefixes)
        ]
        rows = self.views().reflex(data)["rows"]
        self.assertEqual(len(rows), 10)
        # only the close's own branch is a close, and a track's branch has one part after the Day
        self.assertEqual(
            [r.get("kind") for r in rows],
            ["spec", "spec", "track", "close", "review", "none", "none", "none", "spec", "none"],
        )


# rfxShow() from dashboard.js on the data from stdin (`rfx_force`, when given, instead of the model's graph 11), on a
# document that keeps every node it makes: the figures, the trial for level 2's boxes and its label, the table as
# drawn, the folded lists, what the reason line says and what was logged. The table's fold starts hidden, so that
# only a draw shows it.
RFX = r"""
const fs = require("fs"), vm = require("vm"), els = {}, made = [];
const node = tag => { const n = { tag, attrs: {}, kids: [], style: {}, dataset: {}, hidden: false, on: {}, classList: { add() {}, remove() {} },
  setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return this.attrs[k]; }, appendChild(c) { this.kids.push(c); return c; },
  append(...c) { this.kids.push(...c); }, replaceChildren(...c) { if (c.some(Array.isArray)) throw new Error("array"); this.kids = c; },
  addEventListener(t, fn) { this.on[t] = fn; }, getBoundingClientRect: () => ({ left: 0, bottom: 0 }) };
  Object.defineProperty(n, "className", { set(v) { n.attrs.class = v; }, get() { return n.attrs.class || ""; } });
  made.push(n); return n; };
const document = { createElementNS: (ns, tag) => node(tag), createElement: node, addEventListener() {} };
const $ = id => els[id] || (els[id] = node(id));
const logged = [];
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")), document, $, made, logged, innerWidth: 1200, innerHeight: 800,
  console: { error: x => logged.push(String(x)) } });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const M = model(DATA), R = DATA.rfx_force || M.rfx, is = c => made.filter(e => (e.attrs.class || "").split(" ").includes(c));
  const text = e => typeof e === "string" ? e : e == null ? "" : (e.textContent || "") + (e.kids || []).map(text).join("");
  $("rfx-steps").hidden = true;
  const drew = typeof rfxShow === "function" ? rfxShow(R, $) : null;
  ({ empty: R.empty || null, error: R.error || null, drew, logged, none: [$("rfx-none").hidden, $("rfx-none").textContent || null], figs: $("rfx-figs").kids.length, finds: $("rfx-finds").kids.length,
     bends: $("rfx-bends").kids.length, aria: $("rfx-table").attrs["aria-label"] || null,
     table: { summary: $("rfx-steps-n").textContent || null,
       head: is("rfx-head").flatMap(tr => tr.kids.map(th => [text(th), th.attrs.class || null])),
       shown: [$("rfx-steps").hidden, $("rfx-none").hidden],
       rows: is("rfx-row").map(tr => ({ first: tr.attrs.class.split(" ").includes("first"), cells: tr.kids.map(text),
         end: tr.kids[tr.kids.length - 1].kids[0].attrs.class })),
       dashes: is("nil").length, foot: is("rfx-foot").map(tr => tr.kids.map(td => [text(td), td.attrs.colspan || null]))[0] || null },
     trial: { boxes: is("box").length, run: is("box").filter(e => e.attrs.class.split(" ").includes("run")).length,
       label: $("rfx-l2").attrs["aria-label"] || null, hidden: $("rfx-l2").hidden,
       key: [$("rfx-l2-k").hidden, $("rfx-l2-of").textContent || null] } })`, ctx)));
"""


class ReflexPageTest(unittest.TestCase):
    """Graph 11 drawn by the page: the figures, the trial for level 2, the table of steps and the folded lists reflex() made."""

    def draw(self, data):
        reconcile = load("dashboard_reconcile", "dashboard-reconcile.py")
        out = subprocess.run(
            ["node", "-e", RFX, reconcile.SCRIPT],
            input=json.dumps(data),
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(out.returncode, 0, out.stderr[-600:])
        return json.loads(out.stdout)

    def test_the_figures_and_the_folded_lists_are_drawn_for_every_step(self):
        v = load("spec_drift_views", "spec_drift_views.py")
        for data in (demo_data.demo(), runs_data()):
            data["reflex"] = r = v.reflex(data)
            got = self.draw(data)
            self.assertEqual(
                [got["figs"], got["finds"], got["bends"]],
                [len(r["figs"]), len(r["finds"]), len(r["bends"])],
            )
            # the table is named by the sentence reflex() made for it
            self.assertEqual(got["aria"] == r["aria"], True)
        self.assertEqual(got["figs"], 4)

    def test_the_table_is_drawn_cell_for_cell_as_reflex_made_it_and_stays_closed(self):
        v = load("spec_drift_views", "spec_drift_views.py")
        data = runs_data()
        data["reflex"] = r = v.reflex(data)
        t = self.draw(data)["table"]
        self.assertEqual((t["summary"], t["shown"]), ("The 5 steps, one row each", [False, True]))
        self.assertEqual([x[0] for x in t["head"]], (r.get("table") or {}).get("head"))
        self.assertEqual([x[1] for x in t["head"]], ["r", None, None, "r", "r", None, None, None])
        self.assertEqual([x["first"] for x in t["rows"]], [True, False, False, True, True])
        # a cell with nothing is a dash
        want = [
            ["—" if c is None else str(c) for c in row["cells"]]
            for row in (r.get("table") or {}).get("rows", [])
        ]
        self.assertEqual([x["cells"] for x in t["rows"]], want)
        self.assertEqual(len(want), 5)
        self.assertEqual(
            [x["end"] for x in t["rows"]],
            ["end merged", "end merged", "end fault", "end maint", "end still"],
        )
        self.assertEqual(t["dashes"], 6)
        self.assertEqual(
            t["foot"],
            [
                ["", None],
                ["5 steps", "2"],
                ["5, 1 crashed", None],
                ["51", None],
                ["2 parks, 1 stayed", None],
                ["3 merged, 1 open", None],
                ["", None],
            ],
        )

    def test_with_no_step_or_a_failed_model_the_fold_is_hidden_and_the_reason_is_said(self):
        v = load("spec_drift_views", "spec_drift_views.py")
        data = runs_data()
        data["reflex"] = v.reflex(data)
        got = {}
        for name, force in (
            ("empty", {"empty": "no step yet."}),
            ("error", {"error": "boom"}),
            ("throws", {"figs": None}),
        ):
            g = self.draw(dict(data, rfx_force=force))
            got[name] = [g["drew"], g["table"]["shown"], g["none"][1], g["logged"][:1]]
        self.assertEqual(got["empty"], [False, [True, False], "Not measured yet: no step yet.", []])
        self.assertEqual(
            got["error"],
            [False, [True, False], "This graph could not be drawn: boom", ["rfx: boom"]],
        )
        self.assertEqual(got["throws"][:2], [False, [True, False]])
        self.assertEqual((got["throws"][2] or "")[:30], "This graph could not be drawn:")
        self.assertEqual(len(got["throws"][3]), 1)
        self.assertEqual(self.draw(data)["drew"], True)

    def test_the_trial_for_level_2_is_a_box_for_each_pull_request_it_asks_for(self):
        v = load("spec_drift_views", "spec_drift_views.py")
        got = []
        for l2 in ({"run": 17, "of": 15}, {"run": 3, "of": 5}, None, {"run": 2, "of": 0}):
            data = runs_data()
            data["driver_runs"]["level_2"] = l2
            data["reflex"] = v.reflex(data)
            got.append(self.draw(data)["trial"])
        # more pull requests in a row than the plan asks for fill every box; no trial, or one that asks for
        # none, draws no bar
        self.assertEqual(
            [[t["boxes"], t["run"], t["hidden"]] for t in got],
            [[15, 15, False], [5, 3, False], [0, 0, True], [0, 0, True]],
        )
        self.assertEqual(
            [t["label"] for t in got],
            [
                "Trial for level 2: 17 of 15 in a row",
                "Trial for level 2: 3 of 5 in a row",
                None,
                None,
            ],
        )
        # the fold's key says how many the trial asks for, and with no trial it names none
        self.assertEqual(
            [t["key"] for t in got],
            [[False, "15"], [False, "5"], [True, None], [True, None]],
        )

    def test_with_the_run_log_missing_nothing_is_drawn(self):
        data = runs_data(absent=["driver-runs.json"])
        data["reflex"] = load("spec_drift_views", "spec_drift_views.py").reflex(data)
        got = self.draw(data)
        self.assertEqual(
            [got["empty"], got["figs"], got["trial"]["boxes"]],
            [
                "the dashboard-data branch has no driver-runs.json, so no step of the driver is drawn.",
                0,
                0,
            ],
        )

    def test_the_reflex_reconciles_with_the_proteins(self):
        reconcile = load("dashboard_reconcile", "dashboard-reconcile.py")
        v = load("spec_drift_views", "spec_drift_views.py")
        data = runs_data()
        data["reflex"] = v.reflex(data)
        m = reconcile.model(data)
        self.assertEqual(
            reconcile.rfx_line(m),
            (
                True,
                (
                    "reflex: 5 steps, 2 parks, 1 crashed (1 session), 1 open | proteins' real runs: "
                    "5, 2, 1, 1: agree"
                ),
            ),
        )
        line = reconcile.rfx_line(reconcile.model(demo_data.demo()))
        self.assertTrue(line[0], line[1])
        # with no arc drawn, a count of steps by the proteins disagrees
        gone = {**m, "rfx": {"empty": "no step is drawn."}}
        self.assertEqual(
            reconcile.rfx_line(gone),
            (
                False,
                "reflex: not drawn (no step is drawn.) | proteins' real runs: 5 steps: DISAGREE",
            ),
        )


if __name__ == "__main__":
    unittest.main()
