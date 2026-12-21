"""The phase-end audit (C17.4 to C17.7): at a phase's end `on` and --once start one plan-auditor session
before the park's issue opens, the park's body holds the auditor's report, the verdict is the report's
last line, and an audit that changed the tree, gave no report, was stopped or had no brief parks as
C17.7 says. Each case is a copy of the driver with the fake claude of tests/fake_audit.py and the fake
gh of tests/test_github.py, on the phase-end drift of tests/test_once_parks.py. No compared value holds
a session uuid, a path or a long body: the session is <id>, and a path is compared as a bool."""

import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_audit import fake_audit, reply
from driver.tests.test_dry_run import git, make_project
from driver.tests.test_github import fake_gh, read_bodies, read_calls
from driver.tests.test_halt import stop
from driver.tests.test_once import STEP_PR, driver_copy
from driver.tests.test_once_halt import SESSION, close_pipes, kill_left_over
from driver.tests.test_once_parks import phase_drift
from driver.tests.test_once_stop import STOPPED
from driver.tests.test_review_loop import UNTRACKED, same, value_of
from driver.tests.test_status import T1, T2, T3, encode, end, start

BRIEF = "---\nname: plan-auditor\ndescription: x\ntools: Read, Grep, Glob, Bash\n---\n\n# The plan-auditor\n\nRead the phase.\n"
BODY = "\n# The plan-auditor\n\nRead the phase.\n"
PHASE_PARK = "park: the end of Phase 0: Day 03 starts Phase 1"
PROMPT = "At the end of Phase 0, before Day 03 starts Phase 1: audit Phase 0 as it ended and Phase 1, as your brief says. Change nothing, and end with the verdict line.\n"
DESCRIPTION = (
    "Audits the phase that ended and the next one, reads only, and ends with a verdict line."
)
REPORT = "Verdict: consistent\n\nNothing found.\n\nverdict: no plan change\n"
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
PROBES = (["--version"], ["--help"])
NONE_END = "audit: Phase 0, verdict: none"
NO_BRIEF = "plan-auditor: no report: the project has no plan-auditor brief"
# Run by the fake claude in the audit's session: a sleep the bound of 0.01 minutes cuts short.
SLEEP = "import time\ntime.sleep(30)\n"


def no_id(text):
    return None if text is None else UUID.sub("<id>", text)


def same_path(a, b):
    return os.path.normcase(os.path.abspath(str(a))) == os.path.normcase(os.path.abspath(str(b)))


class PhaseAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        cls.copy = driver_copy(cls.root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def build(self, name, answer, brief=True):
        # One case's folder: the phase-end project, with the plan-auditor's brief committed and pushed
        # so the tree is clean, the fake claude with the case's reply, the fake gh and the config.
        folder = Path(self.root) / name
        folder.mkdir()
        project = make_project(folder, phase_drift())
        if brief:
            (project / ".claude" / "agents").mkdir(parents=True)
            (project / ".claude" / "agents" / "plan-auditor.md").write_bytes(BRIEF.encode("utf-8"))
            git(project, "add", "-A")
            git(project, "commit", "-m", "brief")
            git(project, "push", "origin", "main")
        (folder / "claude").mkdir()
        (folder / "gh").mkdir()
        claude = fake_audit(folder / "claude", answer)
        runs = [{"status": "completed", "conclusion": "success"}]
        gh = fake_gh(folder / "gh", runs=runs, prs=[STEP_PR])
        config = {"project": str(project), "human_only": [], "budget_usd": 5, "steps_per_night": 1}
        path = folder / "driver.json"
        path.write_bytes(json.dumps(config).encode("utf-8"))
        state = folder / "state"
        # The version the fake claude prints is recorded as live-checked, so `on` goes on.
        state.mkdir()
        (state / "live-checked.txt").write_bytes(b"2.1.170 (Claude Code)\n")
        flags = ["--config", str(path), "--state", str(state), "--claude", claude, "--gh", gh]
        return {"folder": folder, "project": project, "state": state, "flags": flags}

    def run_driver(self, case, *words):
        done = subprocess.run(
            [sys.executable, str(self.copy / "run-steps.py"), *words, *case["flags"]],
            capture_output=True,
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=120,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        return done.returncode, done.stdout.decode("utf-8")

    def once(self, name, answer, brief=True, extra=()):
        case = self.build(name, answer, brief)
        case["code"], case["out"] = self.run_driver(case, "--once", *extra)
        return case

    def on(self, name, answer):
        case = self.build(name, answer)
        words = ("on", "--poll", "0.01", "--wait-minutes", "0.5")
        case["code"], case["out"] = self.run_driver(case, *words)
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

    def audit_start(self, case):
        starts = [r for r in self.records(case) if r["event"] == "start" and r["prefix"] == "audit"]
        return starts[-1] if starts else None

    def last_end(self, case):
        ends = [r for r in self.records(case) if r["event"] == "end"]
        return ends[-1]["outcome"] if ends else None

    def first_line(self, case):
        lines = case["out"].splitlines()
        return lines[0] if lines else None

    def gh_issues(self, case):
        return json.loads((case["folder"] / "gh" / "fake.json").read_bytes())["issues"]

    def park_title(self, case):
        parked = [i["title"] for i in self.gh_issues(case) if "parked" in i["labels"]]
        return parked[-1] if parked else None

    def park_body(self, case):
        # The body of the last issue the driver created; None when it created none.
        if not (case["folder"] / "gh" / "bodies.jsonl").exists():
            return None
        bodies = [
            b["body"]
            for b in read_bodies(case["folder"] / "gh")
            if b["args"][:2] == ["issue", "create"]
        ]
        return bodies[-1] if bodies else None

    def auditor_line(self, case):
        body = self.park_body(case) or ""
        lines = [line for line in body.splitlines() if line.startswith("plan-auditor:")]
        return no_id(lines[0]) if lines else None

    def started(self, case):
        # The fields C17.4 reads, each safe when no session ran, no agents file was written and the
        # run log holds no audit start.
        calls = self.sessions(case)
        args = calls[-1]["args"] if calls else []
        stdin = bytes.fromhex(calls[-1]["stdin"]).decode("utf-8") if calls else None
        agents_file = case["state"] / "audit-agents.json"
        agents = json.loads(agents_file.read_bytes()) if agents_file.exists() else None
        start = self.audit_start(case)
        settings = value_of(args, "--settings")
        agents_value = value_of(args, "--agents")
        return (
            len(calls),
            value_of(args, "--agent") == "plan-auditor",
            agents_value is not None and same_path(agents_value, agents_file),
            settings is not None and same_path(settings, case["state"] / "review-settings.json"),
            "--append-system-prompt-file" in args,
            stdin == PROMPT,
            agents
            == {
                "plan-auditor": {
                    "description": DESCRIPTION,
                    "prompt": BODY,
                    "tools": ["Read", "Grep", "Glob", "Bash"],
                }
            },
            start is not None and "level" not in start and "phase" not in start,
            self.last_end(case),
            self.first_line(case),
            case["code"],
        )

    def test_audit_session_starts(self):
        expected = (
            1,
            True,
            True,
            True,
            False,
            True,
            True,
            True,
            "audit: Phase 0, verdict: no plan change",
            PHASE_PARK,
            1,
        )
        once = self.once("starts_once", reply(REPORT))
        same(self, self.started(once), expected)
        on = self.on("starts_on", reply(REPORT))
        same(self, self.started(on), expected)
        before = len(self.sessions(once))
        self.run_driver(once, "--dry-run")
        same(self, len(self.sessions(once)) - before, 0)

    def test_park_body_holds_report(self):
        case = self.once("body", reply(REPORT))
        body = self.park_body(case) or ""
        tail = "\n\nplan-auditor: session `<id>`, verdict: no plan change\n\n" + REPORT
        same(
            self,
            (self.park_title(case), body.startswith(PHASE_PARK + "\n"), no_id(body).endswith(tail)),
            (PHASE_PARK, True, True),
        )
        long = self.once("body_cut", reply("x" * 60_005 + "\nverdict: plan change"))
        body = no_id(self.park_body(long) or "")
        same(
            self,
            (
                "plan-auditor: session `<id>`, verdict: plan change" in body,
                body.endswith("\nreport cut: 26 more characters in the session's transcript"),
                "x" * 60_000 in body,
            ),
            (True, True, True),
        )
        # `on` builds its park through its own branch (loop.py), so its body is read too.
        on = self.on("body_on", reply(REPORT))
        body = self.park_body(on) or ""
        same(self, (self.park_title(on), no_id(body).endswith(tail)), (PHASE_PARK, True))

    def test_audit_takes_run_issue(self):
        # When `on` reaches the phase end after a step of its own run, the run's issue exists: the
        # audit's heartbeat and a STOP's report go on it, as the reviewer's do (C17.7's STOP).
        # run_session is replaced by one that records the issue number and answers as a STOP does.
        audit = importlib.import_module("driver.audit")
        from unittest import mock

        project = Path(self.root) / "takes_issue"
        (project / ".claude" / "agents").mkdir(parents=True)
        (project / ".claude" / "agents" / "plan-auditor.md").write_bytes(BRIEF.encode("utf-8"))
        args = mock.Mock(state=str(project / "state"), claude=sys.executable, model="opus")
        seen = []

        def stopped(argv, prompt, args, project, number, record):
            # None is what run_session returns when a STOP issue stopped the session.
            seen.append(number)

        with (
            mock.patch("driver.once.run_session", stopped),
            mock.patch("driver.livecheck.version", lambda *a: "2.1.170"),
        ):
            for record in ({"step": "s", "issue": 7}, {"step": "s"}):
                done = audit.run(args, ROOT, str(project), {"budget_usd": 1}, record, PHASE_PARK)
                seen.append(done)
        same(self, tuple(seen), (7, None, None, None))

    def test_verdict_reader(self):
        # Imported here: on the base the module is missing, and only this test fails on it.
        audit = importlib.import_module("driver.audit")
        texts = (
            "a\n\nverdict: no plan change\n\n",
            "verdict: plan change",
            "  verdict: plan change  \n",
            "x\n```\nverdict: no plan change\n```\n",
            "Verdict: consistent",
            "verdict: no plan change\nmore\n",
            "verdict: no plan changes",
            "",
        )
        same(
            self,
            tuple(audit.verdict(text) for text in texts),
            (
                "no plan change",
                "plan change",
                "plan change",
                "none",
                "none",
                "none",
                "none",
                "none",
            ),
        )

    def test_audit_failures_park(self):
        changed = self.once("changed", reply(REPORT, do=UNTRACKED))
        line = "park: the plan-auditor changed `git status` (session `<id>`)"
        same(
            self,
            (
                no_id(self.first_line(changed)),
                changed["code"],
                no_id(self.park_title(changed)),
                self.last_end(changed),
            ),
            (line, 1, line, NONE_END),
        )

        cases = (
            ("no_result", reply(no_result=True), (), "the session ended without a result"),
            ("error", reply(REPORT, is_error=True), (), "the session ended in an error"),
            (
                "past",
                reply(REPORT, do=SLEEP),
                ("--poll", "0.05", "--session-minutes", "0.01"),
                "the session ran past 0.01 minutes",
            ),
        )
        for name, answer, extra, why in cases:
            case = self.once(name, answer, extra=extra)
            ran_past = any(
                "park: the session ran past" in json.dumps(r) for r in self.records(case)
            )
            same(
                self,
                (
                    self.first_line(case),
                    self.park_title(case),
                    self.auditor_line(case),
                    self.last_end(case),
                    ran_past,
                ),
                (
                    PHASE_PARK,
                    PHASE_PARK,
                    f"plan-auditor: no report: {why} (session `<id>`)",
                    NONE_END,
                    False,
                ),
            )

        stopped = self.stop_during_audit()
        # The stopped audit's session has its end line, the stop's own (C25.9).
        same(self, stopped, (1 if os.name == "nt" else -9, False, True, True, STOPPED))

        none = self.once("no_brief", reply(REPORT), brief=False)
        starts = [r for r in self.records(none) if r["event"] == "start"]
        same(
            self,
            (
                self.first_line(none),
                none["code"],
                len(self.sessions(none)),
                self.auditor_line(none),
                len(starts),
            ),
            (PHASE_PARK, 1, 0, NO_BRIEF, 0),
        )

    def stop_during_audit(self):
        # As tests/test_once_stop.py: the STOP issue is raised once the audit's session has written
        # its pids, and the driver's own STOP poll stops it.
        case = self.build("stop", reply(REPORT, do=SESSION))
        driver = subprocess.Popen(
            [sys.executable, str(self.copy / "run-steps.py"), "--once", *case["flags"]]
            + ["--poll", "0.5"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        self.addCleanup(close_pipes, driver)
        self.addCleanup(stop, driver)
        self.addCleanup(kill_left_over, case["folder"] / "claude")
        pids = case["folder"] / "claude" / "pids"
        deadline = time.monotonic() + 30
        while not pids.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        self.assertTrue(pids.exists(), "the audit's session did not start within 30 s")
        gh_file = case["folder"] / "gh" / "fake.json"
        spec = json.loads(gh_file.read_bytes())
        spec["issues"].append(
            {"number": 9, "title": "STOP", "labels": [], "state": "open", "author": "me"}
        )
        gh_file.write_bytes(json.dumps(spec).encode("utf-8"))
        try:
            driver.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            self.fail("the driver did not end within 30 s")
        start = self.audit_start(case)
        session = start["session"] if start else None
        ends = [r for r in self.records(case) if r["event"] == "end" and r["session"] == session]
        ended = bool(ends)
        switches = case["state"] / "switches.jsonl"
        lines = switches.read_bytes().decode("utf-8").splitlines() if switches.exists() else []
        halts = [json.loads(line) for line in lines if json.loads(line)["event"] == "halt"]
        named = bool(halts) and session is not None and halts[-1].get("session") == session
        parked = any("parked" in i["labels"] for i in self.gh_issues(case))
        return (driver.returncode, parked, ended, named, ends[-1].get("outcome") if ends else None)


class PhaseAuditStatusTest(unittest.TestCase):
    # C17.8 to C17.10: status counts the phase-end audits by verdict, level 3's run of phases counts no
    # audit start as a step start, and this repository's own brief ends its report with the verdict line.
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def folder_of(self, name):
        folder = Path(self.root) / name
        folder.mkdir()
        return folder

    def status(self, folder, records):
        # run-steps.py status on a run log of the given records, with a fake gh that holds no issue.
        project, state, gh_dir = folder / "project", folder / "state", folder / "gh"
        for path in (project, state, gh_dir):
            path.mkdir()
        (state / "run.jsonl").write_bytes(b"".join(encode(record) for record in records))
        gh = fake_gh(gh_dir, issues=[])
        return subprocess.run(
            [
                sys.executable,
                str(ROOT / "run-steps.py"),
                "status",
                "--project",
                str(project),
                "--state",
                str(state),
                "--gh",
                gh,
            ],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )

    def test_status_counts_audits(self):
        # C17.8: one line counts the phase-end audits by verdict, right after the found-nothing line, and
        # no line is printed when the log holds no audit.
        audits = [
            {"event": "start", "at": at, "step": "day-05/spec", "prefix": "audit", "session": s}
            for s, at in (("a1", T1), ("a2", T2), ("a3", T3))
        ]
        ends = [
            end("a1", "audit: Phase 1, verdict: no plan change", 0.5, 0, at=T1),
            end("a2", "audit: Phase 2, verdict: plan change", 0.5, 0, at=T2),
            end("a3", "audit: Phase 3, verdict: none", 0.5, 0, at=T3),
        ]
        found = {
            "event": "park",
            "at": T1,
            "step": "day-05/spec",
            "line": "park: the session parked: the audit found nothing (session `s1`)",
        }
        done_a = self.status(
            self.folder_of("status_a"),
            audits + ends + [start("s1", "day-05/spec", T1), found],
        )
        done_b = self.status(
            self.folder_of("status_b"),
            [start("s1", "day-05/spec", T1), end("s1", "opened: #20", 0.25, 0)],
        )
        count = "phase-end audits"
        found_a = [line for line in done_a.stdout.splitlines() if line.startswith(count)]
        found_b = [line for line in done_b.stdout.splitlines() if line.startswith(count)]
        lines = done_a.stdout.splitlines()
        nothing = [i for i, line in enumerate(lines) if line.startswith("audits with no findings")]
        # True when the count line is missing, so the base's red is field 0 alone.
        after = all(
            nothing and i == nothing[0] + 1
            for i, line in enumerate(lines)
            if line.startswith(count)
        )
        same(
            self,
            (found_a, found_b, after, (done_a.returncode, done_b.returncode)),
            (
                ["phase-end audits: 3 (1 no plan change, 1 plan change, 1 no verdict)"],
                [],
                True,
                (0, 0),
            ),
        )

    def test_level_3_run_skips_audits(self):
        # C17.9: an audit start in a phase's span is not a step start, so the three phases below count
        # with their audits as they do without them.
        from driver import status

        with_audits = []
        for k in (1, 2, 3):
            with_audits += [
                {
                    "event": "start",
                    "at": f"2026-11-08T1{k}:00:00Z",
                    "step": f"day-0{k}/track-a-x",
                    "prefix": f"day-0{k}",
                    "session": f"s{k}",
                    "level": 2,
                    "phase": k,
                },
                {
                    "event": "start",
                    "at": f"2026-11-08T1{k}:10:00Z",
                    "step": f"day-0{k + 1}/spec",
                    "prefix": "audit",
                    "session": f"a{k}",
                },
                {
                    "event": "park",
                    "at": f"2026-11-08T1{k}:20:00Z",
                    "step": f"day-0{k + 1}/spec",
                    "line": f"park: the end of Phase {k}: Day 0{k + 1} starts Phase {k + 1}",
                },
            ]
        without = [r for r in with_audits if r.get("prefix") != "audit"]
        same(
            self,
            (status.level_3_run(with_audits, []), status.level_3_run(without, []) > 0),
            (status.level_3_run(without, []), True),
        )

    def test_own_brief_verdict_line(self):
        # C17.10: this repository's plan-auditor brief ends its report's block with the verdict line the
        # driver reads.
        from driver import audit

        text = audit.brief(str(ROOT))
        self.assertIsNotNone(text)
        lines = text.splitlines()
        self.assertIn("## Report", lines)
        section = lines[lines.index("## Report") + 1 :]
        fences = [i for i, line in enumerate(section) if line == "```"]
        self.assertGreaterEqual(len(fences), 2)
        block = [line for line in section[fences[0] + 1 : fences[1]] if line.strip()]
        self.assertTrue(block)
        last = block[-1].strip()
        same(self, (last,), ("verdict: no plan change | plan change",))


if __name__ == "__main__":
    unittest.main()
