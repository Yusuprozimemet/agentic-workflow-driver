"""Graph 10: every date on one clock, counted by its rules. Needs node."""

import json
import shutil
import subprocess
import unittest

from dashboard.tests.dashboard_views_common import (
    demo_data,
    load,
    main_session,
    open_pr,
    the_checks,
)


def clock_data(absent=(), commit="abc"):
    """Graph 10's times: a session past midnight, a wait across 05:00, two implementer sessions at once, the main
    session and an auditor at once, pull requests merged on two dates, one opened on the date before."""

    def s(agent, day, a, b, replies=5, **kw):
        return {
            "date": a[:10],
            "day": day,
            "agent": agent,
            "replies": replies,
            **kw,
            "from": a,
            "to": b,
        }

    def pr(number, day, kind, opened, merged=None):
        p = {
            "number": number,
            "day": day,
            "kind": kind,
            "branch": f"b{number}",
            "opened": opened,
            "checks": {"start": opened, "end": opened, "runs": 1, "failed": 0},
        }
        if merged:
            p["merged"] = merged
        return p

    return {
        "clock": {
            "sessions": [
                s(
                    "main",
                    1,
                    "2026-03-02T09:00:00+01:00",
                    "2026-03-02T12:00:00+01:00",
                    30,
                    ran={"tests": 120, "checks": 900, "other": 30},
                    runs=[["2026-03-02T08:30:00Z", "2026-03-02T08:45:00Z", "checks"]],
                ),
                s("spec-auditor", 1, "2026-03-02T09:30:00+01:00", "2026-03-02T09:50:00+01:00", 4),
                s("implementer", 1, "2026-03-02T10:00:00+01:00", "2026-03-02T11:00:00+01:00"),
                s(
                    "implementer",
                    1,
                    "2026-03-02T10:30:00+01:00",
                    "2026-03-02T11:30:00+01:00",
                    ran={"tests": 600},
                ),
                s(
                    "main",
                    1,
                    "2026-03-02T23:30:00+01:00",
                    "2026-03-03T01:30:00+01:00",
                    12,
                    ran={"other": 1200},
                ),
                s(
                    "main",
                    2,
                    "2026-03-03T04:30:00+01:00",
                    "2026-03-03T05:40:00+01:00",
                    8,
                    ran={"tests": 2400, "other": 300},
                    runs=[["2026-03-03T03:50:00Z", "2026-03-03T04:20:00Z", "tests"]],
                ),
                s("main", 2, "2026-03-03T09:00:00+01:00", "2026-03-03T11:00:00+01:00", 20),
                s(
                    "general-purpose",
                    2,
                    "2026-03-03T10:30:00+01:00",
                    "2026-03-03T11:45:00+01:00",
                    3,
                ),
            ],
            "prs": [
                pr(10, 1, "code", "2026-03-02T09:00:00Z", "2026-03-02T09:40:00Z"),
                pr(11, 1, "close", "2026-03-02T20:00:00Z", "2026-03-03T10:00:00Z"),
                pr(12, 2, "spec", "2026-03-03T08:00:00Z", "2026-03-03T08:05:00Z"),
                pr(13, 2, "code", "2026-03-03T09:00:00Z"),
                pr(14, None, "other", "2026-03-02T21:00:00Z", "2026-03-02T23:10:00Z"),
            ],
        },
        "counted": {"at": "2026-03-03T18:00:00+01:00"},
        "data": {"branch": "dashboard-data", "commit": commit, "absent": list(absent)},
        "days": [
            {"day": 1, "status": "done", "title": "One"},
            {"day": 2, "status": "active", "title": "Two"},
        ],
        "now": {"head": "abcdef1234", "last_pr": 14, "generated": "2026-03-03T19:00+00:00"},
    }


# What graph 10 counted itself in dashboard.js up to #239 (clockGraph's lanes, waits, `ran`, merges and lower median),
# run in node on each data set before the counting moved to spec_drift_views.actogram: per date, the lanes' busy
# minutes, their waits on commands, the waits on tests, GitHub's checks and other commands, the pull requests merged
# and their median wait, in minutes rounded to 0.1.
# fmt: off
OLD_CLOCK_DEMO = {
    "2026-10-01": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 55],
    "2026-10-02": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 25],
    "2026-10-03": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 195],
    "2026-10-04": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 55],
    "2026-10-05": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 25],
    "2026-10-06": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 195],
    "2026-10-07": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 55],
    "2026-10-08": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 25],
    "2026-10-09": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 195],
    "2026-10-10": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 55],
    "2026-10-11": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 25],
    "2026-10-12": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 195],
    "2026-10-13": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 55],
    "2026-10-14": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 25],
    "2026-10-15": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 195],
    "2026-10-16": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 1, 55],
    # the demo's tooling pull request #119 merged on 17 Oct too, open 22 minutes: two merges, their lower median 22
    "2026-10-17": [{"main": 430, "implementer": 60, "auditors": 25}, {"main": 0, "implementer": 0, "auditors": 0}, [0, 0, 0], 2, 22],
}
OLD_CLOCK_FIXTURE = {
    "2026-03-02": [{"main": 330, "implementer": 90, "auditors": 20}, {"main": 53.9, "implementer": 10, "auditors": 0}, [26.3, 15, 22.6], 2, 40],
    "2026-03-03": [{"main": 160, "other": 75}, {"main": 28.6, "other": 0}, [25.7, 0, 2.9], 2, 5],
}
# fmt: on


def fig_of(x):
    """A date's figures in OLD_CLOCK_*'s form, from actogram()'s date or graph 10's `fig`."""
    return [x["lanes"], x["waits"], x["ran"], x["merged"], x["median"]]


ACT = r"""
const fs = require("fs"), vm = require("vm");
const ctx = vm.createContext({ DATA: JSON.parse(fs.readFileSync(0, "utf8")) });
console.log(JSON.stringify(vm.runInContext(fs.readFileSync(process.argv[1], "utf8") + `
  const g = model(DATA).g10; g.error ? g : g.dates.map(x => [x.date, x.fig])`, ctx)));
"""


class ActogramTest(unittest.TestCase):
    """actogram(): every date on one clock, 05:00 to 05:00, counted by graph 10's rules."""

    def act(self, data):
        return load("spec_drift_views", "spec_drift_views.py").actogram(data)

    def test_the_figures_per_date_are_graph_10s(self):
        for data, old in ((demo_data.demo(), OLD_CLOCK_DEMO), (clock_data(), OLD_CLOCK_FIXTURE)):
            a = self.act(data)
            self.assertEqual([x["date"] for x in a["dates"]], sorted(old))
            for x in a["dates"]:
                self.assertEqual(fig_of(x), old[x["date"]], x["date"])

    def test_a_date_runs_from_05_00_to_05_00_on_the_sessions_clock(self):
        a = self.act(clock_data())
        self.assertEqual(a["zone"], "UTC+01:00")
        evening, next_day = a["dates"]
        # 23:30 to 01:30 stays on the evening's row, past midnight (minute 1140)
        self.assertIn([1110, 1230, "main"], evening["segs"])
        # a wait from 04:50 to 05:20 is split at 05:00
        self.assertEqual(evening["wait_segs"][-1], [1430, 1440, "tests", 0])
        self.assertEqual(next_day["wait_segs"], [[0, 20, "tests", 0]])
        self.assertEqual(
            (evening["label"], evening["days"], evening["up_to"]), ("2 Mar", [1, 2], 1440)
        )
        self.assertEqual(next_day["up_to"], 780)
        # a pull request merged at 02:00 is the evening's merge, not the next date's
        d = clock_data()
        d["clock"]["prs"].append(
            {
                "number": 15,
                "day": 1,
                "kind": "code",
                "branch": "b15",
                "opened": "2026-03-02T23:00:00+01:00",
                "merged": "2026-03-03T02:00:00+01:00",
                "checks": {"start": None, "end": None, "runs": 0, "failed": 0},
            }
        )
        evening, next_day = self.act(d)["dates"]
        self.assertEqual(
            [(m["pr"], m["from"], m["at"]) for m in evening["merges"] if m["pr"] == 15],
            [(15, 1080, 1260)],
        )
        self.assertNotIn(15, [m["pr"] for m in next_day["merges"]])

    def test_two_sessions_busy_at_once_count_once(self):
        evening, next_day = self.act(clock_data())["dates"]
        self.assertEqual((evening["busy"], evening["main"]), (330, 330))
        self.assertEqual((next_day["busy"], next_day["main"]), (205, 160))
        self.assertEqual(next_day["segs"], [[0, 40, "main"], [240, 360, "main"], [360, 405, "sub"]])

    def test_a_merge_opened_before_the_rows_05_00_is_cut_and_keeps_its_wait(self):
        evening, next_day = self.act(clock_data())["dates"]
        marks = lambda d: [(m["pr"], m["at"], m["from"], m["wait"], m["cut"]) for m in d["merges"]]
        self.assertEqual(marks(evening), [(10, 340, 300, 40, False), (14, 1150, 1020, 130, False)])
        self.assertEqual(marks(next_day), [(11, 360, 0, 840, True), (12, 245, 240, 5, False)])

    def test_the_totals(self):
        t = self.act(clock_data())["totals"]
        self.assertEqual((t["dates"], t["first"], t["last"]), (2, "2026-03-02", "2026-03-03"))
        self.assertEqual((t["busy"], t["main"], t["merged"], t["median"]), (535, 490, 4, 40))
        self.assertEqual((t["over_hour"], t["longest"]), (2, {"pr": 11, "wait": 840}))
        self.assertEqual((t["after_midnight"], t["whole"]), (1, 1))

    def test_the_banner_when_the_sessions_are_not_on_the_data_branch(self):
        self.assertIsNone(self.act(clock_data())["missing"])
        absent = self.act(clock_data(absent=["sessions.json"]))["missing"]
        self.assertRegex(
            absent, r"^the dashboard-data branch has no sessions.json, so no session is drawn"
        )
        gone = self.act(clock_data(commit=None))["missing"]
        self.assertRegex(gone, r"^the dashboard-data branch is missing, so no session is drawn")

    @unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
    def test_graph_10_reads_its_figures_from_the_actogram(self):
        reconcile = load("dashboard_reconcile", "dashboard-reconcile.py")
        for data, old in ((demo_data.demo(), OLD_CLOCK_DEMO), (clock_data(), OLD_CLOCK_FIXTURE)):
            data = {**data, "actogram": self.act(data)}
            out = subprocess.run(
                ["node", "-e", ACT, reconcile.SCRIPT],
                input=json.dumps(data),
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(out.returncode, 0, out.stderr[:800])
            for date, fig in json.loads(out.stdout):
                self.assertEqual(fig_of(fig), old[date], date)

    @unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
    def test_the_actogram_reconciles_with_graph_10(self):
        reconcile = load("dashboard_reconcile", "dashboard-reconcile.py")
        for data in (clock_data(), demo_data.demo()):
            data = {**data, "actogram": self.act(data)}
            agree, line = reconcile.act_line(reconcile.model(data))
            self.assertTrue(agree, line)
            self.assertRegex(line, r"^actogram: \d+ dates, busy [\d.]+ h .*: agree$")

    def test_a_date_has_its_weekday(self):
        evening, next_day = self.act(clock_data())["dates"]
        self.assertEqual((evening["weekday"], evening["label"]), ("Mon", "2 Mar"))
        self.assertEqual((next_day["weekday"], next_day["label"]), ("Tue", "3 Mar"))

    def test_the_sub_agents_are_one_lane_two_of_them_at_once_counted_once(self):
        evening, next_day = self.act(clock_data())["dates"]
        # the auditor is busy from 09:30 to 09:50 while the main session is too, and stays in the lane;
        # the two implementers are both busy from 10:30 to 11:00, counted once
        self.assertEqual((evening["subs"], evening["sub"]), ([[270, 290], [300, 390]], 110))
        self.assertEqual((next_day["subs"], next_day["sub"]), ([[330, 405]], 75))
        # the figures graph 10 reads are as they were
        self.assertEqual(fig_of(evening), OLD_CLOCK_FIXTURE["2026-03-02"])

    def test_two_main_sessions_busy_at_once(self):
        # two implementers at once are not two main sessions
        evening, next_day = self.act(clock_data())["dates"]
        self.assertEqual((evening["two"], evening["two_min"]), ([], 0))
        self.assertEqual((next_day["two"], next_day["two_min"]), ([], 0))
        # two more main sessions inside the one busy from 09:00 to 12:00: 10:00 to 10:30 and 10:15 to 10:45
        d = clock_data()
        d["clock"]["sessions"] += [
            main_session("2026-03-02T10:00:00+01:00", "2026-03-02T10:30:00+01:00"),
            main_session("2026-03-02T10:15:00+01:00", "2026-03-02T10:45:00+01:00"),
        ]
        evening, next_day = self.act(d)["dates"]
        self.assertEqual((evening["two"], evening["two_min"]), ([[300, 345]], 45))
        self.assertEqual((evening["busy"], evening["main"]), (330, 330))
        self.assertEqual(next_day["two"], [])

    def test_a_wait_names_the_lane_it_is_drawn_in(self):
        d = clock_data()
        # the implementer busy from 10:00 to 11:00 waits on tests from 10:10 to 10:20
        d["clock"]["sessions"][2]["runs"] = [
            ["2026-03-02T09:10:00Z", "2026-03-02T09:20:00Z", "tests"]
        ]
        evening, next_day = self.act(d)["dates"]
        self.assertEqual([s[3] for s in evening["wait_segs"]], [0, 1, 0])
        self.assertEqual(
            evening["wait_segs"],
            [[270, 285, "checks", 0], [310, 320, "tests", 1], [1430, 1440, "tests", 0]],
        )
        self.assertEqual(next_day["wait_segs"], [[0, 20, "tests", 0]])

    def test_the_pull_requests_open_on_a_date(self):
        d = clock_data()
        d["clock"]["prs"] += [
            open_pr(20, "code", "2026-03-02T05:00:00Z", merged="2026-03-02T06:00:00Z"),
            # opened while #20 is open: half height
            open_pr(21, "spec", "2026-03-02T05:30:00Z", merged="2026-03-02T05:45:00Z"),
            # opened after both closed: full height; its kind is none the page draws
            open_pr(22, "dashboard", "2026-03-02T06:30:00Z", merged="2026-03-02T06:40:00Z"),
            open_pr(23, "code", "2026-03-02T07:00:00Z", closed="2026-03-02T07:20:00Z"),
        ]
        evening, next_day = self.act(d)["dates"]
        keys = ("pr", "from", "to", "kind", "half", "state", "wait", "cut", "day")
        bars = lambda x: [tuple(p[k] for k in keys) for p in x["prs"]]
        self.assertEqual([p["pr"] for p in evening["prs"] if p["half"]], [21, 14])
        self.assertEqual(
            bars(evening),
            [
                (20, 60, 120, "code", False, "merged", 60, False, 1),
                (21, 90, 105, "spec", True, "merged", 15, False, 1),
                (22, 150, 160, "other", False, "merged", 10, False, 1),
                (23, 180, 200, "code", False, "closed", 20, False, 1),
                (10, 300, 340, "code", False, "merged", 40, False, 1),
                # merged on the next date: open to this date's end
                (11, 960, 1440, "close", False, "merged", 840, False, 1),
                (14, 1020, 1150, "other", True, "merged", 130, False, None),
            ],
        )
        self.assertEqual(
            bars(next_day),
            [
                # opened before the row's 05:00: cut at its start, its whole wait kept
                (11, 0, 360, "close", False, "merged", 840, True, 1),
                (12, 240, 245, "spec", True, "merged", 5, False, 2),
                # still open: to the date's end, with no wait
                (13, 300, 1440, "code", True, "open", None, False, 2),
            ],
        )
        self.assertEqual((evening["open"], next_day["open"]), (7, 3))
        self.assertEqual(sorted(evening["prs"][0]), sorted(keys))
        # the closed one is no merge
        self.assertNotIn(23, [m["pr"] for m in evening["merges"]])

    def test_the_checks_running_on_a_date(self):
        d = clock_data()
        z = lambda t, date="02": f"2026-03-{date}T{t}:00Z"
        d["clock"]["prs"] += [
            # two stretches, a run failed in the first
            open_pr(
                30,
                "code",
                z("06:00"),
                merged=z("06:50"),
                checks=the_checks(
                    z("06:01"),
                    z("06:40"),
                    failed=1,
                    spans=[[z("06:01"), z("06:05"), 1], [z("06:30"), z("06:40"), 0]],
                ),
            ),
            # written before the stretches were kept: the first start to the last end, two runs failed
            open_pr(
                31,
                "code",
                z("07:00"),
                merged=z("07:30"),
                checks=the_checks(z("07:02"), z("07:12"), failed=2),
            ),
            # running across the row's 05:00, which is 04:00 UTC: clipped to each date
            open_pr(
                32,
                "code",
                z("03:50", "03"),
                merged=z("04:30", "03"),
                checks=the_checks(
                    z("03:55", "03"),
                    z("04:10", "03"),
                    spans=[[z("03:55", "03"), z("04:10", "03"), 0]],
                ),
            ),
            # running while #30's first stretch is: the minutes they share count once
            open_pr(
                33,
                "spec",
                z("06:00"),
                merged=z("06:20"),
                checks=the_checks(z("06:03"), z("06:08"), spans=[[z("06:03"), z("06:08"), 0]]),
            ),
        ]
        evening, next_day = self.act(d)["dates"]
        self.assertEqual([c[3] for c in evening["checks"] if c[2]], [30, 31])
        self.assertEqual(
            evening["checks"],
            [
                [121, 125, 1, 30],
                [123, 128, 0, 33],
                [150, 160, 0, 30],
                [182, 192, 1, 31],
                [300, 300, 0, 10],
                [960, 960, 0, 11],
                [1020, 1020, 0, 14],
                [1435, 1440, 0, 32],
            ],
        )
        self.assertEqual(next_day["checks"], [[0, 10, 0, 32], [240, 240, 0, 12], [300, 300, 0, 13]])
        self.assertEqual((evening["checks_min"], next_day["checks_min"]), (32, 10))
        # a pull request with no check recorded has no stretch
        d["clock"]["prs"].append(open_pr(34, "code", z("08:00"), merged=z("08:10")))
        d["clock"]["prs"].append(
            {**open_pr(35, "code", z("08:00"), merged=z("08:10")), "checks": None}
        )
        self.assertEqual(self.act(d)["dates"][0]["checks"], evening["checks"])

    def test_the_totals_of_two_main_sessions_at_once_and_of_the_sub_agents(self):
        t = self.act(clock_data())["totals"]
        self.assertEqual((t["two"], t["sub"]), (0, 185))
        d = clock_data()
        d["clock"]["sessions"] += [
            main_session("2026-03-02T10:00:00+01:00", "2026-03-02T10:30:00+01:00"),
            main_session("2026-03-03T09:30:00+01:00", "2026-03-03T09:45:00+01:00"),
        ]
        t = self.act(d)["totals"]
        self.assertEqual((t["two"], t["sub"]), (45, 185))

    @unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
    def test_the_actograms_pull_requests_and_checks_are_graph_10s_on_each_date(self):
        reconcile = load("dashboard_reconcile", "dashboard-reconcile.py")
        for data in (clock_data(), demo_data.demo()):
            data = {**data, "actogram": self.act(data)}
            agree, line = reconcile.act_line(reconcile.model(data))
            self.assertTrue(agree, line)
            self.assertRegex(
                line,
                r", (\d+) pull requests open, (\d+) checks \| graph 10: .*"
                r", \1 pull request bars, \2 check bars: agree$",
            )
            # one pull request bar, then one check, taken out of the actogram on one date
            for key, word in (("prs", "pull requests"), ("checks", "checks")):
                less = json.loads(json.dumps(data))
                date = next(x for x in less["actogram"]["dates"] if x[key])
                date[key].pop()
                agree, line = reconcile.act_line(reconcile.model(less))
                self.assertFalse(agree, line)
                self.assertRegex(line, rf": DISAGREE \(.*{word} differ on {date['date']}\b")


if __name__ == "__main__":
    unittest.main()
