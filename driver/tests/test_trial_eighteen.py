"""The trial's Day 18 record, docs/trial/day-18.md, and the copies beside it: run-18.jsonl (the run
log), switches-18.jsonl, refusals-18.jsonl and chain-18.md (the one phase-end audit's report). The
trial ran at level 2 until an escape lowered it to 1 and never reached level 3; the record names
every phase it reached, every audit, merge, park, halt and refusal, and the cost the copies hold.
The test reads the record and the copies only, never the state folder: the copies go into a
temporary state folder for runlog and status, so importing this module reads nothing."""

import collections
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import runlog, status, switchlog

TRIAL = ROOT / "docs" / "trial"
SECTIONS = [
    "Set-up",
    "The stop",
    "Level 2",
    "Level 3",
    "Phases",
    "Audits",
    "Merges",
    "Parks",
    "Refusals",
    "The reviewer",
    "Cost",
    "Unverified",
    "Evidence",
]
HEX40 = r"[0-9a-f]{40}"
COMMENT = r"comment https://github.com/Yusuprozimemet/bearing/pull/{pr}#issuecomment-\d+"
STAMP = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"
# The phases the run reached, with the Day each one is.
PHASES = [(15, 23), (16, 24), (17, 25), (18, 26)]
# The paths H17.4 left untested, in the spec's order (C18.12).
PATHS = [
    "PARK: the audit found nothing",
    "record branch",
    "halted_after",
    "STOP -9 off Linux",
    "chained step before a run issue",
    "chain comment",
    "--dry-run with a chain record",
    "timed out and exited wording",
    "level_3_run de-duplication",
    "line == step.line guard",
]
DOCKER_HEADER = "CONTAINER ID   IMAGE     COMMAND   CREATED   STATUS    PORTS     NAMES"
AUDIT_END = "audit: Phase 15, verdict: no plan change"
PHASE_15_PARK = "park: the end of Phase 15: Day 24 starts Phase 16"


def _at(record):
    # The copies' times are all UTC stamps, so a string comparison orders them; a line without one
    # sorts before every stamp.
    value = record.get("at")
    return value if isinstance(value, str) else ""


def _step_start(record):
    # A step's start: not a review's or a phase-end audit's.
    return record.get("event") == "start" and record.get("prefix") not in ("review", "audit")


def _cut(text):
    # A refused input as the record quotes it: its first 100 characters.
    return text if len(text) <= 100 else text[:100] + "..."


class TrialEighteenTest(unittest.TestCase):
    longMessage = False

    def _text(self, name):
        path = TRIAL / name
        if not path.exists():
            self.fail(f"docs/trial/{name} does not exist")
        return path.read_bytes().decode("utf-8")

    def _jsonl(self, name):
        return [json.loads(line) for line in self._text(name).splitlines() if line.strip()]

    def _records(self, criterion):
        # The run log copy is read first, so that its absence is the first failure of a test.
        run = self._text("run-18.jsonl")
        switches = self._text("switches-18.jsonl")
        refusals = self._text("refusals-18.jsonl")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        state = folder.name
        os.makedirs(os.path.join(state, "refusals"))
        copies = {
            os.path.join(state, "run.jsonl"): run,
            os.path.join(state, "switches.jsonl"): switches,
            os.path.join(state, "refusals", "hooks.jsonl"): refusals,
        }
        for path, text in copies.items():
            with open(path, "wb") as f:
                f.write(text.encode("utf-8"))
        records, reason = runlog.read(state)
        self.assertIsNone(reason, msg=f"{criterion}: the run log copy cannot be read")
        self.assertIsInstance(records, list, msg=f"{criterion}: the run log copy is not a list")
        return state, records

    def _section(self, text, title, criterion):
        lines = [line.rstrip("\r") for line in text.split("\n")]
        heading = "## " + title
        if heading not in lines:
            self.fail(f"{criterion}: section missing: {title}")
        start = lines.index(heading) + 1
        end = next(
            (i for i in range(start, len(lines)) if lines[i].startswith("## ")),
            len(lines),
        )
        return lines[start:end]

    def _label(self, lines, name, criterion):
        prefix = "- " + name + ": "
        found = [line[len(prefix) :] for line in lines if line.startswith(prefix)]
        if not found:
            self.fail(f"{criterion}: line missing: {name}")
        if len(found) > 1:
            self.fail(f"{criterion}: line twice: {name}")
        return found[0]

    def _lowerings(self, switches):
        # A lowering is a switch log line with a `from`; a raise is a level line without one.
        return [record for record in switches if "from" in record]

    def test_run_log_is_the_trial(self):
        state, records = self._records("C18.4")
        switches = self._jsonl("switches-18.jsonl")

        lowerings = self._lowerings(switches)
        self.assertEqual(len(lowerings), 1, msg="C18.4: not exactly one lowering")
        lowering = lowerings[0]
        self.assertEqual(
            (lowering.get("from"), lowering.get("level"), lowering.get("escapes")),
            (2, 1, ["D23.4"]),
            msg="C18.4: the lowering is not from 2 to 1 on D23.4",
        )
        after = switches[switches.index(lowering) + 1 :]
        self.assertFalse(
            any(r.get("event") == "level" and "from" not in r for r in after),
            msg="C18.4: a raise after the lowering",
        )

        ended = {r.get("session") for r in records if r.get("event") == "end"}
        halted = {r.get("session") for r in switches if r.get("event") == "halt"}
        for index, record in enumerate(records):
            if record.get("event") != "start":
                continue
            session = record.get("session")
            parked = any(
                later.get("event") == "park"
                and f"the run log names session `{session}` for this step, with no end"
                in str(later.get("line"))
                for later in records[index + 1 :]
            )
            self.assertTrue(
                session in ended or parked or session in halted,
                msg="C18.4: a start with no end",
            )

        for index, record in enumerate(records):
            if record.get("event") not in ("merged", "closed"):
                continue
            waited = any(
                r.get("event") == "wait" and r.get("pr") == record.get("pr")
                for r in records[:index]
            )
            self.assertTrue(waited, msg="C18.4: a merge with no wait")

        self.assertFalse(
            any(r.get("event") == "start" and r.get("level") == 3 for r in records),
            msg="C18.4: a start at level 3",
        )
        cut = lowering.get("at")
        before = [r for r in records if _step_start(r) and _at(r) < cut]
        later = [r for r in records if _step_start(r) and _at(r) >= cut]
        self.assertTrue(before and later, msg="C18.4: no step on one side of the lowering")
        self.assertTrue(
            all(r.get("level") == 2 for r in before),
            msg="C18.4: a step before the lowering not at level 2",
        )
        self.assertTrue(
            all("level" not in r for r in later),
            msg="C18.4: a step after the lowering carries a level",
        )

        read, reason = switchlog.read(state)
        self.assertIsNone(reason, msg="C18.4: the switch log copy cannot be read")
        count = status.level_3_run(records, read)
        self.assertEqual(count, 0, msg="C18.4: level_3_run is not 0")

        text = self._text("day-18.md")
        level_2 = self._section(text, "Level 2", "C18.4")
        # status._report writes this line inline at level 2 or 3; the trial ended at level 1.
        expected = (
            f"level 3: {count} of {status.LEVEL_3_RUN} phases in a row at "
            "level 2 with no escape, no merge by hand and no step at level 1"
        )
        self.assertEqual(
            self._label(level_2, "level 3 line", "C18.4"),
            expected,
            msg="C18.4: the level 3 line is not status's",
        )
        self.assertTrue(
            any("Phase 15 (Day 23)" in line for line in level_2),
            msg="C18.4: Level 2 does not name Phase 15",
        )
        self.assertTrue(
            any(
                line.startswith("- why it does not count: the lowering falls in Phase 15's span")
                for line in level_2
            ),
            msg="C18.4: Level 2 does not say why Phase 15 does not count",
        )
        for record in lowerings:
            line = (
                f"- lowering: {record.get('at')}, level {record.get('from')} to "
                f"{record.get('level')}, escapes {', '.join(record.get('escapes') or [])}"
            )
            self.assertIn(line, level_2, msg="C18.4: Level 2 does not name the lowering")
        raises = [r for r in switches if r.get("event") == "level" and "from" not in r]
        expected_raises = [f"- raise: {r.get('at')}" for r in raises] or ["- raise: no raise"]
        for line in expected_raises:
            self.assertIn(line, level_2, msg="C18.4: Level 2 does not name the raises")

        level_3 = " ".join(self._section(text, "Level 3", "C18.4"))
        for words in ("no step ran at level 3", "D18.20", "D18.21"):
            self.assertIn(words, level_3, msg="C18.4: Level 3 does not say why")

        for index, record in enumerate(records):
            if record.get("event") != "merged" or record.get("by") != "driver":
                continue
            reviewed = any(
                r.get("event") == "review"
                and r.get("pr") == record.get("pr")
                and r.get("blockers") == 0
                for r in records[:index]
            )
            self.assertTrue(reviewed, msg="C18.4: a driver merge with no review of 0 blockers")

    def test_no_phase_started(self):
        report = self._text("chain-18.md")
        _, records = self._records("C18.5")

        self.assertFalse(
            any(r.get("event") == "chain" for r in records),
            msg="C18.5: the copy holds a chain record",
        )
        audits = [r for r in records if r.get("event") == "start" and r.get("prefix") == "audit"]
        self.assertEqual(len(audits), 1, msg="C18.5: not exactly one audit start")
        session = audits[0].get("session")
        ends = [
            index
            for index, r in enumerate(records)
            if r.get("event") == "end" and r.get("session") == session
        ]
        self.assertEqual(len(ends), 1, msg="C18.5: the audit has not one end")
        self.assertEqual(
            records[ends[0]].get("outcome"),
            AUDIT_END,
            msg="C18.5: the audit's end is not no plan change on Phase 15",
        )
        self.assertLess(ends[0] + 1, len(records), msg="C18.5: the copy ends at the audit's end")
        following = records[ends[0] + 1]
        self.assertEqual(
            (following.get("event"), following.get("line")),
            ("park", PHASE_15_PARK),
            msg="C18.5: the audit's end is not followed by Phase 15's park",
        )

        lines = [line.strip() for line in report.splitlines() if line.strip()]
        self.assertTrue(lines, msg="C18.5: the audit's report is empty")
        self.assertEqual(
            lines[-1],
            "verdict: no plan change",
            msg="C18.5: the audit's report does not end with no plan change",
        )

    def test_every_phase_named(self):
        text = self._text("day-18.md")
        lines = self._section(text, "Phases", "C18.5")

        named = {}
        for phase, day in PHASES:
            prefix = f"- Phase {phase} (Day {day}): "
            found = [line for line in lines if line.startswith(prefix)]
            self.assertEqual(len(found), 1, msg="C18.5: a phase not named once")
            named[phase] = found[0]
        for words in ("level 2", "audit"):
            self.assertIn(words, named[15], msg="C18.5: Phase 15's line does not say how it ran")
        for phase in (16, 17):
            for words in ("C01.3", "D18.20"):
                self.assertIn(words, named[phase], msg="C18.5: a phase with no audit not explained")
        self.assertIn("park: every day is done", named[18], msg="C18.5: Phase 18's end not named")

    def test_every_audit_named(self):
        text = self._text("day-18.md")
        _, records = self._records("C18.6")
        lines = self._section(text, "Audits", "C18.6")

        audits = [r for r in records if r.get("event") == "start" and r.get("prefix") == "audit"]
        phases = collections.Counter()
        for start in audits:
            session = start.get("session")
            ends = [r for r in records if r.get("event") == "end" and r.get("session") == session]
            outcome = str(ends[-1].get("outcome")) if ends else "no end"
            line = f"- audit {start.get('at')}, session {session}: {outcome}"
            self.assertIn(line, lines, msg="C18.6: an audit start not named")
            match = re.match(r"audit: Phase (\d+),", outcome)
            if match:
                phases[int(match.group(1))] += 1

        for phase in (15, 16, 17):
            count = phases[phase]
            line = f"- Phase {phase}'s end: {count} audit" + ("" if count == 1 else "s")
            self.assertIn(line, lines, msg="C18.6: a phase end's audit count not named")
        self.assertTrue(
            records
            and records[0].get("event") == "park"
            and "the end of Phase 14" in str(records[0].get("line")),
            msg="C18.6: the copy does not start at Phase 14's park",
        )
        self.assertIn(
            "- Phase 14's end: its audit ran before the copy (the copy's first line is its park)",
            lines,
            msg="C18.6: Phase 14's end not named",
        )

        for name, printed in (
            ("phase-end audits", status._audits(records)),
            ("phases chained", status._chains(records)),
            ("audits with no findings", status._found_nothing(records)),
        ):
            if printed:
                self.assertIn(printed[0], lines, msg="C18.6: a status audit line not quoted")
            else:
                self.assertTrue(
                    any(line.startswith(f"- {name} not printed") for line in lines),
                    msg="C18.6: a status audit line not said to be unprinted",
                )

        rows = status._steps(records)
        for start in audits:
            mine = [
                row
                for row in rows
                if "phase-end audit before " in row and f"session `{start.get('session')}`" in row
            ]
            self.assertEqual(len(mine), 1, msg="C18.6: status gives not one row for an audit")
            self.assertIn(mine[0], lines, msg="C18.6: an audit's steps row not quoted")

    def test_every_merge_named(self):
        text = self._text("day-18.md")
        _, records = self._records("C18.7")
        merges = self._section(text, "Merges", "C18.7")

        for record in records:
            if record.get("event") != "merged":
                continue
            pr, at = record.get("pr"), record.get("at")
            if record.get("by") == "driver":
                line = f"- #{pr} by the driver at {at}, head {record.get('head')}"
                self.assertIn(line, merges, msg="C18.7: a driver merge not named")
            elif record.get("by") is None:
                prefix = f"- merged by hand: #{pr} at {at}"
                self.assertTrue(
                    any(line.startswith(prefix) for line in merges),
                    msg="C18.7: a merge by hand not named",
                )

    def test_every_park_named(self):
        text = self._text("day-18.md")
        _, records = self._records("C18.7")
        switches = self._jsonl("switches-18.jsonl")
        parks = self._section(text, "Parks", "C18.7")

        for record in records:
            if record.get("event") == "park":
                line = f"- {record.get('at')}: {record.get('line')}"
                self.assertIn(line, parks, msg="C18.7: a park not named")
        for line in status._parks(records):
            self.assertIn(line, parks, msg="C18.7: a parks by reason line not quoted")
        for record in switches:
            if record.get("event") == "halt":
                line = f"- halt {record.get('at')}: {record.get('why')}"
                self.assertIn(line, parks, msg="C18.7: a halt not named")

    def test_every_refusal_named(self):
        text = self._text("day-18.md")
        _, records = self._records("C18.7")
        hooks = self._jsonl("refusals-18.jsonl")
        refusals = self._section(text, "Refusals", "C18.7")

        logged = {(h.get("session"), h.get("tool"), h.get("input")) for h in hooks}
        for record in records:
            if record.get("event") != "end":
                continue
            session = record.get("session")
            for item in record.get("refused") or []:
                tool, given = item.get("tool"), str(item.get("input"))
                line = f"- refused, session {session}: {tool} `{_cut(given)}`"
                self.assertIn(line, refusals, msg="C18.7: a refused tool not named")
                if (session, tool, item.get("input")) not in logged:
                    self.assertTrue(
                        any(
                            line.startswith(f"- not in the hook log: session {session}, {tool} ")
                            for line in refusals
                        ),
                        msg="C18.7: a refusal the hook file lacks not said so",
                    )

        for hook in hooks:
            line = f"- hook {hook.get('at')}, session {hook.get('session')}: {hook.get('line')}"
            self.assertIn(line, refusals, msg="C18.7: a hook refusal not named")

        self.assertTrue(
            any("no rows for 2026-12-08" in line for line in refusals),
            msg="C18.7: Refusals does not say refusals.json has no row for the trial",
        )

    def test_sections_in_order(self):
        text = self._text("day-18.md")
        headings = [
            line[len("## ") :].rstrip("\r") for line in text.split("\n") if line.startswith("## ")
        ]
        self.assertEqual(headings, SECTIONS, msg="C18.7: the sections are not in In scope's order")

    def test_every_review_named(self):
        text = self._text("day-18.md")
        _, records = self._records("C18.8")
        lines = self._section(text, "The reviewer", "C18.8")

        for record in records:
            if record.get("event") != "review":
                continue
            pr, session = record.get("pr"), record.get("session")
            mine = [line for line in lines if line.startswith(f"- #{pr}, session {session}, ")]
            self.assertTrue(mine, msg="C18.8: a review not named")
            prefix = (
                f"- #{pr}, session {session}, head {record.get('head')}, "
                f"{record.get('blockers')} blockers, "
            )
            rests = [line[len(prefix) :] for line in mine if line.startswith(prefix)]
            named = any(
                re.fullmatch(COMMENT.format(pr=pr), rest)
                or (rest.startswith("no comment: ") and rest[len("no comment: ") :].strip())
                for rest in rests
            )
            self.assertTrue(named, msg="C18.8: a review's head, blockers or comment differ")

    def test_cost_follows_the_copy(self):
        text = self._text("day-18.md")
        _, records = self._records("C18.9")
        lowered = self._label(self._section(text, "Set-up", "C18.9"), "lowered at", "C18.9")
        cost_section = self._section(text, "Cost", "C18.9")

        cost = status._cost(records)
        self.assertIn(cost, cost_section, msg="C18.9: cost line differs from status")
        index = cost_section.index(cost)
        self.assertEqual(
            cost_section[index + 1 : index + 2],
            [status._reviewer(records)],
            msg="C18.9: the reviewer line is not after the cost line",
        )

        self.assertTrue(
            all(_at(record) for record in records), msg="C18.9: a line of the copy has no at"
        )
        before = [record for record in records if _at(record) < lowered]
        after = [record for record in records if _at(record) >= lowered]
        for name, part in (("level 2 alone", before), ("level 1 alone", after)):
            worked = status._cost(part)
            self.assertTrue(worked.startswith("cost: "), msg="C18.9: status's cost has no cost: ")
            self.assertIn(
                f"{name}: " + worked[len("cost: ") :],
                cost_section,
                msg="C18.9: a level alone line differs from status",
            )

        self.assertIn(
            "- baseline: $1.86 per merged pull request",
            cost_section,
            msg="C18.9: the baseline not named",
        )
        day_14 = "level 2 alone: $2.77, merged pull requests 2, $1.38 each (baseline $1.86)"
        self.assertIn("- Day 14: " + day_14, cost_section, msg="C18.9: Day 14's line not named")
        self.assertIn(
            day_14,
            [line.rstrip("\r") for line in self._text("day-14.md").split("\n")],
            msg="C18.9: Day 14's line is not in Day 14's record",
        )
        replies = self._label(cost_section, "replies per merged pull request", "C18.9")
        self.assertTrue(
            re.fullmatch(r"[0-9.]+ \(baseline 34\.4\)", replies),
            msg="C18.9: replies per merged pull request not beside 34.4",
        )

    def test_stop_named(self):
        text = self._text("day-18.md")
        _, records = self._records("C18.10")
        switches = self._jsonl("switches-18.jsonl")
        lines = self._section(text, "The stop", "C18.10")

        halts = [
            r
            for r in switches
            if r.get("event") == "halt" and str(r.get("why")).startswith("STOP issue")
        ]
        self.assertEqual(len(halts), 1, msg="C18.10: not one STOP halt")
        halt = halts[0]
        session = str(halt.get("session"))
        self.assertIn(
            f"session {session}",
            self._label(lines, "halt", "C18.10"),
            msg="C18.10: the halted session not named",
        )
        number = re.search(r"#(\d+)", str(halt.get("why")))
        self.assertTrue(number, msg="C18.10: the STOP halt names no issue")
        self.assertEqual(
            self._label(lines, "STOP issue", "C18.10"),
            f"#{number.group(1)}",
            msg="C18.10: the STOP issue not named",
        )

        starts = [
            index
            for index, r in enumerate(records)
            if r.get("event") == "start" and r.get("session") == session
        ]
        self.assertEqual(len(starts), 1, msg="C18.10: the stopped session has not one start")
        self.assertEqual(
            records[starts[0]].get("level"), 2, msg="C18.10: the stopped start is not level 2"
        )
        self.assertEqual(
            self._label(lines, "start", "C18.10"),
            f"line {starts[0] + 1} of run-18.jsonl, level 2",
            msg="C18.10: the stopped start's line not named",
        )
        after = [
            index + 1
            for index, r in enumerate(records)
            if _at(r) > str(halt.get("at")) and session in json.dumps(r)
        ]
        expected = ", ".join(f"line {n}" for n in after) if after else "none"
        self.assertTrue(
            re.match(
                re.escape(expected) + r"\b(?!,? line \d)",
                self._label(lines, "after the halt", "C18.10"),
            ),
            msg="C18.10: the lines after the halt not named",
        )

        command = f"docker ps -a --filter name=driver-{session}"
        found = [index for index, line in enumerate(lines) if line.endswith(command)]
        self.assertEqual(len(found), 1, msg="C18.10: the docker ps command not quoted once")
        fence = next(
            (i for i in range(found[0] + 1, len(lines)) if lines[i].startswith("```")),
            None,
        )
        self.assertIsNotNone(fence, msg="C18.10: the docker ps block is not closed")
        block = lines[found[0] + 1 : fence]
        self.assertEqual(
            block[-1:], [DOCKER_HEADER], msg="C18.10: docker ps does not end at its header"
        )

    def test_set_up_follows_the_copy(self):
        text = self._text("day-18.md")
        _, records = self._records("C18.11")
        switches = self._jsonl("switches-18.jsonl")
        lines = self._section(text, "Set-up", "C18.11")

        level_2 = [r.get("at") for r in records if _step_start(r) and r.get("level") == 2]
        self.assertTrue(level_2, msg="C18.11: no step start at level 2")
        self.assertEqual(
            self._label(lines, "level 2 from", "C18.11"),
            level_2[0],
            msg="C18.11: level 2 from is not the first level 2 start",
        )
        lowerings = self._lowerings(switches)
        self.assertEqual(len(lowerings), 1, msg="C18.11: not one lowering to name")
        self.assertEqual(
            self._label(lines, "lowered at", "C18.11"),
            lowerings[0].get("at"),
            msg="C18.11: lowered at is not the lowering's time",
        )

        self.assertTrue(
            re.fullmatch(HEX40, self._label(lines, "driver main", "C18.11")),
            msg="C18.11: driver main is not 40 hex characters",
        )
        for name in ("verdict line", "spec-drift"):
            self.assertTrue(
                re.fullmatch(r"bearing [0-9a-f]{7,40}", self._label(lines, name, "C18.11")),
                msg="C18.11: a bearing commit is not named",
            )
        self.assertTrue(
            any(
                'plan-auditor.md | grep -n "verdict: no plan change"' in line
                and "git" in line
                and "show" in line
                for line in lines
            ),
            msg="C18.11: the verdict line's command not quoted",
        )
        self.assertTrue(
            re.fullmatch(
                r"Day \d+ before the extension, Day \d+ after",
                self._label(lines, "plan's last Day", "C18.11"),
            ),
            msg="C18.11: the plan's last Day not named",
        )
        for name in ("driver.json at level 2", "driver.json at level 1"):
            self.assertTrue(
                self._label(lines, name, "C18.11").strip(), msg="C18.11: driver.json not named"
            )

        evidence = self._section(text, "Evidence", "C18.11")
        for pr, day in ((175, 23), (187, 26)):
            self.assertTrue(
                any(
                    re.fullmatch(rf"- #{pr} \(Day {day}\): evidence run \d+, exit 0", line)
                    for line in evidence
                ),
                msg="C18.11: a closing PR's evidence run not named",
            )

    def test_unverified_names_each_path(self):
        text = self._text("day-18.md")
        _, records = self._records("C18.12")
        lines = self._section(text, "Unverified", "C18.12")

        for key in PATHS:
            prefix = f"- {key}: "
            found = [line[len(prefix) :] for line in lines if line.startswith(prefix)]
            self.assertTrue(found, msg="C18.12: an H17.4 path not named")
            self.assertEqual(len(found), 1, msg="C18.12: an H17.4 path named twice")
            rest = found[0]
            numbers = [int(n) for n in re.findall(r"line (\d+) of run-18\.jsonl", rest)]
            self.assertTrue(
                re.match(r"line \d+ of run-18\.jsonl, ", rest)
                or rest.startswith("not run in the trial, "),
                msg="C18.12: a path names neither a line nor not run",
            )
            self.assertTrue(
                all(1 <= n <= len(records) for n in numbers),
                msg="C18.12: a path names a line the copy does not have",
            )
        self._label(lines, "in progress", "C18.12")
        self._label(lines, "driver-runs.py", "C18.12")


if __name__ == "__main__":
    unittest.main()
