"""Day 23, C23.6-C23.8: the bot's client, driver/telegram.py, against the fake server of
fake_telegram.py. read keeps this chat's commands from the run's start on and acknowledges every
update it read; a failed read returns a reason, writes no offset and raises nothing; answer sends
one message, cut to Telegram's limit. The module is imported in each test's body, so a missing one
fails each test alone. Every check compares short fixed values, and no reason may hold the token."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_telegram import FakeTelegram, update

TOKEN = "123456:SECRET-TOKEN-TEXT"
CHAT = 1234567
OTHER = 7654321
# A fixed Unix second: the run's start as the reads are given it.
SINCE = 1765000000


def conf(fake):
    return {"token": TOKEN, "chat_id": CHAT, "api": fake.api}


def caught(call, *args):
    # The call's result, or ("raised", the name of what it raised): a raise fails an assertion, not
    # the test, and is never mistaken for a reason, which is a string.
    try:
        return call(*args)
    except Exception as error:  # noqa: BLE001 - any raise is the failure the test reports
        return ("raised", type(error).__name__)


def has_token(reason):
    return isinstance(reason, str) and TOKEN in reason


class TelegramCase(unittest.TestCase):
    def fake(self, **kwargs):
        fake = FakeTelegram(**kwargs).start()
        self.addCleanup(fake.stop)
        return fake

    def state(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        return tmp.name


class TelegramReadTest(TelegramCase):
    def test_read_keeps_the_chats_commands(self):
        import driver.telegram

        updates = [
            update(10, OTHER, "/stop", SINCE),
            update(11, CHAT, "/status", SINCE - 1),
            update(12, CHAT, "/stop@AgenticDriver_bot", SINCE),
            update(13, CHAT, "/status", SINCE + 5),
        ]
        fake = self.fake(updates=updates)
        state = self.state()
        offset = Path(state) / "telegram-offset"
        first = caught(driver.telegram.read, state, conf(fake), SINCE)
        self.assertEqual(first, ([("/stop", SINCE), ("/status", SINCE + 5)], None))
        self.assertEqual(len(fake.requests), 1)
        self.assertEqual(
            ("offset" in fake.requests[0][2], offset.exists() and offset.read_bytes()),
            (False, b"14"),
        )
        second = caught(driver.telegram.read, state, conf(fake), SINCE)
        self.assertEqual(second, ([], None))
        self.assertEqual(len(fake.requests), 2)
        self.assertIn("offset", fake.requests[1][2])
        self.assertEqual(fake.requests[1][2]["offset"], "14")

    def test_failed_read_returns_a_reason(self):
        import driver.telegram

        modes = ["refused", ("status", 401), "not_json", "not_ok", "late"]
        for mode in modes:
            fake = self.fake(updates=[update(20, CHAT, "/stop", SINCE)], mode=mode, late=2.0)
            state = self.state()
            offset = Path(state) / "telegram-offset"
            offset.write_bytes(b"7")
            with mock.patch.object(driver.telegram, "BOUND_SECONDS", 0.5):
                result = caught(driver.telegram.read, state, conf(fake), SINCE)
            commands, reason = result if isinstance(result, tuple) else (result, None)
            found = (mode, commands, bool(reason), has_token(reason), offset.read_bytes())
            self.assertEqual(found, (mode, [], True, False, b"7"))


class TelegramAnswerTest(TelegramCase):
    def test_answer_sends_one_message(self):
        import driver.telegram

        fake = self.fake()
        self.assertIsNone(caught(driver.telegram.answer, conf(fake), "hello"))
        self.assertEqual(len(fake.requests), 1)
        method, name, _query, body = fake.requests[0]
        self.assertEqual(
            (method, name, body), ("POST", "sendMessage", {"chat_id": CHAT, "text": "hello"})
        )
        self.assertIsNone(caught(driver.telegram.answer, conf(fake), "x" * 5000))
        self.assertEqual(len(fake.requests), 2)
        body = fake.requests[1][3]
        self.assertIsInstance(body, dict)
        self.assertIn("text", body)
        self.assertEqual((len(body["text"]), body["text"][-1]), (4096, "…"))
        for mode in [("status", 401), "refused"]:
            failing = self.fake(mode=mode)
            reason = caught(driver.telegram.answer, conf(failing), "hello")
            self.assertEqual(
                (mode, isinstance(reason, str) and reason != "", has_token(reason)),
                (mode, True, False),
            )


if __name__ == "__main__":
    unittest.main()
