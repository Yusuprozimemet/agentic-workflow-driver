"""A phase's end at any step of the new phase's first Day (C19.1 to C19.4): `phase_end` gives it at the
spec step, a track's step and the close alike, the steps that park or wait for a reason of their own
carry none, decide() reads it as it reads a spec step's, and --once at a track's step runs the audit
and parks. No compared value holds a session uuid, a path or a long body."""

import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_audit import fake_audit, reply
from driver.tests.test_dry_run import git, make_project
from driver.tests.test_github import fake_gh, read_calls
from driver.tests.test_once import STEP_PR, driver_copy
from driver.tests.test_once_parks import issue, phase_drift
from driver.tests.test_phase_audit import PHASE_PARK, PROBES, PROMPT, REPORT
from driver.tests.test_review_loop import value_of

SPEC_3 = "Day 03: read the spec against the code, then the spec-change PR"
TRACK_B = "Day 03 Track B: x"
TRACK_A1 = "Day 03 Track A1: x"
CLOSE_3 = "Day 03: the closing PR"
END = "the end of Phase 0: Day 03 starts Phase 1"
NO_PHASE = "Day 03 or the day before it names no phase"
BRIEF = "---\nname: plan-auditor\ndescription: x\ntools: Read, Grep, Glob, Bash\n---\n\n# The plan-auditor\n\nRead the phase.\n"
MISSING = object()
# One letter per result, so a failure prints the whole of both sides, never unittest's "[N chars]".
CODES = {END: "E", NO_PHASE: "N", None: "."}


def days_of(phases):
    # {day: phase}; a value of MISSING leaves the `phase` key out.
    days = []
    for day, phase in phases.items():
        entry = {"day": day, "status": "planned"}
        if phase is not MISSING:
            entry["phase"] = phase
        days.append(entry)
    return days


def drift_of(sentence, order=(1, 2, 3), phases=None):
    phases = {1: 0, 2: 0, 3: 1} if phases is None else phases
    return {
        "now": {"next_step": sentence, "open_prs": []},
        "order": list(order),
        "days": days_of(phases),
    }


class PhaseEndAnyStepTest(unittest.TestCase):
    def setUp(self):
        # Imported here, not at the top: where driver/ is missing, each test fails alone, and
        # track-red.py counts a module that does not load as not run, not as red.
        self.steps = importlib.import_module("driver.steps")
        self.decide = importlib.import_module("driver.decide")

    def end(self, sentence, order, phases):
        end = self.steps.phase_end(self.steps.classify(sentence), order, days_of(phases))
        return CODES.get(end, "?")

    def test_every_step_of_the_first_day(self):
        got = []
        # Phases 0, 0, 1: the spec step, the tracks and the close of Day 3 each carry the end.
        got.append(
            "".join(
                self.end(s, [1, 2, 3], {1: 0, 2: 0, 3: 1})
                for s in (SPEC_3, TRACK_B, TRACK_A1, CLOSE_3)
            )
        )
        # Day 3 runs before Day 2: Day 3 opens Phase 1 after Day 1, and Day 2 follows in Phase 1.
        phases = {1: 0, 2: 1, 3: 1}
        days = (TRACK_B, CLOSE_3, "Day 02 Track B: x", "Day 02: the closing PR")
        got.append("".join(self.end(s, [1, 3, 2], phases) for s in days))
        # Day 3 is in the same phase as Day 2, and Day 1 is the first Day of the order.
        days = (SPEC_3, TRACK_B, CLOSE_3, "Day 01 Track B: x", "Day 01: the closing PR")
        got.append("".join(self.end(s, [1, 2, 3], phases) for s in days))
        self.assertEqual(" ".join(got), "EEEE EE.. .....")

    def test_no_phase_parks_any_step(self):
        cases = [
            ([1, 2, 3], {1: 0, 2: 0, 3: None}),
            ([1, 2, 3], {1: 0, 2: 0, 3: MISSING}),
            ([1, 2, 3], {1: 0, 2: None, 3: 1}),
            ([1, 2, 3], {1: 0, 2: MISSING, 3: 1}),
            ([1, 2], {1: 0, 2: 0, 3: 1}),
            # Phase 0 is a phase: Days all in Phase 0 give no end, not a missing phase.
            ([1, 2, 3], {1: 0, 2: 0, 3: 0}),
        ]
        got = [
            "".join(self.end(s, order, phases) for order, phases in cases)
            for s in (TRACK_B, CLOSE_3)
        ]
        self.assertEqual(" ".join(got), "NNNNN. NNNNN.")

    def test_parks_and_waits_carry_none(self):
        sentences = [
            "Day 03: write its day spec (plan.md lists it, specs/ has none)",
            "Day 03 is done: stop and evaluate before going on (plan.md)",
            "Every day is done.",
            "Day 03 Track B: announced in #7, no branch names it",
            "Waiting on #4 (day-03/track-a-x)",
        ]
        got = []
        for sentence in sentences:
            step = self.steps.classify(sentence)
            # The kind's first letter, then "u" for the unknown sentence that parks by accident, then
            # the end it carries.
            unknown = "u" if step.reason == self.steps.UNKNOWN else ""
            got.append(step.kind[0] + unknown + self.end(sentence, [1, 2, 3], {1: 0, 2: 0, 3: 1}))
        self.assertEqual(" ".join(got), "p. p. p. p. w.")

    def test_decide_reads_any_step(self):
        decide = self.decide.decide
        facts = self.decide.Facts(main="a" * 40, origin_main="a" * 40)
        answered = {"park: " + END}
        other = {"park: the end of Phase 1: Day 04 starts Phase 2"}
        got = []
        for sentence, branch in ((TRACK_B, "day-03/track-b-x"), (CLOSE_3, "day-03/close-the-day")):
            drift = drift_of(sentence)
            with_branch = self.decide.Facts(
                main="a" * 40, origin_main="a" * 40, remote_branches=(branch,)
            )
            # One letter per line: the park at the end, a start, the park on the step's branch.
            codes = {
                "park: " + END: "e",
                "start: " + sentence: "s",
                "park: a branch of this step exists: " + branch: "b",
            }
            lines = [
                decide(drift, facts).line,
                decide(drift, facts, answered).line,
                decide(drift, with_branch, answered).line,
                decide(drift, facts, other).line,
            ]
            got.append("".join(codes.get(line, "?") for line in lines))
        self.assertEqual(" ".join(got), "esbe esbe")


class PhaseEndAnyStepOnceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        cls.copy = driver_copy(cls.root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def build(self, name, issues=None):
        # As test_phase_audit.py's build, with the next step a track of Day 03, the first Day of
        # Phase 1, and the case's issues in the fake gh.
        folder = Path(self.root) / name
        folder.mkdir()
        drift = phase_drift()
        drift["now"]["next_step"] = "Day 03 Track A: x"
        project = make_project(folder, drift)
        (project / ".claude" / "agents").mkdir(parents=True)
        (project / ".claude" / "agents" / "plan-auditor.md").write_bytes(BRIEF.encode("utf-8"))
        git(project, "add", "-A")
        git(project, "commit", "-m", "brief")
        git(project, "push", "origin", "main")
        (folder / "claude").mkdir()
        (folder / "gh").mkdir()
        claude = fake_audit(folder / "claude", reply(REPORT))
        runs = [{"status": "completed", "conclusion": "success"}]
        gh = fake_gh(folder / "gh", runs=runs, prs=[STEP_PR], issues=issues)
        config = {"project": str(project), "human_only": [], "budget_usd": 5, "steps_per_night": 1}
        path = folder / "driver.json"
        path.write_bytes(json.dumps(config).encode("utf-8"))
        state = folder / "state"
        state.mkdir()
        (state / "live-checked.txt").write_bytes(b"2.1.170 (Claude Code)\n")
        flags = ["--config", str(path), "--state", str(state), "--claude", claude, "--gh", gh]
        return {"folder": folder, "project": project, "state": state, "flags": flags}

    def run_once(self, case):
        done = subprocess.run(
            [sys.executable, str(self.copy / "run-steps.py"), "--once", *case["flags"]],
            capture_output=True,
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=120,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        case["code"], case["out"] = done.returncode, done.stdout.decode("utf-8")
        return case

    def sessions(self, case):
        claude = case["folder"] / "claude"
        if not (claude / "calls.jsonl").exists():
            return []
        return [call for call in read_calls(claude) if call["args"] not in PROBES]

    def records(self, case):
        log = case["state"] / "run.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_bytes().decode("utf-8").splitlines()]

    def last(self, case):
        # The last session's args and stdin; empty when no session ran, so a check fails, not raises.
        calls = self.sessions(case)
        if not calls:
            return [], None
        return calls[-1]["args"], bytes.fromhex(calls[-1]["stdin"]).decode("utf-8")

    def answered(self, case):
        args, stdin = self.last(case)
        audits = [
            r for r in self.records(case) if r["event"] == "start" and r.get("prefix") == "audit"
        ]
        return (len(self.sessions(case)), "--agent" in args, stdin == PROMPT, len(audits))

    def test_track_step_audits_then_parks(self):
        opened = self.run_once(self.build("open"))
        args, stdin = self.last(opened)
        lines = opened["out"].splitlines()
        parks = [
            i
            for i in json.loads((opened["folder"] / "gh" / "fake.json").read_bytes())["issues"]
            if i["title"] == PHASE_PARK and "parked" in i["labels"] and i["state"] == "open"
        ]
        closed = issue(6, PHASE_PARK, labels=["parked"], state="closed")
        answered = self.run_once(self.build("answered", issues=[closed]))
        chained = self.build("chained")
        record = {
            "event": "chain",
            "line": "chain: " + END,
            "session": "s",
            "at": "2026-12-11T00:00:00Z",
        }
        (chained["state"] / "run.jsonl").write_bytes((json.dumps(record) + "\n").encode("utf-8"))
        self.run_once(chained)
        self.assertEqual(
            (
                (
                    len(self.sessions(opened)),
                    value_of(args, "--agent") == "plan-auditor",
                    stdin == PROMPT,
                    bool(lines) and lines[-1] == PHASE_PARK,
                    opened["code"],
                    len(parks),
                ),
                self.answered(answered),
                self.answered(chained),
            ),
            ((1, True, True, True, 1, 1), (1, False, False, 0), (1, False, False, 0)),
        )


if __name__ == "__main__":
    unittest.main()
