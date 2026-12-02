"""The figures dashboard-reconcile.py counts from the data itself."""

import json
import shutil
import unittest

from dashboard.tests.dashboard_views_common import budget_data, demo_data, load, rings_data


def recheck_data():
    """Two merges the replay ran on, #10 and #12; C1 proven at #12, C2 unproven, C3 broken at #10 and holding after the
    last merge (a cell the last re-check has not reached), C4 replaced, C5 not yet in force."""

    def cell(n, criterion, state):
        return {"n": n, "criterion": criterion, "state": state}

    return {
        "replay": {
            "merges": [{"n": 2, "pr": 12}, {"n": 1, "pr": 10}],
            "cells": [
                cell(1, "C1", "holds, never broken"),
                cell(2, "C1", "holds"),
                cell(1, "C2", "holds, never broken"),
                cell(1, "C3", "code broken"),
                cell(3, "C3", "holds"),
                cell(2, "C4", "holds"),
                cell(2, "C5", "not yet in force"),
            ],
        },
        "criteria_index": [{"id": "C4", "replaced_by": "C9"}, {"id": "C1"}],
    }


class RecountTest(unittest.TestCase):
    """The figures dashboard-reconcile.py counts from the data itself, for the sections whose original graph has left
    the page: each counted by none of spec_drift_views.py's functions."""

    @classmethod
    def setUpClass(cls):
        cls.reconcile = load("dashboard_reconcile", "dashboard-reconcile.py")

    def test_the_days_finished_are_those_numbered_in_a_phase_not_cut(self):
        rows = [
            {"phase": 0, "days": [1, 2, 3], "cut": False},
            {"phase": 1, "days": [4, 5], "cut": True},
            {"phase": 2, "days": [6], "cut": False},
        ]
        status = ["done", "closed", "active", "done", "done", "cut"]
        data = {
            "meta": {"where": {"rows": rows}},
            "days": [{"day": n + 1, "status": s} for n, s in enumerate(status)],
        }
        self.assertEqual(self.reconcile.days_finished(data), (3, 4))
        self.assertIsNone(self.reconcile.days_finished({"meta": {"where": {"rows": []}}}))

    def test_the_last_recheck_counts_each_criterion_in_force_at_the_newest_merge(self):
        got = self.reconcile.last_recheck(recheck_data())
        self.assertEqual(got, {"pr": 12, "proven": 1, "total": 3})
        self.assertIsNone(self.reconcile.last_recheck({"replay": {"merges": []}}))

    def test_the_dollars_are_every_token_row_to_the_cent(self):
        self.assertEqual(self.reconcile.dollars(budget_data()), 11.23)  # 1.21 + 1.02 + 4 + 3 + 2
        rows = [{"cost": 0.004}, {"cost": 0.003}, {"cost": None}]
        self.assertEqual(self.reconcile.dollars({"tokens": rows}), 0.01)

    def test_the_lines_are_placed_by_the_branch_and_the_day_begun(self):
        got = self.reconcile.lines_placed(rings_data())
        self.assertEqual(
            (got["days"], got["beside"], got["before"]),
            ({1: (142, 42), 2: (45, 5)}, {1: 120, 2: 7}, 5),
        )

    @unittest.skipUnless(shutil.which("node"), "needs node to run the page's model")
    def test_a_section_whose_figure_differs_from_the_recount_says_disagree(self):
        data = demo_data.demo()
        m = self.reconcile.model(data)
        # the figure each line holds to its recount, one higher in the view than in the data
        lines = (
            ("whr", ["closed"], self.reconcile.ring_line),
            ("prt", ["rechecked"], self.reconcile.prt_line),
            ("atp", ["kinds", 3], self.reconcile.atp_line),
            ("rng", ["inside", "lines"], self.reconcile.rng_line),
        )
        for key, path, line in lines:
            self.assertEqual(line(m, data)[0], True, key)
            changed = json.loads(json.dumps(m))
            at = changed[key]
            for step in path[:-1]:
                at = at[step]
            at[path[-1]] += 1
            agree, said = line(changed, data)
            self.assertEqual((key, agree, "DISAGREE" in said), (key, False, True))


if __name__ == "__main__":
    unittest.main()
