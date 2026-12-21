"""The switch log holds every command from the phone (Day 25, C25.14): a running driver writes one
`telegram` line for each command and each press it answers, a dropped one and the /stop included, the
/stop's after its `halt` line; a /note's text is never in it, and another chat's command not at all.
The --once harness is that of tests/test_stop_leaves.py: the fake server is built here, its updates
handed out only once the session runs. No compared value holds a path, a pid or a session's id."""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_telegram_stop as telegram_stop
from driver.tests.fake_telegram import FakeTelegram, press, update
from driver.tests.test_dry_run import drift_of
from driver.tests.test_on import OnCase
from driver.tests.test_once import DASHED
from driver.tests.test_once_halt import SESSION, kill_left_over
from driver.tests.test_once_park_issues import build
from driver.tests.test_review_loop import same
from driver.tests.test_telegram_stop import CHAT, bot_file, name_bot, sent

DROPPED = "dropped: sent before this run started"
HALTED = "halted: Telegram /stop"
# Each command's answer's first line, the run's issue and the park's number as #N, a /status's
# first line (the mode, which the run decides) as <status>.
OUTCOMES = [
    DROPPED,
    "<status>",
    "<status>",
    "noted on #N",
    "quiet: no progress messages until /watch; parks and halts still come",
    "watch: progress messages are on",
    "a run is going: #N",
    "this driver takes /status, /stop, /note, /merge and /on",
    "no pull request waits for your merge",
    "#N is not an open park",
    HALTED,
]


def outcome(record, firsts):
    # The outcome as OUTCOMES writes it; a /status's is <status> only when the bot sent that line.
    text = str(record.get("outcome"))
    if record.get("command") == "/status" and text.startswith("mode: ") and text in firsts:
        return "<status>"
    return re.sub(r"#[0-9]+", "#N", text)


class SwitchLogPhoneTest(OnCase, unittest.TestCase):
    popen = telegram_stop.TelegramStopTest.popen
    ended = telegram_stop.TelegramStopTest.ended

    def test_every_command_during_a_run(self):
        # C25.14: eleven telegram lines, in the order sent, the halt line just before the last.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        flags = build(folder, drift=drift_of(DASHED), do=SESSION)
        state = folder / "state"
        state.mkdir(exist_ok=True)
        (state / "quiet").write_bytes(b"")
        pids = folder / "claude" / "pids"
        later = {"after_started": 1}
        updates = [
            update(10, CHAT, "/stop", {"after_started": -1}),
            update(11, CHAT, "/status", later),
            update(12, CHAT, "/status all", later),
            update(13, CHAT, "/note x y", later),
            update(14, CHAT, "/quiet", later),
            update(15, CHAT, "/watch", later),
            update(16, CHAT, "/on", later),
            update(17, CHAT, "hello", later),
            update(18, CHAT, "/merge", later),
            press(19, CHAT, "close:7"),
            update(20, CHAT + 1, "/status", later),
            update(21, CHAT, "/stop", later),
        ]
        # Every update is handed out only once the session runs: a read before it is the one before
        # the session, with no run's issue, and its /stop would halt there.
        fake = FakeTelegram(
            updates,
            state=str(state),
            gates={u["update_id"]: pids.exists for u in updates},
        )
        fake.start()
        self.addCleanup(fake.stop)
        name_bot(folder / "driver.json", bot_file(folder, fake.api))
        driver = self.popen([*flags, "--poll", "0.5"])
        self.addCleanup(kill_left_over, folder / "claude")
        self.ended(driver, 60)
        path = state / "switches.jsonl"
        raw = path.read_bytes() if path.exists() else b""
        lines = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
        pairs = [
            (r.get("event"), r.get("command") if r.get("event") == "telegram" else r.get("why"))
            for r in lines
        ]
        logged = [r for r in lines if r.get("event") == "telegram"]
        firsts = {body["text"].split("\n")[0] for body in sent(fake)}
        same(
            self,
            {
                "lines": pairs,
                "stamped": all(isinstance(r.get("at"), str) for r in logged),
                "outcomes": [outcome(r, firsts) for r in logged],
                "note's text": b"x y" in raw,
            },
            {
                "lines": [
                    ("telegram", "/stop"),
                    ("telegram", "/status"),
                    ("telegram", "/status"),
                    ("telegram", "/note"),
                    ("telegram", "/quiet"),
                    ("telegram", "/watch"),
                    ("telegram", "/on"),
                    ("telegram", "hello"),
                    ("telegram", "/merge"),
                    ("telegram", "close:7"),
                    ("halt", "Telegram /stop"),
                    ("telegram", "/stop"),
                ],
                "stamped": True,
                "outcomes": OUTCOMES,
                "note's text": False,
            },
        )


if __name__ == "__main__":
    unittest.main()
