"""Day 22's step decided from main (driver/once.py ready, driver/loop.py steps, driver/tree.py to_main):
C22.1 to C22.3. When the tree moves to main, the step is read from that main's spec-drift.py, and `on`
reads its escapes from it too; a checkout left on a step's branch that GitHub merged moves to main. Each
case's origin moves in a second clone, which the project never fetches before the driver runs."""

import functools
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# The modules, not the classes: a class imported by name would have its tests collected here again.
from driver.tests import test_level_2_start as level_start
from driver.tests.test_dry_run import (
    SCRIPT_TEMPLATE,
    START,
    clone,
    commit_file,
    drift_of,
    git,
    make_project,
)
from driver.tests.test_github import fake_gh, read_calls
from driver.tests.test_on import OnCase
from driver.tests.test_once import (
    DASHED,
    OPENED,
    STEP_PR,
    fake_claude,
    once,
    write_config,
)
from driver.tests.test_review_loop import ReviewCase, rewrite, same

TRACK_B = "Day 01 Track B: C01.5"


def level_drift(sentence, status):
    # Day 0 and Day 1 in one phase, so that the step on Day 1 is no phase's end.
    return {
        "now": {"next_step": sentence, "open_prs": []},
        "order": [0, 1],
        "days": [
            {"day": 0, "phase": 3, "status": status},
            {"day": 1, "phase": 3, "status": "ready"},
        ],
        "meta": {"caveats": []},
    }


def push_drift(project, name, drift, merge=None):
    # A second clone changes spec-drift.py on main, after merging `merge` when given, and pushes it.
    other = clone(project, name)
    if merge is not None:
        git(other, "merge", "--no-ff", "-m", "merge", f"origin/{merge}")
    script = SCRIPT_TEMPLATE.format(drift=json.dumps(drift))
    (other / "scripts" / "spec-drift.py").write_bytes(script.encode("utf-8"))
    git(other, "commit", "-am", "drift")
    git(other, "push", "origin", "main")


def sentences_of(calls):
    # The Next step: line of each session's prompt, read from the stdin the fake claude recorded.
    found = []
    for call in calls:
        if call["args"] in (["--version"], ["--help"]):
            continue
        text = bytes.fromhex(call["stdin"]).decode("utf-8")
        found += re.findall(r"^Next step: (.*)$", text, flags=re.MULTILINE)
    return found


def branch_of(project):
    return git(project, "symbolic-ref", "-q", "--short", "HEAD").stdout.strip()


class MovedDriftTest(ReviewCase, unittest.TestCase):
    # LevelStartTest's container helpers, by assignment, as test_escape borrows them.
    box = level_start.LevelStartTest.box
    hidden = level_start.LevelStartTest.hidden
    run_steps = level_start.LevelStartTest.run_steps
    holds = level_start.LevelStartTest.holds
    seed = level_start.LevelStartTest.seed
    # The drift the local spec-drift.py gives, through SCRIPT_TEMPLATE: a pushed script moves it.
    start = None

    def build(self, name, **kw):
        return OnCase.build(self, name, drift=self.start, **kw)

    def planted(self, name, drift):
        # A project, the fake claude and the fake gh with one successful run and the step's pull
        # request, for --once; returns (folder, project, flags).
        folder = Path(self.root) / name
        folder.mkdir()
        project = make_project(folder, drift)
        (folder / "claude").mkdir()
        (folder / "gh").mkdir()
        claude = fake_claude(folder / "claude")
        runs = [{"status": "completed", "conclusion": "success"}]
        gh = fake_gh(folder / "gh", runs=runs, prs=[STEP_PR])
        config = write_config(folder, project)
        state = folder / "state"
        return (
            folder,
            project,
            ["--config", str(config), "--state", str(state), "--claude", claude, "--gh", gh],
        )

    def once_run(self, folder, project, flags):
        # One --once, bounded: a run that hangs fails the test by its timeout.
        bounded = functools.partial(subprocess.run, timeout=120)
        with mock.patch("subprocess.run", bounded):
            code, out, _ = once(self.copy, *flags)
        calls = (
            read_calls(folder / "claude") if (folder / "claude" / "calls.jsonl").exists() else []
        )
        lines = out.splitlines()
        return code, lines[-1] if lines else "", sentences_of(calls), branch_of(project)

    def test_step_read_from_moved_main(self):
        # C22.1: the checkout is on a closed Day's branch, and main's spec moved on the origin.
        folder, project, flags = self.planted("moved_main", drift_of(START))
        git(project, "switch", "-c", "day-00/close-the-day")
        push_drift(project, "other", drift_of(DASHED))
        same(self, self.once_run(folder, project, flags), (0, OPENED, [DASHED], "main"))

    def test_on_reads_moved_escapes(self):
        # C22.2: at level 2 the escapes of Day 0, done only in the pushed spec, are read before the session.
        self.start = level_drift(START, "open")
        self.box("moved_escapes", run=[], steps=1)
        rewrite(self.folder / "driver.json", review=True, level=2)
        self.holds()
        self.seed(15)
        project = self.folder / "project"
        git(project, "switch", "-c", "day-00/close-the-day")
        push_drift(project, "other", level_drift(DASHED, "done"))
        seen = []

        def spy(command, prompt, args, project, number, record):
            # The first session's start: the escapes lines written so far, and the step it was given.
            # It returns None, as a session a STOP issue stopped does: `on` ends there, with no review.
            if not seen:
                path = self.state / "switches.jsonl"
                lines = path.read_bytes().splitlines() if path.exists() else []
                records = [json.loads(line) for line in lines]
                days = [r.get("day") for r in records if r.get("event") == "escapes"]
                seen.append((days, re.findall(r"^Next step: (.*)$", prompt, flags=re.MULTILINE)))

        with mock.patch("driver.once.run_session", spy):
            self.run_steps("on")
        same(self, seen[0] if seen else ([], []), ([0], [DASHED]))

    def test_merged_branch_moves_to_main(self):
        # C22.3: the checkout is on the step's own branch, with a commit of its own, merged on the
        # origin; the project has not fetched since.
        folder, project, flags = self.planted("merged_branch", drift_of(DASHED))
        git(project, "switch", "-c", "day-01/track-a-x")
        commit_file(project, "work.txt")
        git(project, "push", "-u", "origin", "day-01/track-a-x")
        push_drift(project, "other", drift_of(TRACK_B), merge="day-01/track-a-x")
        pr = {"number": 6, "headRefName": "day-01/track-b-x", "url": "u", "author": "me"}
        rewrite(folder / "gh" / "fake.json", prs=[pr])
        same(
            self,
            self.once_run(folder, project, flags),
            (0, "opened: #6 from `day-01/track-b-x`", [TRACK_B], "main"),
        )


if __name__ == "__main__":
    unittest.main()
