"""Day 17 Track C, C17.11 to C17.14: level 3 chains phases. With the level in force 3, a phase-end audit
whose verdict is `no plan change` starts the step instead of parking: a `chain` record in the run log, one
comment on the run's issue, and no second audit when a later `on` comes back to the same step (C17.11).
Every other phase end parks: level 3 with `plan change` or no verdict, level 1, level 2, a level 3 lowered
to 2 by an escape, and --once (C17.12). status.level_3_run counts a `chain` record as a phase's end
(C17.13), and status prints `phases chained: <n>` (C17.14).

Level 2 and 3 run EscapeTest's container set-up, the audit answered by the fake docker; level 1 and --once
run PhaseAuditTest's. Both take the phase-end drift of tests/test_once_parks.py: Phase 0 ends at Day 03.
No compared value holds a session uuid or a path: a path is compared as a bool."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# The modules, not the classes: a class imported by name would have its tests collected here again.
from driver.tests import test_escape as escape
from driver.tests import test_phase_audit as phase_audit
from driver.tests.fake_audit import reply
from driver.tests.test_dry_run import git
from driver.tests.test_github import read_bodies
from driver.tests.test_level_2_blocker import container_merges
from driver.tests.test_level_in_force import lines_of
from driver.tests.test_merge_wait import view
from driver.tests.test_once_parks import phase_drift
from driver.tests.test_review_loop import HEAD, R, ReviewCase, rewrite, same
from driver.tests.test_status import T1, T2, end, start

U, U2, R2 = escape.U, escape.U2, escape.R2
# The audit's session: audit.run takes the first uuid4, so the audit's uuid goes first.
A = "00000000-0000-4000-8000-000000000030"
PHASE_PARK = phase_audit.PHASE_PARK
CHAIN = "chain: the end of Phase 0: Day 03 starts Phase 1"
CLOSE = "Day 02: the closing PR"
REPORT = phase_audit.REPORT
PLAN_CHANGE = "Verdict: 1 finding\n\nPhase 1 needs a new Day.\n\nverdict: plan change\n"
NO_VERDICT = "Verdict: consistent\n\nNothing found.\n"
PRS = [
    {"number": n, "headRefName": branch, "url": "u", "author": "me"}
    for n, branch in [(12, "day-02/close-the-day"), (13, "day-03/spec-x")]
]
ONE = [view("OPEN", head=HEAD), view("OPEN", head=HEAD), view("MERGED", head=HEAD)]
SIX = ONE + ONE
# Day 16's lowering of level 3 to 2 on an escape, as tests/test_escape.py writes it.
LOWERED = {
    "event": "level",
    "level": 2,
    "from": 3,
    "escapes": escape.ESCAPED,
    "at": "2026-11-27T00:00:00Z",
}


def close_drift():
    # Day 02's close first, in Phase 0: its session writes the phase-end drift, so the run reaches the
    # phase end with the run's issue open.
    return {**phase_drift(), "now": {"next_step": CLOSE, "open_prs": []}}


def level_3_records(phase=0):
    # escape.phase_spans' two phases at level 2, then the 15 container merges level 2 counts after the
    # last phase-end park, each start at level 3 in the drift's ended phase and each merge the driver's:
    # after a chain they are the newest span, so level 3's count holds for a second `on`.
    merges = container_merges(101, 15)
    for record in merges:
        if record["event"] == "start":
            record.update(level=3, phase=phase)
        elif record["event"] == "merged":
            record["by"] = "driver"
    return escape.phase_spans() + merges


class PhaseChainTest(ReviewCase, unittest.TestCase):
    # EscapeTest's container helpers and PhaseAuditTest's builder, by assignment.
    box = escape.EscapeTest.box
    hidden = escape.EscapeTest.hidden
    run_steps = escape.EscapeTest.run_steps
    holds = escape.EscapeTest.holds
    starts = escape.EscapeTest.starts
    steps = escape.EscapeTest.steps
    build = escape.EscapeTest.build
    audit_case = phase_audit.PhaseAuditTest.build
    run_driver = phase_audit.PhaseAuditTest.run_driver
    folder_of = phase_audit.PhaseAuditStatusTest.folder_of
    status_of = phase_audit.PhaseAuditStatusTest.status

    def chain_case(
        self, name, report, level=3, steps=1, views=ONE, start=None, switches=None, answered=None
    ):
        # EscapeTest.case with the audit answered by the fake docker, the plan-auditor's brief in the
        # project, the phase-end drift, and the run log seeded for level 3's count. The ask for the
        # verdict line resumes the audit's session: its answer is `answered`, or the report again.
        target = Path(self.root) / name / "drift.json"
        later = {str(target): json.dumps(phase_drift())} if start is not None else None
        asked = escape.answer(A, report if answered is None else answered)
        asked["tail"] = ["--resume", A]
        self.box(
            name,
            run=[
                escape.answer(A, report),
                asked,
                escape.answer(U, files=later),
                escape.answer(R, "REVIEW: none"),
                escape.answer(U2),
                escape.answer(R2, "REVIEW: none"),
            ],
            steps=steps,
        )
        self.reviewed(views=list(views))
        rewrite(self.folder / "gh" / "fake.json", prs=PRS)
        rewrite(self.folder / "driver.json", level=level)
        self.holds()
        project = self.folder / "project"
        (project / ".claude" / "agents").mkdir(parents=True)
        (project / ".claude" / "agents" / "plan-auditor.md").write_bytes(
            phase_audit.BRIEF.encode("utf-8")
        )
        git(project, "add", "-A")
        git(project, "commit", "-m", "brief")
        git(project, "push", "origin", "main")
        seeded = level_3_records()
        (self.state / "run.jsonl").write_bytes(
            b"".join(json.dumps(record).encode("utf-8") + b"\n" for record in seeded)
        )
        self.seeded = len(seeded)
        target.write_bytes(json.dumps(start or phase_drift()).encode("utf-8"))
        if switches is not None:
            (self.state / "switches.jsonl").write_bytes(switches)

    def fail_comments(self):
        # The audit's answer turns the fake gh's comments off once level 2's protection read is done.
        gh_spec = json.loads((self.folder / "gh" / "fake.json").read_bytes())
        gh_spec["comment_code"] = 1
        files = {str(self.folder / "gh" / "fake.json"): json.dumps(gh_spec)}
        path = self.folder / "docker" / "fake.json"
        spec = json.loads(path.read_bytes())
        for entry in spec["run"]:
            if entry.get("tail") == ["--session-id", A]:
                entry["files"] = files
        path.write_bytes(json.dumps(spec).encode("utf-8"))

    def on_ids(self, ids):
        return escape.EscapeTest.on(self, ids)

    def records_of(self, state):
        log = state / "run.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_bytes().decode("utf-8").splitlines()]

    def found(self, folder, state, seeded=0):
        # What C17.11 and C17.12 read: the park issues, the chain lines, the audit and step starts the
        # run added, and the comments on the run's issue that begin with the chain line.
        records = self.records_of(state)[seeded:]
        gh_issues = json.loads((folder / "gh" / "fake.json").read_bytes())["issues"]
        runs = [str(i["number"]) for i in gh_issues if i["title"].startswith("Driver run")]
        bodies = read_bodies(folder / "gh") if (folder / "gh" / "bodies.jsonl").exists() else []
        comments = [
            b["body"]
            for b in bodies
            if b["args"][:2] == ["issue", "comment"]
            and len(b["args"]) > 2
            and b["args"][2] in runs
            and b["body"].startswith(CHAIN)
        ]
        return {
            "park issues": [i["title"] for i in gh_issues if "parked" in i.get("labels", [])],
            "chains": [r.get("line") for r in records if r.get("event") == "chain"],
            "audit starts": len(
                [r for r in records if r.get("event") == "start" and r.get("prefix") == "audit"]
            ),
            "step starts": len(
                [
                    r
                    for r in records
                    if r.get("event") == "start" and r.get("prefix") not in ("review", "audit")
                ]
            ),
            "comments": len(comments),
            "comment head": comments[0].splitlines()[0] if comments else None,
            "file left": any(state.glob("chain-*.md")),
        }

    def test_no_plan_change_chains(self):
        # C17.11: at level 3 a `no plan change` verdict starts the step: no park issue, one chain record,
        # one comment on the run's issue holding the chain line then the report, and no file left.
        self.chain_case("chains", REPORT, views=SIX)
        code, _, _, _ = self.on_ids((A, U, R))
        first = self.found(self.folder, self.state, self.seeded)
        first["park issues"] = len(first["park issues"])
        same(
            self,
            first,
            {
                "park issues": 0,
                "chains": [CHAIN],
                "audit starts": 1,
                "step starts": 1,
                "comments": 1,
                "comment head": CHAIN,
                "file left": False,
            },
        )
        # A second `on` comes back to the same step: no second audit, no second record, not refused.
        _, out2, err2, _ = self.on_ids((U2, R2))
        second = self.found(self.folder, self.state, self.seeded)
        refused = any(line.startswith("cannot start") for line in (out2 + err2).splitlines())
        same(
            self,
            {
                "audit starts": second["audit starts"],
                "chains": len(second["chains"]),
                "step starts": second["step starts"],
                "refused": refused,
            },
            {"audit starts": 1, "chains": 1, "step starts": 2, "refused": False},
        )
        # A failed comment does not stop the run, and leaves the report's file.
        self.chain_case("comment_fails", REPORT)
        self.fail_comments()
        code3, out3, _, _ = self.on_ids((A, U, R))
        third = self.found(self.folder, self.state, self.seeded)
        same(
            self,
            {
                "step starts": third["step starts"],
                "no comment line": any(
                    line.startswith("chain: no comment on #") for line in out3.splitlines()
                ),
                "file left": third["file left"],
                "code": code3,
            },
            {"step starts": 1, "no comment line": True, "file left": True, "code": code},
        )
        # The run reaches the phase end after a step of its own: the comment posts right away.
        self.chain_case("right_away", REPORT, steps=2, views=SIX, start=close_drift())
        self.on_ids((U, R, A, U2, R2))
        fourth = self.found(self.folder, self.state, self.seeded)
        same(
            self,
            {"chains": fourth["chains"], "comments": fourth["comments"]},
            {"chains": [CHAIN], "comments": 1},
        )

    def test_other_phase_ends_park(self):
        # C17.12: every phase end but level 3's `no plan change` parks with the phase end's issue, writes
        # no chain record and starts no step.
        verdicts = [("no plan change", REPORT), ("plan change", PLAN_CHANGE), ("none", NO_VERDICT)]
        cases = [(f"three_{v}", 3, "on", text) for v, text in verdicts[1:]]
        for v, text in verdicts:
            cases += [
                (f"one_{v}", 1, "on", text),
                (f"two_{v}", 2, "on", text),
                (f"lowered_{v}", 3, "lowered", text),
                (f"once_{v}", 1, "once", text),
            ]
        for name, level, how, text in cases:
            with self.subTest(name):
                slug = name.replace(" ", "_")
                if level == 1:
                    case = self.audit_case(slug, reply(text))
                    words = ("on", "--poll", "0.01", "--wait-minutes", "0.5")
                    self.run_driver(case, *(["--once"] if how == "once" else words))
                    folder, state, seeded = case["folder"], case["state"], 0
                else:
                    switches = lines_of(LOWERED) if how == "lowered" else None
                    self.chain_case(slug, text, level=level, switches=switches)
                    self.on_ids((A, U, R))
                    folder, state, seeded = self.folder, self.state, self.seeded
                found = self.found(folder, state, seeded)
                same(
                    self,
                    (found["park issues"], found["chains"], found["step starts"]),
                    ([PHASE_PARK], [], 0),
                )

    def test_level_3_run_counts_chains(self):
        # C17.13: a chain ends a phase as a phase-end park does: Phases 1 to 4, the third chained, each
        # span one level 2 step of its phase, a driver merge and an audit start before its end.
        from driver import status

        records = []
        for k in (1, 2, 3, 4):
            words = f"the end of Phase {k}: Day 0{k + 1} starts Phase {k + 1}"
            records += [
                {
                    "event": "start",
                    "at": f"2026-11-08T1{k}:00:00Z",
                    "step": f"Day 0{k} Track A: x",
                    "prefix": f"day-0{k}/track-a",
                    "session": f"s{k}",
                    "level": 2,
                    "phase": k,
                },
                {
                    "event": "merged",
                    "at": f"2026-11-08T1{k}:05:00Z",
                    "pr": k,
                    "changed": False,
                    "by": "driver",
                },
                {
                    "event": "start",
                    "at": f"2026-11-08T1{k}:10:00Z",
                    "step": f"Day 0{k + 1}: read the spec against the code, then the spec-change PR",
                    "prefix": "audit",
                    "session": f"a{k}",
                },
                {
                    "event": "chain" if k == 3 else "park",
                    "at": f"2026-11-08T1{k}:20:00Z",
                    "step": f"Day 0{k + 1}: read the spec against the code, then the spec-change PR",
                    "line": ("chain: " if k == 3 else "park: ") + words,
                },
            ]
        same(self, {"level 3 run": status.level_3_run(records, [])}, {"level 3 run": 4})

    def test_status_counts_chains(self):
        # C17.14: status prints `phases chained: <n>` from the chain records, right after the phase-end
        # audits line, and no such line when the log holds none.
        audits = [
            {"event": "start", "at": at, "step": "day-03/spec", "prefix": "audit", "session": s}
            for s, at in (("a1", T1), ("a2", T2))
        ]
        ends = [
            end("a1", "audit: Phase 0, verdict: no plan change", 0.5, 0, at=T1),
            end("a2", "audit: Phase 1, verdict: no plan change", 0.5, 0, at=T2),
        ]
        chains = [
            {
                "event": "chain",
                "at": at,
                "line": f"chain: the end of Phase {p}: Day 0{p + 3} starts Phase {p + 1}",
                "session": s,
            }
            for p, s, at in ((0, "a1", T1), (1, "a2", T2))
        ]
        two = self.status_of(self.folder_of("status_two"), audits + ends + chains)
        none = self.status_of(
            self.folder_of("status_none"),
            [start("s1", "day-05/spec", T1), end("s1", "opened: #20", 0.25, 0)],
        )
        count = "phases chained"
        lines = two.stdout.splitlines()
        audited = [i for i, line in enumerate(lines) if line.startswith("phase-end audits")]
        # True when the count line is missing, so the base's red is the count alone.
        after = all(
            audited and i == audited[0] + 1
            for i, line in enumerate(lines)
            if line.startswith(count)
        )
        same(
            self,
            {
                "two chains": [line for line in lines if line.startswith(count)],
                "none": [line for line in none.stdout.splitlines() if line.startswith(count)],
                "after audits": after,
                "codes": (two.returncode, none.returncode),
            },
            {
                "two chains": ["phases chained: 2"],
                "none": [],
                "after audits": True,
                "codes": (0, 0),
            },
        )


if __name__ == "__main__":
    unittest.main()
