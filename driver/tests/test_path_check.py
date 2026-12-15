"""C20.4 to C20.6: Day 20's path check, which reads every file of the pull request, and a rename's old
path, through github.pr_files (driver/github.py), in the level 2 merge wait (driver/loop.py)."""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import github
from driver.tests import test_merge_wait as merge_wait
from driver.tests.test_dry_run import commit_file, git
from driver.tests.test_github import fake_gh, read_calls
from driver.tests.test_level_2_merge import seeded_run
from driver.tests.test_merge_wait import view
from driver.tests.test_review_loop import HEAD, rewrite, same

# The files call's path as the fake gh is asked it; {owner} and {repo} are gh's own placeholders.
FILES = "repos/{owner}/{repo}/pulls/{n}/files?per_page=100"
PARK_101 = "park: #12 touches a human-only path: `.github/workflows/ci.yml`"
PARK_OLD = "park: #12 touches a human-only path: `scripts/x.py`"
PARK_PLAN = "park: #12 touches plan.md"
PARK_3000 = "park: #12 has 3000 files or more: the path check cannot read them all"
EXITED_1 = "cannot read the project: gh api pulls/12/files exited 1"
NO_LIST = "cannot read the project: gh api pulls/12/files gave no list of files"


def files_path(n):
    return FILES.replace("{n}", str(n))


def rows_of(names):
    return [{"filename": name, "status": "modified"} for name in names]


class PrFilesTest(unittest.TestCase):
    def scratch(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        return folder

    def files(self, answer):
        # pr_files on a fresh fake gh that answers the files call of #7 with answer; returns the folder too.
        folder = self.scratch()
        gh = fake_gh(folder, api={files_path(7): answer})
        return github.pr_files(str(folder), gh, 7), folder

    def test_every_file_and_old_paths(self):
        # C20.4: every row of the list, a rename's old path after its new one, a failed or malformed read
        # as a reason, and capped from 3000 rows on. A long list is compared as a bool.
        found, expected = [], []
        names = [f"src/f{i:03d}.py" for i in range(101)]
        (paths, reason, capped), _ = self.files({"code": 0, "out": rows_of(names)})
        found.append((paths == names, reason, capped))
        expected.append((True, None, False))
        renamed = [
            {"filename": "tooling/x.py", "previous_filename": "scripts/x.py", "status": "renamed"},
            {"filename": "a.md", "status": "added"},
        ]
        found.append(self.files({"code": 0, "out": renamed})[0])
        expected.append((["tooling/x.py", "scripts/x.py", "a.md"], None, False))
        empty, folder = self.files({"code": 0, "out": []})
        found.append(empty)
        expected.append(([], None, False))
        found.append(read_calls(folder))
        expected.append([["api", "repos/{owner}/{repo}/pulls/7/files?per_page=100", "--paginate"]])
        found.append(self.files({"code": 1, "out": ""})[0])
        expected.append(([], "gh api pulls/7/files exited 1", False))
        malformed = [
            "",
            {"a": 1},
            [1],
            [{"status": "added"}],
            [{"filename": 3}],
            [{"filename": "a.md", "previous_filename": None}],
        ]
        for out in malformed:
            found.append(self.files({"code": 0, "out": out})[0])
            expected.append(([], "gh api pulls/7/files gave no list of files", False))
        for count, want in ((3000, True), (2999, False)):
            names = [f"src/f{i:04d}.py" for i in range(count)]
            (paths, reason, capped), _ = self.files({"code": 0, "out": rows_of(names)})
            found.append((paths == names, reason, capped))
            expected.append((True, None, want))
        same(self, found, expected)


class PathCheckTest(unittest.TestCase):
    def direct(self, views, api, human_only=(), wait_minutes=30):
        # MergeWaitTest's project, fake gh and git recorder, the fake answering the files call from api;
        # the run log seeded with 15 merges in a row and a clean review of HEAD; a clean driver folder as
        # home, its HEAD as started. Returns (line, code, keys, case).
        case = merge_wait.MergeWaitTest("test_closed_parks")
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.build(views, wait_minutes=wait_minutes)
        rewrite(case.root / "gh" / "fake.json", api=api)
        (case.root / "state" / "run.jsonl").write_bytes(
            b"".join(json.dumps(r).encode("utf-8") + b"\n" for r in seeded_run(15))
        )
        home = case.root / "home"
        home.mkdir()
        git(home, "init", "-b", "main")
        git(home, "config", "core.autocrlf", "false")
        commit_file(home, "a.txt")
        started = git(home, "rev-parse", "HEAD").stdout.strip()
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            line, code, keys = case.loop.wait_merge(
                case.args,
                case.project,
                12,
                case.record,
                list(human_only),
                case.read_facts,
                case.git,
                level2=(str(home), started),
            )
        return line, code, keys, case

    def test_old_path_and_file_101_park(self):
        # C20.5: a rename's old path and the 101st file are path-checked: each parks with pr and head,
        # and no merge is asked.
        hundred = [f"src/f{i:03d}.py" for i in range(100)]
        cases = [
            (
                ["tooling/x.py"],
                [
                    {
                        "filename": "tooling/x.py",
                        "previous_filename": "scripts/x.py",
                        "status": "renamed",
                    }
                ],
                ("scripts/",),
                PARK_OLD,
            ),
            (
                ["docs/old-plan.md"],
                [
                    {
                        "filename": "docs/old-plan.md",
                        "previous_filename": "plan.md",
                        "status": "renamed",
                    }
                ],
                (),
                PARK_PLAN,
            ),
            (
                hundred,
                rows_of(hundred) + [{"filename": ".github/workflows/ci.yml"}],
                (".github/",),
                PARK_101,
            ),
        ]
        found, expected = [], []
        for paths, rows, human_only, want in cases:
            views = [view("OPEN", paths=paths, head=HEAD), view("CLOSED", head=HEAD)]
            line, code, keys, case = self.direct(
                views, {files_path(12): {"code": 0, "out": rows}}, human_only
            )
            found.append(
                ((line, code), keys == {"pr": 12, "head": HEAD}, case.gh_of("pr", "merge"))
            )
            expected.append(((want, 1), True, []))
        same(self, found, expected)

    def test_failed_read_merges_nothing(self):
        # C20.6: a files call that fails or gives no list ends the wait as a failed read, and 3000 rows
        # park unless a gated path parks first; no merge is asked in any. The number of reads is not
        # compared: with 0 minutes the wait ends on its first or its second read (the Windows clock may
        # not move between two reads), so the second view is open too: a closed pull request's files
        # are no longer read, and its park would end the wait before the failed read could.
        gated_last = rows_of([f"src/f{i:04d}.py" for i in range(2999)] + ["plan.md"])
        cases = [
            ({"code": 1, "out": ""}, (EXITED_1, 2, {})),
            ({"code": 0, "out": ""}, (NO_LIST, 2, {})),
            (
                {"code": 0, "out": rows_of([f"src/f{i:04d}.py" for i in range(3000)])},
                (PARK_3000, 1, {"pr": 12, "head": HEAD}),
            ),
            ({"code": 0, "out": gated_last}, (PARK_PLAN, 1, {"pr": 12, "head": HEAD})),
        ]
        found, expected = [], []
        for answer, want in cases:
            views = [view("OPEN", head=HEAD), view("OPEN", head=HEAD), view("CLOSED", head=HEAD)]
            line, code, keys, case = self.direct(views, {files_path(12): answer}, wait_minutes=0)
            found.append((line, code, keys, case.gh_of("pr", "merge")))
            expected.append((*want, []))
        same(self, found, expected)


if __name__ == "__main__":
    unittest.main()
