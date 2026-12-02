"""What the dashboard-data branch holds, and the driver's runs read from it.

    python dashboard/tests/test_spec_drift_data_branch.py
"""
import json
import subprocess
import unittest
from unittest import mock

from test_spec_drift import sd, patch_all, DataBranch


class DataBranchTest(unittest.TestCase):
    def test_the_files_are_read_from_the_data_branch_and_what_it_lacks_is_named(self):
        with DataBranch({"counted.json": '{"at": "2026-11-08T20:00:00+01:00"}\n', "gates.json": "[]\n"}):
            self.assertEqual(sd.counted(), dict(at="2026-11-08T20:00:00+01:00"))
            self.assertEqual(sd.refusals("gates.json"), [])
            self.assertEqual(sd.refusals(), [])  # absent on the branch, though the working tree has one
            self.assertEqual(sd.replay_history(), dict(state="absent"))
            got = sd.data_source()
            self.assertEqual(len(got["commit"]), 12)
            self.assertEqual(got["absent"], [n for n in sd.DATA_FILES if n not in ("counted.json", "gates.json")])

    def test_with_no_data_branch_every_file_is_absent_and_none_is_read_from_the_working_tree(self):
        with DataBranch(None):
            self.assertIsNone(sd.counted())
            self.assertEqual((sd.token_usage(), sd.driver_runs([])["steps"]), ([], None))
            self.assertEqual(sd.replay_history(), dict(state="absent"))
            self.assertEqual(sd.data_source(), dict(branch="dashboard-data", commit=None, at=None, absent=list(sd.DATA_FILES)))

    def test_the_re_check_rows_on_the_branch_are_read(self):
        rows = {"schema": 1, "rows": [dict(n=1, merge="m", pr=2, sample="all", criterion="C01.1", day="01", check="t",
                                            state="holds", platform="linux", key="k")]}
        with DataBranch({"replay-history.json": json.dumps(rows)}):
            got = sd.replay_history()
        self.assertEqual((got["state"], [c["criterion"] for c in got["cells"]]), ("loaded", ["C01.1"]))


def parked(number, title, opened, closed=None):
    return dict(number=number, title=title, url=f"https://github.com/example/shop/issues/{number}", opened=opened, closed=closed)


class DriverRunsTest(unittest.TestCase):
    """The driver's steps come from the file driver-runs.py wrote, its parks' waits from GitHub."""
    LINE = "park: the session parked: a criterion cannot be met as written (session `s1`)"

    def test_the_parked_issues_are_read_open_and_closed_and_come_out_by_number(self):
        listed = [dict(number=9, title="park: b", url="u9", createdAt="2026-11-12T13:00:05Z", closedAt=None),
                  dict(number=4, title="park: a", url="u4", createdAt="2026-11-12T09:00:05Z", closedAt="2026-11-12T10:10:00Z")]
        with patch_all("run", return_value=json.dumps(listed)) as run:
            got = sd.parked_issues()
        self.assertEqual(got, [dict(number=4, title="park: a", url="u4", opened="2026-11-12T09:00:05Z", closed="2026-11-12T10:10:00Z"),
                               dict(number=9, title="park: b", url="u9", opened="2026-11-12T13:00:05Z", closed=None)])
        asked = run.call_args.args
        self.assertEqual(asked[:7], ("gh", "issue", "list", "--label", "parked", "--state", "all"))

    def test_with_no_remote_or_a_gh_that_refuses_the_parks_are_unread_not_none_found(self):
        with patch_all("run") as run:
            self.assertIsNone(sd.parked_issues(sd.NO_REMOTE))
            run.assert_not_called()
        refused = subprocess.CalledProcessError(1, "gh", stderr="issues are disabled")
        with patch_all("run", side_effect=refused), mock.patch("sys.stderr"):
            self.assertIsNone(sd.parked_issues())

    def test_a_park_is_given_the_issue_of_its_line_that_was_open_for_it(self):
        park = dict(at="2026-11-12T13:00:00Z", line=self.LINE)
        answered = parked(3, self.LINE, "2026-11-11T09:00:05Z", "2026-11-11T09:30:00Z")
        opened = parked(5, self.LINE, "2026-11-12T13:00:04Z", "2026-11-12T14:10:00Z")
        later = parked(8, self.LINE, "2026-11-12T16:00:00Z")
        other = parked(6, "park: #12 carries Oversized:", "2026-11-12T13:00:04Z")
        self.assertEqual(sd.park_issue(park, [answered, opened, later, other]), 5)
        # Parked again while its issue was open: the driver comments on that issue and opens no other.
        self.assertEqual(sd.park_issue(dict(park, at="2026-11-12T13:40:00Z"), [answered, opened, later, other]), 5)
        # No issue was opened for it (gh failed): one closed before it, or opened long after, is not its.
        self.assertIsNone(sd.park_issue(park, [answered, later, other]))
        self.assertIsNone(sd.park_issue(dict(at="not a time", line=self.LINE), [opened]))
        self.assertIsNone(sd.park_issue(dict(at="2026-11-12T13:00:00", line=self.LINE), [opened]))

    def test_an_issue_is_titled_with_the_first_200_characters_of_the_line(self):
        line = "park: " + "x" * 300
        issue = parked(5, line[:200], "2026-11-12T13:00:04Z")
        self.assertEqual(sd.park_issue(dict(at="2026-11-12T13:00:00Z", line=line), [issue]), 5)

    def test_before_the_first_count_there_are_no_steps_and_the_parks_are_still_githubs(self):
        issues = [parked(5, self.LINE, "2026-11-12T13:00:04Z")]
        with DataBranch({}):
            got = sd.driver_runs(issues)
        self.assertEqual(got, dict(source="docs/dashboard/driver-runs.json", counted=None, level_2=None, steps=None,
                                   parks=issues))
        self.assertEqual(sd.driver_runs(None, {})["parks"], None)

    def test_the_counted_file_is_read_from_the_data_branch_and_each_park_names_its_issue(self):
        step = dict(step="Day 08 Track A: the first track", day=8, prefix="day-08/track-a", sessions=[], fixes=0, crashes=0,
                    pr=None, merged=None, ended="parked",
                    parks=[dict(at="2026-11-12T13:00:00Z", line=self.LINE, by="maintainer"),
                           dict(at="2026-11-12T15:00:00Z", line="park: #12 carries Oversized:", by="maintainer")])
        issues = [parked(5, self.LINE, "2026-11-12T13:00:04Z", "2026-11-12T14:10:00Z")]
        with DataBranch({"driver-runs.json": json.dumps(dict(counted="2026-11-12T18:00:00+01:00", steps=[step]))}):
            got = sd.driver_runs(issues)
        self.assertEqual(got["counted"], "2026-11-12T18:00:00+01:00")
        self.assertEqual([p["issue"] for p in got["steps"][0]["parks"]], [5, None])
        self.assertEqual({k: v for k, v in got["steps"][0].items() if k != "parks"}, {k: v for k, v in step.items() if k != "parks"})
        # With the parks unread, the steps are still the file's, and no park names an issue.
        self.assertEqual([p["issue"] for p in sd.driver_runs(None, dict(steps=[step]))["steps"][0]["parks"]], [None, None])


if __name__ == "__main__":
    unittest.main()
