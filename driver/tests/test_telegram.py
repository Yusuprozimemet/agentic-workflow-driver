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

        # Out of update_id order, so a read that does not sort them keeps them in another order.
        updates = [
            update(10, OTHER, "/stop", SINCE),
            update(13, CHAT, "/status", SINCE + 5),
            update(12, CHAT, "/stop@AgenticDriver_bot", SINCE),
            update(11, CHAT, "/status", SINCE - 1),
        ]
        fake = self.fake(updates=updates)
        state = self.state()
        offset = Path(state) / "telegram-offset"
        first = caught(driver.telegram.read, state, conf(fake), SINCE)
        self.assertIsInstance(first, tuple)
        self.assertEqual(len(first), 2)
        commands, reason = first
        # The names and the dates as seconds after since, each short, so a report is never cut.
        self.assertEqual([command for command, _ in commands], ["/stop", "/status"])
        self.assertEqual([date - SINCE for _, date in commands], [0, 5])
        self.assertIsNone(reason)
        self.assertEqual(len(fake.requests), 1)
        query = fake.requests[0][2]
        self.assertEqual(
            ("offset" in query, query.get("timeout"), offset.exists() and offset.read_bytes()),
            (False, "0", b"14"),
        )
        second = caught(driver.telegram.read, state, conf(fake), SINCE)
        self.assertEqual(second, ([], None))
        self.assertEqual(len(fake.requests), 2)
        self.assertIn("offset", fake.requests[1][2])
        self.assertEqual(fake.requests[1][2]["offset"], "14")
        # An update read but not kept, from another chat, is still acknowledged.
        fake.updates.append(update(14, OTHER, "/stop", SINCE + 9))
        third = caught(driver.telegram.read, state, conf(fake), SINCE)
        self.assertEqual((third, offset.read_bytes()), (([], None), b"15"))

    def test_failed_read_returns_a_reason(self):
        import driver.telegram  # noqa: F401 - first, so a missing module is this test's red

        # Each mode and its reason: exact, or a fixed prefix where it holds the OS's error.
        modes = [
            ("refused", "telegram: ", False),
            (("status", 401), "telegram: HTTP 401", True),
            ("not_json", "telegram: the answer is not JSON", True),
            ("not_ok", "telegram: the answer is not ok", True),
            ("late", "telegram: ", False),
        ]
        for mode, expected, exact in modes:
            fake = self.fake(updates=[update(20, CHAT, "/stop", SINCE)], mode=mode, late=2.0)
            found = self.failed_read(conf(fake), expected, exact)
            self.assertEqual((mode, *found), (mode, [], True, False, b"7"))
        # No scheme: urllib's error quotes the whole URL, the token in its path, which is hidden.
        bad = {"token": TOKEN, "chat_id": CHAT, "api": "127.0.0.1-no-scheme"}
        found = self.failed_read(bad, "telegram: ", False)
        self.assertEqual(("no scheme", *found), ("no scheme", [], True, False, b"7"))

    def failed_read(self, bot, expected, exact):
        # (commands, the reason as expected, the token in it, the offset file after the read).
        import driver.telegram

        state = self.state()
        offset = Path(state) / "telegram-offset"
        offset.write_bytes(b"7")
        with mock.patch.object(driver.telegram, "BOUND_SECONDS", 0.5):
            result = caught(driver.telegram.read, state, bot, SINCE)
        commands, reason = result if isinstance(result, tuple) else (result, None)
        good = isinstance(reason, str) and (
            reason == expected if exact else reason.startswith(expected)
        )
        return commands, good, has_token(reason), offset.read_bytes()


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
        # A text of the limit exactly arrives as it was sent.
        self.assertIsNone(caught(driver.telegram.answer, conf(fake), "y" * 4096))
        self.assertEqual(len(fake.requests), 2)
        body = fake.requests[1][3]
        self.assertIsInstance(body, dict)
        self.assertIn("text", body)
        self.assertEqual(body["text"] == "y" * 4096, True)
        self.assertIsNone(caught(driver.telegram.answer, conf(fake), "a" + "x" * 4999))
        self.assertEqual(len(fake.requests), 3)
        body = fake.requests[2][3]
        self.assertIsInstance(body, dict)
        self.assertIn("text", body)
        text = body["text"]
        # The last character as a bool: a report holding "…" reads differently on a cp1252 console.
        self.assertEqual((len(text), text[0], text[-1] == "…"), (4096, "a", True))
        failures = [
            (("status", 401), "telegram: HTTP 401", True),
            ("not_ok", "telegram: the answer is not ok", True),
            ("not_json", "telegram: the answer is not JSON", True),
            ("refused", "telegram: ", False),
        ]
        for mode, expected, exact in failures:
            failing = self.fake(mode=mode)
            found = self.failed_answer(conf(failing), expected, exact)
            self.assertEqual((mode, *found), (mode, True, False))
        bad = {"token": TOKEN, "chat_id": CHAT, "api": "127.0.0.1-no-scheme"}
        found = self.failed_answer(bad, "telegram: ", False)
        self.assertEqual(("no scheme", *found), ("no scheme", True, False))

    def failed_answer(self, bot, expected, exact):
        # (the reason as expected, the token in it); bounded as the reads, so refused takes no 10 s.
        import driver.telegram

        with mock.patch.object(driver.telegram, "BOUND_SECONDS", 0.5):
            reason = caught(driver.telegram.answer, bot, "hello")
        good = isinstance(reason, str) and (
            reason == expected if exact else reason.startswith(expected)
        )
        return good, has_token(reason)


if __name__ == "__main__":
    unittest.main()
