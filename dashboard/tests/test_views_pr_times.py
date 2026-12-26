"""Under graph 10: every merged pull request step by step, its medians and its red flags."""

import importlib.util
import os
import re
import unittest

from dashboard.tests.dashboard_views_common import ROOT, load

views = load("spec_drift_views", os.path.join("pipeline", "counts", "spec_drift_views.py"))


def row(number, kind="code", ci=200, shard=100, sessions=1, steps=None, **own):
    """One row as tooling/counts/pr-times.py writes it, with only what the table reads; `own` has the
    steps' own seconds, `pre_push` and `merged` standing for the names a keyword cannot spell."""
    names = {"pre_push": "pre-push.py", "merged": "green to merged"}
    own = {names.get(k, k): v for k, v in own.items()}
    timed = sessions > 0
    return {
        "number": number,
        "title": f"Change {number}",
        "kind": kind,
        "lines": 100,
        "ci": ci,
        "rerun": 0,
        "jobs": {
            "Driver tests, shard 1": 50,
            "Driver tests, shard 2": shard,
            "Track tests seen red": 900,
        },
        "sessions": sessions,
        "total": 1000 if timed else None,
        "to_open": 700 if timed else None,
        "steps": (own if steps is None else steps) if timed else None,
        "own": own if timed else None,
        "merged": "2026-12-25T10:00:00Z",
    }


def flags(rows, number):
    return next(r["flags"] for r in views.pr_times(rows)["rows"] if r["number"] == number)


def cells(rows, number):
    table = views.pr_times(rows)
    found = next(r["cells"] for r in table["rows"] if r["number"] == number)
    return dict(zip(table["head"], found, strict=True))


class PrTimesTest(unittest.TestCase):
    def test_with_no_file_it_says_so_and_draws_no_row(self):
        table = views.pr_times([])
        self.assertIn("no pr-times.json", table["missing"])
        self.assertNotIn("rows", table)

    def test_one_row_a_pull_request_newest_first_and_a_step_nobody_took_has_no_column(self):
        table = views.pr_times([row(437, brief=60), row(438, pre_push=65)])
        self.assertEqual([r["number"] for r in table["rows"]], [438, 437])
        self.assertIn("brief", table["head"])
        self.assertNotIn("implementer", table["head"])
        self.assertEqual(
            cells([row(437, brief=60), row(438, pre_push=65)], 438)["brief"], [None, None]
        )

    def test_times_are_minutes_and_seconds_and_a_long_one_keeps_its_minutes(self):
        got = cells([row(437, pre_push=65, brief=4249)], 437)
        self.assertEqual((got["pre-push.py"][0], got["brief"][0]), ("1:05", "70:49"))

    def test_a_steps_own_time_is_shown_and_the_leftover_steps_are_what_nothing_else_covered(self):
        got = cells(
            [
                row(
                    437,
                    pre_push=154,
                    **{"other command": 500},
                    steps={"pre-push.py": 66, "other command": 9},
                )
            ],
            437,
        )
        self.assertEqual((got["pre-push.py"][0], got["other commands"][0]), ("2:34", "0:09"))

    def test_a_step_is_red_over_one_and_a_half_times_the_median_and_a_minute_over_it(self):
        past = [row(437, pre_push=100), row(438, pre_push=200), row(439, pre_push=900)]
        self.assertEqual(flags([*past, row(440, pre_push=300)], 440), [])  # 1.5 times exactly
        text = flags([*past, row(440, pre_push=301)], 440)
        self.assertEqual(
            text,
            [
                (
                    "pre-push.py took 5:01; usual for code is 3:20 (the median of 3 earlier), "
                    "and 3.0 seconds a changed line against 2.0"
                )
            ],
        )
        self.assertEqual(
            cells([*past, row(440, pre_push=301)], 440)["pre-push.py"], ["5:01", text[0]]
        )
        # under a minute over the median, however many times it is
        short = [row(n, pre_push=20) for n in (437, 438, 439)]
        self.assertEqual(flags([*short, row(440, pre_push=79)], 440), [])
        self.assertEqual(len(flags([*short, row(440, pre_push=80)], 440)), 1)

    def test_the_median_takes_only_earlier_ones_of_the_kind_from_437_on(self):
        for past in (
            [row(437, pre_push=60), row(438, pre_push=60)],  # two are too few
            [row(436, pre_push=60), row(437, pre_push=60), row(438, pre_push=60)],  # 436 is too old
            [row(437, pre_push=60), row(438, pre_push=60), row(439, "light", pre_push=60)],
            [row(437, pre_push=60), row(438, pre_push=60), row(441, pre_push=60)],  # 441 is later
        ):
            self.assertEqual(flags([*past, row(440, pre_push=900)], 440), [])

    def test_the_median_takes_the_last_ten_of_the_kind(self):
        old = [row(n, pre_push=1000) for n in range(437, 447)]
        new = [row(n, pre_push=100) for n in range(447, 453)]
        # of the last ten, six took 100 s; of all sixteen, ten took 1000 s
        text = flags([*old, *new, row(453, pre_push=400)], 453)
        self.assertEqual(
            text,
            [
                (
                    "pre-push.py took 6:40; usual for code is 1:40 (the median of 10 earlier), "
                    "and 4.0 seconds a changed line against 1.0"
                )
            ],
        )

    def test_a_step_is_red_only_when_it_is_over_in_time_and_in_time_a_changed_line(self):
        past = [row(n, implementer=200) for n in (437, 438, 439)]  # 2 seconds a line
        sized = lambda lines, **own: flags([*past, dict(row(440, **own), lines=lines)], 440)
        # 600 s is three times the usual; over 200 lines it is 3 seconds a line, 1.5 times exactly
        self.assertEqual(len(sized(200, implementer=600)), 0)
        self.assertEqual(len(sized(199, implementer=600)), 1)
        # a small one costs more a line, and is not red for that alone
        self.assertEqual(sized(8, implementer=200), [])
        # no line changed counts as one, and lines not known leave the time alone to judge
        self.assertEqual(len(sized(0, implementer=600)), 1)
        self.assertNotIn("a changed line", sized(None, implementer=600)[0])
        past = [dict(r, lines=None) for r in past]
        self.assertNotIn("a changed line", sized(200, implementer=600)[0])

    def test_ci_is_judged_on_its_time_whatever_the_size(self):
        past = [row(n, ci=100) for n in (437, 438, 439)]
        text = flags([*past, dict(row(440, ci=200), lines=5000)], 440)
        self.assertEqual(
            text, ["CI, last push took 3:20; usual for code is 1:40 (the median of 3 earlier)"]
        )

    def test_a_step_needs_three_earlier_times_of_its_own(self):
        past = [row(437, brief=60), row(438, brief=60), row(439)]
        self.assertEqual(flags([*past, row(440, brief=900)], 440), [])

    def test_the_limits_on_githubs_checks_hold_from_the_first_row(self):
        self.assertEqual(flags([row(435, ci=300, shard=240)], 435), [])
        self.assertEqual(
            flags([row(435, ci=301, shard=241)], 435),
            [
                "CI took 5:01, over its limit of 5:00",
                "Driver tests, shard 2 took 4:01, over 4:00 of the 5:00 it is stopped at",
            ],
        )
        got = cells([row(435, ci=301, shard=241)], 435)
        self.assertEqual(got["CI, last push"][0], "5:01")
        self.assertIn("over its limit", got["CI, last push"][1])
        self.assertEqual(got["slowest test job"][0], "4:01 (shard 2)")
        self.assertIn("it is stopped at", got["slowest test job"][1])

    def test_ci_over_its_limit_and_its_median_is_one_flag(self):
        past = [row(n, ci=100) for n in (437, 438, 439)]
        self.assertEqual(len(flags([*past, row(440, ci=400)], 440)), 1)
        self.assertIn("usual for code", flags([*past, row(440, ci=200)], 440)[0])

    def test_the_test_job_is_the_one_the_workflow_stops_at_five_minutes(self):
        with open(os.path.join(ROOT, ".github", "workflows", "tests.yml"), encoding="utf-8") as f:
            job = re.search(
                r"name: Driver tests, shard .*?timeout-minutes: (\d+)", f.read(), re.DOTALL
            )
        self.assertEqual(job.group(1), "5")

    def test_the_maintainers_wait_and_the_sessions_own_work_are_shown_and_never_red(self):
        rest = {"session's own work": 60, "waiting for the maintainer": 60}
        slow = {"session's own work": 9000, "waiting for the maintainer": 9000}
        past = [row(n, merged=60, steps=rest) for n in (437, 438, 439)]
        rows = [*past, row(440, merged=9000, steps=slow)]
        self.assertEqual(len(flags(rows, 440)), 0)
        got = cells(rows, 440)
        self.assertEqual(
            [
                got[k]
                for k in ("green to merged", "the session itself", "waiting for the maintainer")
            ],
            [["150:00", None]] * 3,
        )

    def test_a_pull_request_no_session_was_found_for_shows_only_githubs_times(self):
        got = cells([row(437, sessions=0), row(438, brief=60)], 437)
        self.assertEqual((got["start to merge"], got["brief"]), ([None, None], [None, None]))
        self.assertEqual(got["CI, last push"], ["3:20", None])
        self.assertIn("no session", views.pr_times([row(437, sessions=0)])["rows"][0]["none"][0])

    def test_a_row_without_a_flag_says_whether_its_steps_were_compared(self):
        rows = [row(n, pre_push=100) for n in (437, 438, 439, 440)]
        none = {r["number"]: r["none"] for r in views.pr_times(rows)["rows"]}
        self.assertEqual(none[440], ["none", "none"])
        self.assertEqual(
            none[439],
            ["too few yet", "none on GitHub; its steps are not compared yet (2 of 3 earlier)"],
        )

    def test_a_step_with_nothing_to_be_compared_with_is_named(self):
        rows = [*(row(n, pre_push=100) for n in (437, 438, 439)), row(440, implementer=9000)]
        self.assertEqual(
            views.pr_times(rows)["rows"][0]["none"],
            ["none so far", "none; not compared yet: implementer"],
        )

    def test_a_row_with_a_lost_command_says_it_is_incomplete(self):
        got = views.pr_times([dict(row(437, brief=60), lost=1)])["rows"][0]["none"]
        self.assertEqual(got[0], "incomplete")
        self.assertIn("1 background", got[1])

    def test_a_second_push_shows_in_open_to_green_and_only_the_last_push_is_judged(self):
        rows = [row(437, ci=180, **{"CI, open to green": 1980})]
        got = cells(rows, 437)
        self.assertEqual(
            (got["CI, open to green"], got["CI, last push"]), (["33:00", None], ["3:00", None])
        )

    def test_every_step_the_counter_writes_has_a_column(self):
        path = os.path.join(ROOT, "tooling", "counts", "pr-times.py")
        spec = importlib.util.spec_from_file_location("pr_times_counter", path)
        counter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(counter)
        view = views.pr_times.__globals__
        shown = {*view["STEPS"], view["OPEN"], *view["MERGE"], *view["REST"]}
        self.assertEqual(shown, set(counter.ORDER))

    def test_the_usual_row_is_what_the_next_one_of_a_kind_is_held_to(self):
        rows = [row(n, pre_push=s) for n, s in ((437, 100), (438, 200), (439, 900))]
        table = views.pr_times([*rows, row(440, "light", pre_push=50)])
        usual = {
            u["kind"]: dict(zip(table["head"], u["cells"], strict=True)) for u in table["usual"]
        }
        self.assertEqual(usual["code"]["pre-push.py"], "3:20")
        self.assertEqual({u["kind"]: u["count"] for u in table["usual"]}, {"code": 3, "light": 1})
        self.assertIsNone(usual["light"]["pre-push.py"])  # one is too few for a median

    def test_the_line_above_the_table_counts_the_flags(self):
        self.assertIn("No red flag", views.pr_times([row(437)])["say"])
        said = views.pr_times([row(437, ci=400), row(438, ci=400, shard=299)])["say"]
        self.assertIn("3 red flags on 2 of 2 pull requests", said)
        self.assertIn("#438", said)

    def test_the_last_five_with_a_flag_are_written_out_newest_first(self):
        table = views.pr_times([row(n, ci=400) for n in range(437, 443)])
        self.assertEqual([n for n, _ in table["listed"]], [442, 441, 440, 439, 438])
        self.assertEqual(table["listed"][0][1], ["CI took 6:40, over its limit of 5:00"])
        self.assertIn("The last 5 with one are listed here", table["say"])
        self.assertEqual(views.pr_times([row(437)])["listed"], [])

    def test_each_column_that_is_measured_says_how(self):
        table = views.pr_times([row(437)])
        said = " ".join(b + " " + t for b, t in table["how"])
        for words in ("median", "1.5 times", "437", "cannot", "own time", "public"):
            self.assertIn(words, said)


if __name__ == "__main__":
    unittest.main()
