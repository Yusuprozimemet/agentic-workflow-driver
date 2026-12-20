"""The usage limit's wait (C25.8): once.wait_limit, given the project and the run's issue, reads the bot
and the STOP issues at each poll, as the other long waits do, and ends the wait with a halt that names
the session. The harness is tests/test_wait.py's, borrowed, not inherited, with the fake server of
tests/fake_telegram.py. The halt lines compared hold the session's uuid; `same` prints only which
values differ, so a failure's text does not change from run to run."""

import json
import sys
import time
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_wait as wait
from driver.tests.fake_telegram import FakeTelegram, update
from driver.tests.test_once_stop import STOP_ISSUE
from driver.tests.test_review_loop import same
from driver.tests.test_telegram_stop import CHAT, HALTED, halt_reason, issue_bodies, mirror, sent


class LimitWaitTest(unittest.TestCase):
    # Borrowed, not inherited: a subclass would run every test of WaitTest again.
    wait_build = wait.WaitTest.build

    def setUp(self):
        self.wait_build([wait.PENDING])
        self.now = int(time.time())
        self.args.poll = 0.2
        self.args.started = self.now
        self.session = str(uuid.uuid4())

    def serve(self, updates):
        fake = FakeTelegram(updates).start()
        self.addCleanup(fake.stop)
        self.args.telegram = {"token": "123:secret", "chat_id": CHAT, "api": fake.api}
        return fake

    def wait(self):
        # Imported here: the result, the seconds it took.
        from driver import once

        reset = time.time() + 5
        begun = time.monotonic()
        result = once.wait_limit(self.args, reset, self.session, self.project, 7)
        return result, time.monotonic() - begun

    def halts(self):
        # The switch log's halt lines, each as (names the session, why).
        path = self.folder / "state" / "switches.jsonl"
        if not path.exists():
            return []
        lines = [json.loads(line) for line in path.read_bytes().decode("utf-8").splitlines()]
        return [
            (line.get("session") == self.session, line.get("why"))
            for line in lines
            if line.get("event") == "halt"
        ]

    def test_stop_in_the_wait(self):
        fake = self.serve([update(10, CHAT, "/stop", self.now + 1)])
        result, seconds = self.wait()
        same(
            self,
            (
                result,
                seconds < 2,
                halt_reason(self.folder / "state"),
                self.halts(),
                sent(fake),
                mirror(self.now + 1) in issue_bodies(self.folder, 7),
            ),
            (
                (
                    "halt: Telegram /stop during the wait for the usage limit "
                    f"(session `{self.session}`)"
                ),
                True,
                "Telegram /stop",
                [(True, "Telegram /stop")],
                [{"chat_id": CHAT, "text": HALTED}],
                True,
            ),
        )

    def test_stop_issue_in_the_wait(self):
        fake = self.serve([])
        path = self.folder / "gh" / "fake.json"
        spec = json.loads(path.read_bytes())
        spec["issues"].append(STOP_ISSUE)
        path.write_bytes(json.dumps(spec).encode("utf-8"))
        result, seconds = self.wait()
        same(
            self,
            (
                result,
                seconds < 2,
                halt_reason(self.folder / "state"),
                self.halts(),
                sent(fake),
            ),
            (
                (
                    "halt: the STOP issue #9 is open during the wait for the usage limit "
                    f"(session `{self.session}`)"
                ),
                True,
                "STOP issue #9",
                [(True, "STOP issue #9")],
                [{"chat_id": CHAT, "text": "halted: STOP issue #9"}],
            ),
        )

    def test_no_stop_waits_out(self):
        fake = self.serve([])
        result, seconds = self.wait()
        same(
            self,
            (result, seconds >= 5, halt_reason(self.folder / "state"), sent(fake)),
            (None, True, None, []),
        )


if __name__ == "__main__":
    unittest.main()
