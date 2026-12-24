"""S-verdict-asked-once.1 to .6: a phase-end audit whose report does not end in an exact verdict line is
asked for the line once, in the same session (--resume for --session-id), and the answer's exact line is
the audit's verdict: in the report's head, and at level 3 the chain. Without one the phase's end parks,
and its issue says the driver asked and what came back. Nothing else is asked: an exact line, a session
with no result, in an error, past the bound or that changed the project is called once.

--once and level 1 run PhaseAuditTest's cases, with the fake claude of tests/fake_audit.py; level 3 runs
PhaseChainTest's, the ask answered by the fake docker. No compared value holds a session uuid or a path:
the session is <id>."""

import importlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# The modules, not the classes: a class imported by name would have its tests collected here again.
from driver.tests import test_escape as escape
from driver.tests import test_phase_audit as phase_audit
from driver.tests import test_phase_chain as phase_chain
from driver.tests.fake_audit import reply
from driver.tests.test_once import driver_copy
from driver.tests.test_review_loop import ReviewCase, same
from driver.tests.test_status import T1, end

A = phase_chain.A
PHASE_PARK = phase_audit.PHASE_PARK
CHAIN = phase_chain.CHAIN
NONE_END = phase_audit.NONE_END
FENCED = "Verdict: consistent\n\nNothing found.\n\n```\nverdict: no plan change\n```\n"
# Written out, not imported: the prompt is the spec's.
ASK = (
    "Your report's last line is not a verdict line. Reply with that line alone, no code fence and "
    "nothing after it: `verdict: no plan change` or `verdict: plan change`.\n"
)
ASKED = "audit: Phase 0, no verdict line: asked once more"
CHANGED = "park: the plan-auditor changed `git status` (session `<id>`)"


def result_line(text, cost):
    line = {"type": "result", "is_error": False, "result": text, "total_cost_usd": cost}
    return json.dumps(line).encode("utf-8")


def asked_line(body):
    lines = [line for line in (body or "").splitlines() if line.startswith("asked once more")]
    return lines[0] if lines else None


class VerdictAskedTest(unittest.TestCase):
    # PhaseAuditTest's builder and readers, by assignment.
    build = phase_audit.PhaseAuditTest.build
    run_driver = phase_audit.PhaseAuditTest.run_driver
    once = phase_audit.PhaseAuditTest.once
    sessions = phase_audit.PhaseAuditTest.sessions
    records = phase_audit.PhaseAuditTest.records
    audit_start = phase_audit.PhaseAuditTest.audit_start
    last_end = phase_audit.PhaseAuditTest.last_end
    first_line = phase_audit.PhaseAuditTest.first_line
    gh_issues = phase_audit.PhaseAuditTest.gh_issues
    park_title = phase_audit.PhaseAuditTest.park_title
    park_body = phase_audit.PhaseAuditTest.park_body
    auditor_line = phase_audit.PhaseAuditTest.auditor_line
    folder_of = phase_audit.PhaseAuditStatusTest.folder_of
    status = phase_audit.PhaseAuditStatusTest.status

    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        cls.copy = driver_copy(cls.root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def ends(self, case):
        return [(r["outcome"], r["cost_usd"]) for r in self.records(case) if r["event"] == "end"]

    def test_a_fenced_report_is_asked_once(self):
        # .1: the fenced report is asked once, in its own session, and the answer is the verdict.
        answer = reply("verdict: no plan change", cost=0.5)
        case = self.once("fenced", reply(FENCED, again=answer))
        calls = self.sessions(case)
        first = calls[0]["args"] if calls else []
        second = calls[1]["args"] if len(calls) > 1 else None
        resumed = ["--resume" if part == "--session-id" else part for part in first]
        stdin = bytes.fromhex(calls[1]["stdin"]).decode("utf-8") if len(calls) > 1 else None
        body = phase_audit.no_id(self.park_body(case) or "")
        tail = (
            "\n\nplan-auditor: session `<id>`, verdict: no plan change\n"
            "asked once more for the verdict line: verdict: no plan change\n\n" + FENCED
        )
        starts = [r for r in self.records(case) if r["event"] == "start" and r["prefix"] == "audit"]
        same(
            self,
            (
                len(calls),
                second == resumed,
                stdin == ASK,
                self.first_line(case),
                self.auditor_line(case),
                body.endswith(tail),
                len(starts),
                self.ends(case),
            ),
            (
                2,
                True,
                True,
                PHASE_PARK,
                "plan-auditor: session `<id>`, verdict: no plan change",
                True,
                1,
                [(ASKED, 0.25), ("audit: Phase 0, verdict: no plan change", 0.5)],
            ),
        )

    def test_an_answer_without_the_line_parks(self):
        # .3: an answer with no exact line, no result, an error or past the bound parks, and the issue
        # says what came back. The bound is the first session's too, so it is wide enough for it.
        bound = ("--poll", "0.05", "--session-minutes", "0.1")
        cases = (
            ("fenced", reply(FENCED), (), "no verdict line"),
            ("no_result", reply(no_result=True), (), "the session ended without a result"),
            (
                "error",
                reply("verdict: no plan change", is_error=True),
                (),
                "the session ended in an error",
            ),
            (
                "past",
                reply("verdict: no plan change", do=phase_audit.SLEEP),
                bound,
                "the session ran past 0.1 minutes",
            ),
        )
        for name, answer, extra, what in cases:
            with self.subTest(name):
                case = self.once(f"none_{name}", reply(FENCED, again=answer), extra=extra)
                body = phase_audit.no_id(self.park_body(case) or "")
                same(
                    self,
                    (
                        len(self.sessions(case)),
                        case["code"],
                        self.first_line(case),
                        self.auditor_line(case),
                        asked_line(body),
                        body.endswith("\n\n" + FENCED),
                        self.last_end(case),
                    ),
                    (
                        2,
                        1,
                        PHASE_PARK,
                        "plan-auditor: session `<id>`, verdict: none",
                        f"asked once more for the verdict line: {what}",
                        True,
                        NONE_END,
                    ),
                )

    def test_status_counts_an_asked_audit_once(self):
        # .5: the two end lines of one asked audit count as one audit.
        records = [
            {"event": "start", "at": T1, "step": "day-03/spec", "prefix": "audit", "session": "a1"},
            end("a1", "audit: Phase 0, no verdict line: asked once more", 0.25, 0, at=T1),
            end("a1", "audit: Phase 0, verdict: no plan change", 0.5, 0, at=T1),
        ]
        done = self.status(self.folder_of("status_asked"), records)
        count = "phase-end audits"
        same(
            self,
            (
                [line for line in done.stdout.splitlines() if line.startswith(count)],
                done.returncode,
            ),
            (["phase-end audits: 1 (1 no plan change, 0 plan change, 0 no verdict)"], 0),
        )

    def test_nothing_else_is_asked(self):
        # .6: an exact line, or a first session that gave no report or changed the project, is not asked.
        # The error, past-bound and changed replies hold the fenced report: an exact line is not asked.
        answer = reply("verdict: no plan change")
        plan_change = "Verdict: 1 finding\n\nverdict: plan change\n"
        cases = (
            ("no_plan_change", reply(phase_audit.REPORT, again=answer), ()),
            ("plan_change", reply(plan_change, again=answer), ()),
            ("no_result", reply(no_result=True, again=answer), ()),
            ("error", reply(FENCED, is_error=True, again=answer), ()),
            (
                "past",
                reply(FENCED, do=phase_audit.SLEEP, again=answer),
                ("--poll", "0.05", "--session-minutes", "0.1"),
            ),
            ("changed", reply(FENCED, do=phase_audit.UNTRACKED, again=answer), ()),
        )
        for name, first, extra in cases:
            with self.subTest(name):
                case = self.once(f"not_{name}", first, extra=extra)
                body = self.park_body(case) or ""
                same(self, (len(self.sessions(case)), "asked once more" in body), (1, False))

    def ask_ended(self, name, answer):
        # audit.run with run_session replaced: the fenced report, then answer(state). Returns what run
        # returned, with no session id, the count of sessions, and the end lines.
        audit = importlib.import_module("driver.audit")
        project = Path(self.root) / name
        (project / ".claude" / "agents").mkdir(parents=True)
        brief = project / ".claude" / "agents" / "plan-auditor.md"
        brief.write_bytes(phase_audit.BRIEF.encode("utf-8"))
        state = project / "state"
        args = mock.Mock(state=str(state), claude=sys.executable, model="opus")
        calls = []

        def session(argv, prompt, args, project, number, record):
            calls.append(argv)
            return answer(state) if len(calls) > 1 else (result_line(FENCED, 0.25), 0)

        with (
            mock.patch("driver.once.run_session", session),
            mock.patch("driver.livecheck.version", lambda *a: "2.1.170"),
            mock.patch("driver.review.snapshot", lambda project: {}),
            mock.patch("driver.review.changed", lambda before, after: None),
        ):
            done = audit.run(args, ROOT, str(project), {"budget_usd": 1}, {"step": "s"}, PHASE_PARK)
        line = None if done is None else (phase_audit.no_id(done[0]), *done[1:3])
        return line, len(calls), self.ends({"state": state})

    def test_a_stop_or_a_halt_in_the_ask(self):
        # A STOP or a halt file during the ask: no verdict end line, and the first run's cost is kept.
        def halted(state):
            (state / "halt").write_bytes(b"halted")
            return result_line("verdict: no plan change", 0.5), 0

        cases = (
            ("stop", lambda state: None, None),
            (
                "halt",
                halted,
                (
                    "halt: the halt file was set while the session ran (session `<id>`)",
                    1,
                    None,
                ),
            ),
        )
        for name, answer, line in cases:
            with self.subTest(name):
                same(self, self.ask_ended(f"ask_{name}", answer), (line, 2, [(ASKED, 0.25)]))


class VerdictAskedChainTest(ReviewCase, unittest.TestCase):
    # PhaseChainTest's level 3 helpers and PhaseAuditTest's --once readers, by assignment.
    box = phase_chain.PhaseChainTest.box
    hidden = phase_chain.PhaseChainTest.hidden
    run_steps = phase_chain.PhaseChainTest.run_steps
    holds = phase_chain.PhaseChainTest.holds
    starts = phase_chain.PhaseChainTest.starts
    steps = phase_chain.PhaseChainTest.steps
    build = phase_chain.PhaseChainTest.build
    audit_case = phase_chain.PhaseChainTest.audit_case
    run_driver = phase_chain.PhaseChainTest.run_driver
    chain_case = phase_chain.PhaseChainTest.chain_case
    on_ids = phase_chain.PhaseChainTest.on_ids
    records_of = phase_chain.PhaseChainTest.records_of
    found = phase_chain.PhaseChainTest.found
    records = phase_audit.PhaseAuditTest.records
    last_end = phase_audit.PhaseAuditTest.last_end
    first_line = phase_audit.PhaseAuditTest.first_line
    gh_issues = phase_audit.PhaseAuditTest.gh_issues
    park_title = phase_audit.PhaseAuditTest.park_title
    park_body = phase_audit.PhaseAuditTest.park_body
    auditor_line = phase_audit.PhaseAuditTest.auditor_line

    def test_the_answer_chains(self):
        # .2: at level 3 the answer's line decides: `no plan change` chains, `plan change` parks.
        seen = {}
        for v, answered in (
            ("no plan change", "verdict: no plan change"),
            ("plan change", "verdict: plan change"),
        ):
            self.chain_case(f"chain_{v.replace(' ', '_')}", FENCED, answered=answered)
            self.on_ids((A, escape.U, escape.R))
            found = self.found(self.folder, self.state, self.seeded)
            seen[f"chains, {v}"] = found["chains"]
            seen[f"park issues, {v}"] = found["park issues"]
            seen[f"audit starts, {v}"] = found["audit starts"]
        same(
            self,
            seen,
            {
                "chains, no plan change": [CHAIN],
                "park issues, no plan change": [],
                "audit starts, no plan change": 1,
                "chains, plan change": [],
                "park issues, plan change": [PHASE_PARK],
                "audit starts, plan change": 1,
            },
        )

    def audit_ends(self, state):
        # The outcomes of the audit session's end lines, in order.
        records = self.records_of(state)
        audits = [
            r.get("session")
            for r in records
            if r.get("event") == "start" and r.get("prefix") == "audit"
        ]
        return [
            r.get("outcome")
            for r in records
            if r.get("event") == "end" and r.get("session") in audits
        ]

    def test_a_change_in_the_answer_parks(self):
        # .4: an answer that leaves an untracked file parks as a changed project does, and does not
        # chain; level 3 first, through the fake docker, whose --resume answer writes the file.
        with self.subTest("level 3"):
            self.chain_case("changed_3", FENCED, answered="verdict: no plan change")
            path = self.folder / "docker" / "fake.json"
            spec = json.loads(path.read_bytes())
            for entry in spec["run"]:
                if entry.get("tail") == ["--resume", A]:
                    entry["files"] = {str(self.folder / "project" / "untracked.txt"): "x"}
            path.write_bytes(json.dumps(spec).encode("utf-8"))
            self.on_ids((A, escape.U, escape.R))
            found = self.found(self.folder, self.state, self.seeded)
            ends = self.audit_ends(self.state)
            same(
                self,
                {
                    "chains": found["chains"],
                    "park issues": [phase_audit.no_id(t) for t in found["park issues"]],
                    "last audit end": ends[-1] if ends else None,
                },
                {"chains": [], "park issues": [CHANGED], "last audit end": NONE_END},
            )
        with self.subTest("--once"):
            answer = reply("verdict: no plan change", do=phase_audit.UNTRACKED)
            case = self.audit_case("changed_once", reply(FENCED, again=answer))
            case["code"], case["out"] = self.run_driver(case, "--once")
            body = self.park_body(case) or ""
            same(
                self,
                (
                    phase_audit.no_id(self.first_line(case)),
                    case["code"],
                    phase_audit.no_id(self.park_title(case)),
                    self.last_end(case),
                    "Nothing found." in body,
                ),
                (CHANGED, 1, CHANGED, NONE_END, False),
            )


if __name__ == "__main__":
    unittest.main()
