"""The bot's token stays out of everything the driver writes or prints (Day 23, C23.17): after a run
in which a /status was answered and then a /stop halted it, no file under the state folder, no fake
gh call or comment body, no fake docker call and no printed line holds the token. The boxed
in-process harness is that of tests/test_box_kill.py, and the bot's helpers those of
tests/test_telegram_stop.py, borrowed, not inherited. The token is in the fake server's request
paths, which are not checked: they are the Bot API's, not the driver's."""

import json
import os
import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_box_preflight as preflight
from driver.tests import test_box_session as box_session
from driver.tests import test_telegram_stop as telegram_stop
from driver.tests.fake_telegram import FakeTelegram, update
from driver.tests.test_on import OnCase
from driver.tests.test_telegram_stop import (
    CHAT,
    HALTED,
    gets,
    halt_reason,
    name_bot,
    sent,
)

# A string nowhere else in the repository, so that finding it anywhere is the token leaking.
TOKEN = "123:never-shown-7f3a"


def holding(folder, label):
    # The files under folder whose bytes hold the token, each named by label and its relative path.
    found = []
    for path in sorted(Path(folder).rglob("*")):
        if path.is_file() and TOKEN in path.read_bytes().decode("utf-8", errors="replace"):
            found.append(f"{label}/{path.relative_to(folder).as_posix()}")
    return found


class TelegramSecretTest(OnCase, unittest.TestCase):
    run_steps = preflight.BoxPreflightTest.run_steps
    box = box_session.BoxSessionTest.box
    hidden = box_session.BoxSessionTest.hidden
    gate = telegram_stop.TelegramStopTest.gate

    def setUp(self):
        # The lock's started, kept when a gate first opens: the lock is gone once the run ends.
        self.started = None

    def test_token_in_no_file_call_or_line(self):
        U = box_session.U
        self.box(
            "secret",
            run=[{"tail": ["--session-id", U], "until_kill": f"driver-{U}", "code": 137}],
        )
        # On main the /status is never answered, so the /stop is never handed out and the bound
        # ends the run: 0.3 minutes, not 5.
        self.flags = [*self.flags, "--session-minutes", "0.3", "--poll", "0.05"]
        fake = FakeTelegram(
            [
                update(10, CHAT, "/status", {"after_started": 1}),
                update(11, CHAT, "/stop", {"after_started": 1}),
            ],
            state=str(self.state),
            gates={
                10: self.gate(fake_of=lambda: fake, test=lambda: gets(fake) >= 2),
                11: self.gate(fake_of=lambda: fake, test=lambda: len(sent(fake)) >= 1),
            },
        )
        fake.start()
        self.addCleanup(fake.stop)
        bot = self.folder / "bot.json"
        body = {"token": TOKEN, "chat_id": CHAT, "api": fake.api}
        bot.write_bytes(json.dumps(body).encode("utf-8"))
        name_bot(self.folder / "driver.json", bot)
        # On POSIX the stop kills --once's own group, which here is the test runner: not killed.
        with (
            mock.patch("uuid.uuid4", return_value=uuid.UUID(U)),
            mock.patch.object(os, "killpg", create=True),
        ):
            _, out, err = self.run_steps("--once")
        texts = [body["text"] for body in sent(fake)]
        self.assertEqual(len(texts), 2)
        first = texts[0].split("\n")
        self.assertEqual(
            (
                first[0].startswith("mode: on (pid ")
                or any(line.startswith("in progress: ") for line in first),
                texts[1],
                halt_reason(self.state),
            ),
            (True, HALTED, "Telegram /stop"),
        )
        places = [
            *holding(self.state, "state"),
            *holding(self.folder / "gh", "gh"),
            *holding(self.folder / "docker", "docker"),
        ]
        if TOKEN in out:
            places.append("stdout")
        if TOKEN in err:
            places.append("stderr")
        self.assertEqual(places, [], "the token is in these places")


if __name__ == "__main__":
    unittest.main()
