"""The maintainer's /note and /on to a running driver (Day 24, C24.3, C24.4). A `/note <text>` read
at a session's poll is a comment on the run's issue and answered `noted on #<n>`, a bare `/note`
comments nothing and is answered `/note takes a text`; a `/on` while the run goes is answered
`a run is going: #<n>` and mirrored on the run's issue. A press read before a /stop is answered and
one after it is dropped (C24.5, D24.29). The --once harness and the bot's helpers are those of
tests/test_telegram_status.py and tests/test_telegram_stop.py, and the in-process wait that of
tests/test_wait.py, borrowed, not inherited, so that their tests do not run twice. No compared value
holds a path or a pid."""

import importlib
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_telegram_status as telegram_status
from driver.tests import test_telegram_stop as telegram_stop
from driver.tests import test_wait as wait
from driver.tests.fake_telegram import FakeTelegram, press, update
from driver.tests.test_dry_run import drift_of
from driver.tests.test_on import OnCase
from driver.tests.test_once import DASHED
from driver.tests.test_once_park_issues import build as once_build
from driver.tests.test_telegram_stop import (
    CHAT,
    HALTED,
    gets,
    halt_reason,
    issue_bodies,
    run_issue,
    sent,
)


def mirrored(command, date, outcome):
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(date))
    return f"Telegram `{command}` from the maintainer, sent {stamp}: {outcome}"


def named(texts, names):
    # Each answer by a short name, so that a failure line is short and the same on every run.
    return [names.get(text, "another text") for text in texts]


class TelegramSteerTest(OnCase, unittest.TestCase):
    serve = telegram_stop.TelegramStopTest.serve
    gate = telegram_stop.TelegramStopTest.gate
    date = telegram_stop.TelegramStopTest.date
    popen = telegram_stop.TelegramStopTest.popen
    ended = telegram_stop.TelegramStopTest.ended
    session = telegram_status.TelegramStatusTest.session
    wait_build = wait.WaitTest.build
    on_sleep = wait.WaitTest.on_sleep

    def setUp(self):
        # The lock's started, kept when a gate first opens: the lock is gone once the run ends.
        self.started = None

    def steered(self, updates, answers):
        # A --once run whose session reads the updates from its second getUpdates on; returns the
        # exit code, the run's issue, its `Telegram ` comments and the answers' texts.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        self.flags = once_build(folder, drift=drift_of(DASHED), do=telegram_status.WAITS_FOR_GO)
        fake = self.serve(
            folder,
            folder / "state",
            folder / "driver.json",
            updates,
            test=lambda: gets(fake) >= 2,
        )
        code = self.session(folder, fake, answers)
        number = run_issue(folder)
        bodies = [body for body in issue_bodies(folder, number) if body.startswith("Telegram ")]
        return code, folder, number, bodies, [body["text"] for body in sent(fake)]

    def test_note_on_the_runs_issue(self):
        # C24.3: a /note with a text is a comment on the run's issue; a bare /note is refused.
        code, folder, number, bodies, texts = self.steered(
            [(10, "/note hello world"), (11, "/note")], 2
        )
        self.assertIsNotNone(number)
        self.assertIsNotNone(self.date())
        names = {f"noted on #{number}": "noted", "/note takes a text": "no text"}
        self.assertEqual(
            (
                [body == mirrored("/note", self.date(), "hello world") for body in bodies],
                named(texts, names),
                code,
                halt_reason(folder / "state"),
            ),
            ([True], ["noted", "no text"], 0, None),
        )

    def test_on_while_a_run_goes(self):
        # C24.4: a /on while the run goes is answered with the run's issue and mirrored there.
        code, folder, number, bodies, texts = self.steered([(10, "/on")], 1)
        self.assertIsNotNone(number)
        self.assertIsNotNone(self.date())
        names = {f"a run is going: #{number}": "going"}
        self.assertEqual(
            (
                [body == mirrored("/on", self.date(), "a run is going") for body in bodies],
                named(texts, names),
                code,
                halt_reason(folder / "state"),
            ),
            ([True], ["going"], 0, None),
        )

    def test_press_after_stop_dropped(self):
        # C24.5, D24.29: in one read, the press before the /stop is answered, the one after it is
        # dropped unanswered, and the /stop halts. Read by the merge wait's poll, in-process.
        self.loop = importlib.import_module("driver.loop")
        self.wait_build([wait.PENDING])
        now = int(time.time())
        opened = []
        fake = FakeTelegram(
            [
                press(10, CHAT, "close:99"),
                update(11, CHAT, "/stop", now + 1),
                press(12, CHAT, "close:98"),
            ],
            gates={i: lambda: bool(opened) for i in (10, 11, 12)},
        ).start()
        self.addCleanup(fake.stop)
        self.args.telegram = {"token": "123:secret", "chat_id": CHAT, "api": fake.api}
        self.args.started = now
        with self.on_sleep(lambda: opened.append(True)):
            self.loop.wait_pr(self.args, self.project, 12, self.record, self.command)
        with fake.lock:
            presses = [
                (body["callback_query_id"], body["text"])
                for _, name, _, body in fake.requests
                if name == "answerCallbackQuery"
            ]
        self.assertEqual(presses, [("q10", "#99 is not an open park")])
        self.assertEqual([body["text"] for body in sent(fake)], ["#99 is not an open park", HALTED])
        self.assertEqual(halt_reason(self.folder / "state"), "Telegram /stop")


if __name__ == "__main__":
    unittest.main()
