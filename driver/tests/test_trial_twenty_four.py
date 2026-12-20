"""The trial's Day 24 record, docs/trial/day-24.md, and the copies beside it: run-24.jsonl (the run
log), switches-24.jsonl (the switch log) and issues-24.json (the comments of the run's issues, as
`gh issue view <n> --json number,comments` gives them). On them, a day of bearing ran with every
command sent from Telegram (C24.18): each command the driver acted on is mirrored on an issue in the
words `once.mirror` writes, each merge was a `/merge`, each `on` followed a Telegram command, and the
record says what was done at the PC instead, and why. The test reads the record and the copies
only, never the state folder or the network."""

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TRIAL = ROOT / "docs" / "trial"
STAMP = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"
PC = "## What was done at the PC, and why"


class TrialTwentyFourTest(unittest.TestCase):
    longMessage = False

    def _text(self, name):
        path = TRIAL / name
        if not path.exists():
            self.fail(f"docs/trial/{name} does not exist")
        return path.read_bytes().decode("utf-8")

    def _jsonl(self, name):
        return [json.loads(line) for line in self._text(name).splitlines() if line.strip()]

    def _bodies(self, issues, command, outcome):
        # once.mirror's words: Telegram `<command>` from the maintainer, sent <stamp>: <outcome>.
        pattern = re.compile(
            "Telegram `"
            + re.escape(command)
            + "` from the maintainer, sent "
            + STAMP
            + ": "
            + outcome
        )
        return [
            c["body"] for issue in issues for c in issue["comments"] if pattern.fullmatch(c["body"])
        ]

    def test_every_command_from_the_phone(self):
        # The record is read first, so that its absence is this test's first failure.
        record = self._text("day-24.md")
        run = self._jsonl("run-24.jsonl")
        switches = self._jsonl("switches-24.jsonl")
        issues = json.loads(self._text("issues-24.json"))

        # The run's issues hold each kind of command once at least, in the mirror's words.
        for command, outcome in (("/on", "started"), ("/status", r"\S.*"), ("/note", r"\S.*")):
            self.assertTrue(
                self._bodies(issues, command, outcome),
                msg=f"C24.18: no `{command}` mirror on the run's issues",
            )

        # Every merge of the run was a /merge from Telegram, mirrored for its own pull request.
        merged = [r for r in run if r.get("event") == "merged"]
        self.assertTrue(merged, msg="C24.18: the run log copy has no merged line")
        for line in merged:
            pr = line["pr"]
            self.assertEqual(
                line.get("by"),
                "telegram",
                msg=f"C24.18: #{pr}'s merged line is by {line.get('by')!r}, not telegram",
            )
            outcome = re.escape(f"merged #{pr} at {line['head'][:7]}")
            self.assertTrue(
                self._bodies(issues, "/merge", outcome),
                msg=f"C24.18: no `/merge` mirror for #{pr}",
            )

        # Every `on` of the switch log followed a Telegram command that started it: none was
        # typed at the PC.
        started = False
        ons = 0
        for line in switches:
            if line.get("event") == "telegram":
                started = started or "on: started" in line.get("outcome", "")
            elif line.get("event") == "on":
                ons += 1
                self.assertTrue(
                    started, msg=f"C24.18: the `on` at {line['at']} follows no Telegram command"
                )
                started = False
        self.assertTrue(ons, msg="C24.18: the switch log copy has no `on`")

        # Each mirror the record links to is a comment of the copies.
        urls = {c["url"] for issue in issues for c in issue["comments"]}
        links = re.findall(
            r"https://github\.com/Yusuprozimemet/bearing/issues/\d+#issuecomment-\d+", record
        )
        self.assertTrue(links, msg="C24.18: the record links to no mirror")
        for link in links:
            self.assertIn(link, urls, msg=f"C24.18: the record links to {link}, not in the copies")

        # The record says what was done at the PC and why, and names every switch the switch log
        # holds that Telegram cannot send (`clear` stays at the PC).
        self.assertIn(
            PC, record, msg="C24.18: the record has no section on what was done at the PC"
        )
        section = record.split(PC, 1)[1].split("\n## ", 1)[0]
        bullets = [b for b in section.splitlines() if b.startswith("- ")]
        self.assertTrue(bullets, msg="C24.18: the record's PC section lists nothing")
        for line in switches:
            if line.get("event") == "clear":
                self.assertIn(
                    "`run-steps.py clear`",
                    section,
                    msg=f"C24.18: the `clear` at {line['at']} is not in the record's PC section",
                )


if __name__ == "__main__":
    unittest.main()
