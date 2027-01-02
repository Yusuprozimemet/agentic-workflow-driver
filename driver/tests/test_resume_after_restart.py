"""The short spec resume-after-restart: driver.json's resume_after_restart, true or false. With it a pull
request found open at a start is fixed by the session the run log says opened it. A restart is a run log
seeded with that session's lines, and a new `on` that finds #12 open."""

import json
import sys
import unittest
from argparse import Namespace
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import config
from driver.tests.test_dry_run import drift_of
from driver.tests.test_merge_wait import run as run_answer
from driver.tests.test_merge_wait import view
from driver.tests.test_on import GREEN, RED
from driver.tests.test_once import DASHED, STEP_PR
from driver.tests.test_review_loop import (
    BLOCKER_ONLY,
    HEAD,
    NONE_ONLY,
    ReviewCase,
    rewrite,
    same,
    value_of,
)

BASE = {"project": ".", "human_only": [], "budget_usd": 1, "steps_per_night": 1}
LINE = "cannot start: driver.json's resume_after_restart must be true or false"
MADE = "00000000-0000-4000-8000-0000000000aa"
OTHER = "00000000-0000-4000-8000-0000000000bb"
AT = "2026-01-01T00:00:00Z"
BACK = (
    "The driver was restarted since your last turn, and the project may be on main: switch to the "
    "branch of #12 and bring it up to its remote before you change anything."
)


def start_line(session, step=DASHED, prefix="day-01/track-a"):
    return {
        "event": "start",
        "at": AT,
        "step": step,
        "prefix": prefix,
        "session": session,
        "claude": "2.1.300",
    }


def end_line(session, outcome, at=AT):
    return {
        "event": "end",
        "at": at,
        "session": session,
        "outcome": outcome,
        "cost_usd": 0.1,
        "denials": 0,
    }


def fix_line(session, n, pr=12):
    return {"event": "fix", "at": AT, "session": session, "pr": pr, "n": n}


OPENED = [start_line(MADE), end_line(MADE, "opened: #12 from `day-01/track-a-x`")]


class ResumeConfigTest(unittest.TestCase):
    def test_true_or_false(self):
        values = {"1": 1, '"true"': "true", "null": None, "[]": [], "true": True, "false": False}
        found = {
            name: config.problems("driver.json", {**BASE, "resume_after_restart": value})
            for name, value in values.items()
        }
        found["absent"] = config.problems("driver.json", BASE)
        bad = ("1", '"true"', "null", "[]")
        same(self, found, {name: [LINE] if name in bad else [] for name in found})


class ResumeAfterRestartTest(ReviewCase, unittest.TestCase):
    def restart(self, name, replies, log=OPENED, key=True, checks=(GREEN,), dirty=False, pr=None):
        # Runs `on` on a project whose #12 is open and whose run log is log. Returns what a test compares.
        self.review(
            name,
            replies,
            views=[view("OPEN", head=HEAD)] * len(replies) + [view("MERGED", head=HEAD)],
            drift=drift_of(DASHED, open_prs=(12,)),
            checks=checks,
            run_steps=[{**run_answer("completed", "success"), "closes": [1]}],
        )
        if key is not None:
            rewrite(self.folder / "driver.json", resume_after_restart=key)
        if pr:
            rewrite(self.folder / "gh" / "fake.json", prs=[{**STEP_PR, "number": 12, **pr}])
        if dirty:
            (self.folder / "project" / "left.txt").write_bytes(b"x")
        seeded = b"".join(json.dumps(line).encode("utf-8") + b"\n" for line in log)
        (self.state / "run.jsonl").write_bytes(seeded)
        self.out = self.on()[1]
        resumed = [call for call in self.sessions() if "--resume" in call["args"]]
        written = self.run_log()[len(log) :]
        return {
            "resumed": [value_of(call["args"], "--resume") for call in resumed],
            "prompts": [
                bytes.fromhex(call["stdin"]).decode("utf-8").splitlines()[:2] for call in resumed
            ],
            "fixes": [(r["session"], r["pr"], r["n"]) for r in written if r["event"] == "fix"],
            "merged": [r["pr"] for r in written if r["event"] == "merged"],
            "parks": [line for line in self.out.splitlines() if line.startswith("park:")],
        }

    def test_blocker_resumes_the_session(self):
        found = self.restart("blocker", [{"text": BLOCKER_ONLY}, {"text": NONE_ONLY}])
        want = {
            "resumed": [MADE],
            "prompts": [[BACK, "The reviewer found a blocker on #12:"]],
            "fixes": [(MADE, 12, 1)],
            "merged": [12],
            "parks": [],
        }
        same(self, found, want)

    def test_red_check_resumes_the_session(self):
        found = self.restart("red", [{"text": NONE_ONLY}], checks=[RED, GREEN])
        want = {
            "resumed": [MADE],
            "prompts": [[BACK, "The required checks failed on #12: tests."]],
            "fixes": [(MADE, 12, 1)],
            "merged": [12],
            "parks": [],
        }
        same(self, found, want)

    def test_second_fix_is_not_told_again(self):
        # The session is on its branch after the first fix, so only the first prompt says to go there.
        found = self.restart("twice", [{"text": NONE_ONLY}], checks=[RED, RED, GREEN])
        firsts = [prompt[0] for prompt in found["prompts"]]
        same(self, firsts, [BACK, "The required checks failed on #12: tests."])

    def test_fixes_before_the_restart_count(self):
        log = [
            *OPENED,
            fix_line(MADE, 1),
            end_line(MADE, "opened: #12 from `x`"),
            fix_line(MADE, 2),
        ]
        found = self.restart("spent", [{"text": BLOCKER_ONLY}], log=log)
        want = {
            "resumed": [],
            "prompts": [],
            "fixes": [],
            "merged": [],
            "parks": ["park: the reviewer still has a blocker on #12 after two fixes"],
        }
        same(self, found, want)

    def test_a_parked_fix_is_resumed(self):
        # The first fix parked, so the newest line that names #12 is a fix line; OTHER opened #9.
        log = [
            *OPENED,
            fix_line(MADE, 1),
            end_line(MADE, "park: the session parked: x"),
            start_line(OTHER),
            end_line(OTHER, "opened: #9 from `day-01/track-b`"),
        ]
        found = self.restart("parked", [{"text": BLOCKER_ONLY}, {"text": NONE_ONLY}], log=log)
        same(self, (found["resumed"], found["fixes"]), ([MADE], [(MADE, 12, 2)]))

    def test_a_session_that_opened_it_and_parked(self):
        # The PARK line wins over the pull request, so no line names #12; the review's start is not a step's.
        log = [
            start_line(MADE),
            end_line(MADE, "park: the session parked: x", "2026-01-01T00:20:00Z"),
            start_line(OTHER, prefix="review"),
            end_line(OTHER, "review: #9, 0 blockers", "2026-01-01T00:20:00Z"),
        ]
        replies = [{"text": BLOCKER_ONLY}, {"text": NONE_ONLY}]
        pr = {"createdAt": "2026-01-01T00:19:00Z"}
        found = self.restart("opened_parked", replies, log=log, pr=pr)
        same(self, (found["resumed"], found["merged"]), ([MADE], [12]))

    def test_a_session_killed_after_it_opened_it(self):
        replies = [{"text": BLOCKER_ONLY}, {"text": NONE_ONLY}]
        pr = {"createdAt": "2026-01-01T00:19:00Z"}
        found = self.restart("killed", replies, log=[start_line(MADE)], pr=pr)
        same(self, (found["resumed"], found["merged"]), ([MADE], [12]))

    def parks(self, name, **case):
        found = self.restart(name, [{"text": BLOCKER_ONLY}], **case)
        want = {
            "resumed": [],
            "prompts": [],
            "fixes": [],
            "merged": [],
            "parks": ["park: the reviewer has a blocker on #12: no test"],
        }
        same(self, found, want)

    def test_absent_parks(self):
        self.parks("absent", key=None)

    def test_false_parks(self):
        self.parks("false", key=False)

    def test_no_session_in_the_log_parks(self):
        # #120 is not #12: the number is read whole.
        log = [start_line(OTHER), end_line(OTHER, "opened: #120 from `x`")]
        self.parks("unknown", log=log)

    def test_opened_by_hand_after_the_session_parks(self):
        log = [start_line(MADE), end_line(MADE, "park: the session parked: x")]
        self.parks("by_hand", log=log, pr={"createdAt": "2026-01-01T00:05:00Z"})

    def test_another_branch_parks(self):
        pr = {"createdAt": AT, "headRefName": "tooling/x"}
        self.parks("branch", log=[start_line(MADE)], pr=pr)

    def test_dirty_tree_parks(self):
        self.parks("dirty", dirty=True)


class ResumeInTheContainerTest(unittest.TestCase):
    def found(self, reach):
        from driver import restarted

        with_box = {
            **BASE,
            "resume_after_restart": True,
            "container_image": "image",
            "container_secrets": str(ROOT / "none"),
        }
        args = Namespace(state=str(ROOT), docker="docker", claude="claude", model="m")
        record = {"session": "none", "step": "wait", "issue": 1}
        with (
            mock.patch.object(restarted, "maker", return_value=start_line(MADE)),
            mock.patch.object(restarted.boxgit, "read", return_value=""),
            mock.patch.object(restarted, "reached", return_value=(OTHER, reach)),
            mock.patch.object(restarted.driver_settings, "write", return_value="host.json"),
            mock.patch.object(restarted, "keep"),
        ):
            return restarted.found(args, str(ROOT), str(ROOT), 12, record, with_box), record

    def test_the_command(self):
        (command, line), record = self.found(None)
        same(
            self,
            (
                line,
                command[:2],
                value_of(command, "--name"),
                value_of(command, "--settings"),
                value_of(command, "--session-id"),
                record["container"],
                record["session"],
                record["step"],
                record["at"],
            ),
            (
                None,
                ["docker", "run"],
                f"driver-{MADE}",
                "/state/container-settings.json",
                MADE,
                f"driver-{MADE}",
                MADE,
                DASHED,
                AT,
            ),
        )

    def test_a_container_that_fails_the_probe(self):
        (command, line), record = self.found("cannot start: x")
        same(self, (command, line, record["session"]), (None, "cannot start: x", "none"))


if __name__ == "__main__":
    unittest.main()
