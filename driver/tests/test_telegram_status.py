"""The maintainer's /status and other text to the bot (Day 23, C23.14, C23.15) and the switches table
of plan.md (C23.18). A /status read at a session's poll is answered with the lines `status` prints,
mirrored on the run's issue as `answered`, and the session goes on; any other text from the
maintainer's chat gets one fixed line naming the commands, and a /stop sent before the run started
is answered that it was dropped, one from another chat nothing (Day 24, C24.4). The table's "Mode:
on" names /on, which run-steps.py listen answers (C24.17). The --once harness is that of
tests/test_once_stop.py, and the bot's helpers those of tests/test_telegram_stop.py, borrowed, not
inherited. No compared value holds a path or a pid."""

import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_telegram_stop as telegram_stop
from driver.tests.fake_telegram import FakeTelegram, update
from driver.tests.test_dry_run import drift_of
from driver.tests.test_github import read_bodies
from driver.tests.test_on import OnCase
from driver.tests.test_once import DASHED
from driver.tests.test_once_halt import kill_left_over
from driver.tests.test_once_park_issues import build as once_build
from driver.tests.test_telegram_stop import (
    CHAT,
    bot_file,
    gets,
    halt_reason,
    issue_bodies,
    name_bot,
    run_issue,
    sent,
)

OTHER_TEXT = "this driver takes /status, /stop, /note, /merge and /on"
DROPPED = "dropped: sent before this run started"
# Run by the fake claude inside a session: it lasts until the test writes `go` beside it, at most
# 60 s, and then ends as the step's session does, opening the step's pull request (no park).
WAITS_FOR_GO = """import time
deadline = time.monotonic() + 60
while not (folder / "go").exists() and time.monotonic() < deadline:
    time.sleep(0.05)
"""


def answered(date):
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(date))
    return f"Telegram `/status` from the maintainer, sent {stamp}: answered"


def starting(lines, prefix):
    return [line for line in lines if line.startswith(prefix)]


class TelegramStatusTest(OnCase, unittest.TestCase):
    serve = telegram_stop.TelegramStopTest.serve
    gate = telegram_stop.TelegramStopTest.gate
    date = telegram_stop.TelegramStopTest.date
    popen = telegram_stop.TelegramStopTest.popen
    ended = telegram_stop.TelegramStopTest.ended

    def setUp(self):
        # The lock's started, kept when a gate first opens: the lock is gone once the run ends.
        self.started = None

    def session(self, folder, fake, answers):
        # The --once run, its session held until the fake server got `answers` sendMessage requests
        # (at most 30 s), then let go; returns the driver's exit code.
        (folder / "state").mkdir(exist_ok=True)
        (folder / "state" / "quiet").write_bytes(b"")
        driver = self.popen([*self.flags, "--poll", "0.05"])
        self.addCleanup(kill_left_over, folder / "claude")
        deadline = time.monotonic() + 30
        while len(sent(fake)) < answers and time.monotonic() < deadline:
            time.sleep(0.05)
        (folder / "claude" / "go").write_bytes(b"")
        self.ended(driver, 60)
        return driver.returncode

    def test_status_answered_during_a_session(self):
        # C23.14: two /status in one read, the second getUpdates on.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        self.flags = once_build(folder, drift=drift_of(DASHED), do=WAITS_FOR_GO)
        fake = self.serve(
            folder,
            folder / "state",
            folder / "driver.json",
            [(10, "/status"), (11, "/status")],
            test=lambda: gets(fake) >= 2,
        )
        code = self.session(folder, fake, 2)
        texts = [body["text"] for body in sent(fake)]
        self.assertEqual(len(texts), 2)
        answers = [text.split("\n") for text in texts]
        self.assertEqual(
            [
                (
                    any(
                        line.startswith("in progress: ") and " (session " in line for line in lines
                    ),
                    any(line.startswith("mode: on (pid ") for line in lines),
                )
                for lines in answers
            ],
            [(True, True), (True, True)],
        )
        number = run_issue(folder)
        self.assertEqual(issue_bodies(folder, number).count(answered(self.date())), 2)
        self.assertEqual((code, halt_reason(folder / "state")), (0, None))
        flags = dict(zip(self.flags[::2], self.flags[1::2]))
        done = subprocess.run(
            [
                sys.executable,
                str(self.copy / "run-steps.py"),
                "status",
                "--config",
                flags["--config"],
                "--state",
                flags["--state"],
                "--gh",
                flags["--gh"],
            ],
            capture_output=True,
            check=False,
            timeout=60,
        )
        later = done.stdout.decode("utf-8").splitlines()
        prefixes = ("level: ", "halt: ", "open parks: ")
        self.assertEqual(
            [[starting(lines, prefix) for prefix in prefixes] for lines in answers],
            [[starting(later, prefix) for prefix in prefixes]] * 2,
        )
        # `once.finish` closes the run's issue at the step's end, so `status` after the run prints
        # none: the answer's line is compared with the issue the run opened instead.
        self.assertEqual(
            [starting(lines, "run's issue: ") for lines in answers],
            [[f"run's issue: #{number}"]] * 2,
        )

    def test_old_foreign_and_other_text(self):
        # C24.4, replacing C23.15: a /stop sent before the run started is answered that it was
        # dropped, a /stop from another chat gets nothing, and `hello` the commands' line.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        self.flags = once_build(folder, drift=drift_of(DASHED), do=WAITS_FOR_GO)
        fake = FakeTelegram(
            [
                update(10, CHAT, "/stop", {"after_started": -1}),
                update(11, CHAT + 1, "/stop", {"after_started": 1}),
                update(12, CHAT, "hello", {"after_started": 1}),
            ],
            state=str(folder / "state"),
        )
        fake.start()
        self.addCleanup(fake.stop)
        name_bot(folder / "driver.json", bot_file(folder, fake.api))
        self.session(folder, fake, 2)
        # Each answer by a short name, so that a failure line is short and the same on every run.
        names = {DROPPED: "dropped", OTHER_TEXT: "commands"}
        self.assertEqual(
            [(body["chat_id"], names.get(body["text"], "another text")) for body in sent(fake)],
            [(CHAT, "dropped"), (CHAT, "commands")],
        )
        self.assertIsNone(halt_reason(folder / "state"))
        bodies = []
        if (folder / "gh" / "bodies.jsonl").exists():
            bodies = [
                record["body"]
                for record in read_bodies(folder / "gh")
                if record["args"][:2] == ["issue", "comment"]
            ]
        self.assertEqual([body for body in bodies if body.startswith("Telegram ")], [])
        offset = folder / "state" / "telegram-offset"
        self.assertEqual(offset.read_bytes() if offset.exists() else None, b"13")


class PlanSwitchesTest(unittest.TestCase):
    HEADER = "| Switch | From the PC | From the phone | What happens |"

    def test_phone_cells_name_the_commands(self):
        # C23.18: the "From the phone" cells of "Emergency stop" and "Where am I" name the commands.
        text = (ROOT / "plan.md").read_bytes().decode("utf-8")
        lines = [line.strip() for line in text.splitlines()]
        self.assertIn("## The switches", lines)
        section = lines[lines.index("## The switches") + 1 :]
        self.assertIn(self.HEADER, section)
        table = section[section.index(self.HEADER) :]
        rows = []
        for line in table:
            if not line.startswith("|"):
                break
            rows.append([cell.strip() for cell in line.strip("|").split("|")])
        phone = rows[0].index("From the phone")
        cells = {row[0]: row[phone] for row in rows[2:] if len(row) > phone}
        self.assertIn("Emergency stop", cells)
        self.assertIn("Where am I", cells)
        # C24.17: "Mode: on" names /on, which run-steps.py listen answers.
        self.assertIn("Mode: on", cells)
        self.assertEqual(
            (
                "`/stop`" in cells["Emergency stop"],
                "`/status`" in cells["Where am I"],
                "`/on`" in cells["Mode: on"],
            ),
            (True, True, True),
        )


if __name__ == "__main__":
    unittest.main()
