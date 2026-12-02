"""The project file and what it changes: the owner's PRs, the caveat, other merges' groups and
merge times.

    python scripts/tests/test_spec_drift_project.py
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

from test_spec_drift import sd, setall, PROJECT, use_project, Repo, a_day


class ProjectFileTest(unittest.TestCase):
    """spec-drift.config.json: what git cannot tell about a repository, empty in a new one."""

    def test_with_no_file_or_no_field_nothing_is_set_and_verify_reads_the_root(self):
        for fields in (None, {}):
            folder = tempfile.mkdtemp(prefix="spec-drift-config-")
            self.addCleanup(shutil.rmtree, folder, True)
            path = os.path.join(folder, "spec-drift.config.json")
            if fields is not None:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(fields, f)
            c = sd.project_config(path)
            self.assertEqual((c["RENAMED"], c["MOVED"], c["VERIFY_BASES"], c["SERVICE"], c["INFRA_WORKFLOW"]),
                             ({}, [], ("",), {}, ""))

    def test_renames_moves_and_verify_bases_are_the_files(self):
        use_project(self, PROJECT)
        self.assertEqual(sd.RENAMED, {296: ("OrdersUserDeletedConsumerIT", "UserDeletedConsumerTest"),
                                      298: ("CircuitBreakerIT", "StockLookupBreakerTest")})
        self.assertEqual(len(sd.MOVED), 6)
        self.assertEqual(sd.MOVED[3], (315, "core", "services/account-service"))
        self.assertEqual(sd.VERIFY_BASES, ("core", ""))

    def test_boundaries_place_and_cross_the_files_services_under_its_package_root(self):
        root = "src/main/java/org/example/shop"
        repo = Repo().merge({
            f"core/{root}/orders/Order.java": "import org.example.shop.auth.User;\n"
                                               "import org.example.shop.util.Text;\nclass Order {}\n",
            f"core/{root}/util/Text.java": "class Text {}\n",
            f"services/stock-service/{root}/catalog/Item.java": "import static org.example.shop.orders.Order.x;\n"
                                                                 "class Item {}\n",
            f"core/src/test/java/org/example/shop/orders/OrderTest.java": "import org.example.shop.auth.User;\n"})
        self.addCleanup(repo.close)
        def boundaries():
            rows = [{}]
            repo.inside(lambda blobs: sd.boundaries(rows, repo.snaps, blobs))
            return rows[0]["placed"], rows[0]["crossings"]
        use_project(self, PROJECT)
        self.assertEqual(boundaries(), ({"orders": [3, 0], "stock": [0, 2]}, {"orders>account": 1, "stock>orders": 1}))
        use_project(self, {})
        self.assertEqual(boundaries(), ({}, {}))

    def test_the_infra_workflow_is_the_files_and_with_none_gh_is_not_asked(self):
        asked, real = [], sd.run
        self.addCleanup(setall, "run", real)
        setall("run", lambda *args: asked.append(args) or "[]")
        use_project(self, PROJECT)
        sd.infra(sd.INFRA_WORKFLOW)
        self.assertEqual([a[:5] for a in asked], [("gh", "run", "list", "--workflow", "infra.yaml")])
        use_project(self, {})
        asked.clear()
        self.assertEqual((sd.infra(sd.INFRA_WORKFLOW), asked), (dict(runs=[], latest=None), []))


class OwnerAndCaveatTest(unittest.TestCase):
    """Only the owner's PRs are read (SO-12), and the dashboard says what name coverage cannot see."""

    def test_only_the_owners_prs_are_kept(self):
        listed = [dict(number=1, author=dict(login="Yusuprozimemet")),
                  dict(number=2, author=dict(login="app/dependabot")),
                  dict(number=3)]
        self.assertEqual([p["number"] for p in sd.owners_prs(listed, "Yusuprozimemet")], [1])

    def test_another_authors_pr_is_not_the_next_step(self):
        mine = dict(number=50, title="Day 25 track A", state="OPEN", author=dict(login="Yusuprozimemet"))
        theirs = dict(number=51, title="Bump x", state="OPEN", author=dict(login="app/dependabot"))
        day = a_day(25, kinds=["spec"])
        everyone = sd.next_step([day], [mine, theirs], [25], None)
        mine_only = [p for p in sd.owners_prs([mine, theirs], "Yusuprozimemet") if p["state"] == "OPEN"]
        self.assertIn("#51", everyone)
        self.assertEqual(sd.next_step([day], mine_only, [25], None), "Waiting on #50 Day 25 track A")

    def test_another_authors_body_names_no_track(self):
        theirs = dict(number=51, headRefName="day-25/track-e1a-x", title="x", body="Ticks E1c.",
                      author=dict(login="app/dependabot"))
        self.assertEqual(sd.unopened_tracks([theirs]), [dict(track="E1c", pr=51)])
        self.assertEqual(sd.unopened_tracks(sd.owners_prs([theirs], "Yusuprozimemet")), [])

    def test_the_coverage_caveat_says_tests_and_tooling_count_and_cites_no_measurement(self):
        self.assertIn("Name coverage counts test and tooling files as code.", sd.CAVEATS)
        for c in sd.CAVEATS:  # another project has no such audit, file or figure
            self.assertNotRegex(c, r"\d|\.md\b", c)

    def test_the_project_is_the_repositorys_name_or_with_no_remote_its_folders(self):
        def fake(*args):
            if args[:3] == ("gh", "repo", "view"):
                if remote:
                    return "toy-repo\n"
                raise subprocess.CalledProcessError(1, args, stderr="no git remotes found")
            if args[:2] == ("git", "rev-parse"):
                return "/home/someone/toy-folder\n"
        real = sd.run
        try:
            setall("run", fake)
            remote = True
            self.assertEqual(sd.project_name(), "toy-repo")
            remote = False
            self.assertEqual(sd.project_name(), "toy-folder")
        finally:
            setall("run", real)


class OtherGroupsTest(unittest.TestCase):
    def test_groups_other_merges_by_branch_prefix(self):
        rows = [
            dict(pr=1, kind="other", branch="tooling/a"),
            dict(pr=2, kind="other", branch="tooling/b"),
            dict(pr=3, kind="other", branch="tooling/c"),
            dict(pr=4, kind="other", branch="dashboard/a"),
            dict(pr=5, kind="other", branch="dashboard/b"),
            dict(pr=6, kind="other", branch="docs/a"),
            dict(pr=7, kind="other", branch="release"),
            dict(pr=8, kind="code", branch="day-01/track-a-x"),
        ]
        self.assertEqual(sd.other_groups(rows), [
            {"name": "tooling", "count": 3},
            {"name": "dashboard", "count": 2},
            {"name": "docs", "count": 1},
            {"name": "other", "count": 1},
        ])

    def test_groups_cap_the_smallest_prefixes(self):
        rows = [dict(pr=i, kind="other", branch=f"{name}/x")
                for i, name in enumerate(("a", "a", "a", "b", "b", "c", "d", "e", "f"), 1)]
        self.assertEqual(sd.other_groups(rows), [
            {"name": "a", "count": 3},
            {"name": "b", "count": 2},
            {"name": "c", "count": 1},
            {"name": "other", "count": 3},
        ])


class MergeTimeTest(unittest.TestCase):
    PRS = {n: dict(number=n, title=t, headRefName=b, state=s, body="", createdAt=o, mergedAt=m)
           for n, t, b, s, o, m in (
               (1, "Day 01 spec change: x", "day-01/spec-x", "MERGED", "2026-11-01T08:00:00Z", "2026-11-01T14:30:00Z"),
               (2, "Day 01 track A: y", "day-01/track-a-y", "MERGED", "2026-11-01T15:00:00Z", "2026-11-01T15:45:00Z"),
               (3, "Day 01 close the day", "day-01/close-the-day", "MERGED", "2026-11-01T16:00:00Z", "2026-11-03T16:00:00Z"),
               (4, "Add a check", "tooling/check", "MERGED", "2026-11-04T09:00:00Z", "2026-11-04T10:00:00Z"),
               (5, "Fix a link", "docs/link", "MERGED", None, None),
               (6, "Still open", "tooling/open", "OPEN", "2026-11-05T09:00:00Z", None))}

    def test_each_merged_pr_has_its_step_and_hours_open(self):
        got = [(v["number"], v["kind"], v["step"], v["hours"]) for v in sd.verification(self.PRS, [])]
        self.assertEqual(got, [(1, "spec", "spec", 6.5), (2, "code", "code", 0.75), (3, "close", "close", 48.0),
                               (4, "other", "tooling", 1.0), (5, "other", "other", None)])


if __name__ == "__main__":
    unittest.main()
