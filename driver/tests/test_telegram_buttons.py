"""Day 24, C24.1-C24.2: the bot's client reads a button's press and sends buttons, against the fake
server of fake_telegram.py. test_read_all: read_all keeps this chat's commands with the text after
their word and this chat's presses of close or on, writes the offset past every update, keeps
nothing and writes no offset when `unless` is true once the answer has come, keeps a command of any
date with since None, and bounds a long poll by its timeout plus BOUND_SECONDS; read keeps its
(word, date) pairs. test_ask_and_pressed: ask sends a message with the two buttons for an issue,
pressed answers a press, and both return a reason, without the token, when the server is gone. The
module is imported in each test's body and every call is given the function itself, so a missing
function fails as the AttributeError it is, not as an import failure."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_telegram import FakeTelegram, press, update

TOKEN = "123456:SECRET-TOKEN-TEXT"
CHAT = 1234567
OTHER = 7654321
# A fixed Unix second: the run's start as the reads are given it.
SINCE = 1765000000


def conf(fake):
    return {"token": TOKEN, "chat_id": CHAT, "api": fake.api}


def caught(call, *args, **kwargs):
    # The call's result, or ("raised", the name of what it raised): a raise fails an assertion, not
    # the test, and is never mistaken for a reason, which is a string.
    try:
        return call(*args, **kwargs)
    except Exception as error:  # noqa: BLE001 - any raise is the failure the test reports
        return ("raised", type(error).__name__)


def has_token(reason):
    return isinstance(reason, str) and TOKEN in reason


class TelegramButtonsTest(unittest.TestCase):
    def fake(self, **kwargs):
        fake = FakeTelegram(**kwargs).start()
        self.addCleanup(fake.stop)
        return fake

    def state(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def updates_asked(self, fake):
        return [r for r in fake.requests if r[1] == "getUpdates"]

    def test_read_all(self):
        import driver.telegram

        fake = self.fake(
            updates=[
                update(1, CHAT, "/note hello world", SINCE + 5),
                press(2, CHAT, "close:7"),
                press(3, CHAT, "close:8", from_id=OTHER),
                press(4, CHAT, "drop:9"),
                press(5, CHAT, "on:3"),
                # The right person in another chat, and an issue number that is no number.
                press(6, OTHER, "close:6", from_id=CHAT),
                press(7, CHAT, "close:0"),
            ]
        )

        # a. A command with its rest, this chat's two presses, the other four dropped, all acknowledged.
        state = self.state()
        got = caught(driver.telegram.read_all, str(state), conf(fake), SINCE)
        # Each part on its own, so a failure's report is short enough that unittest cuts nothing.
        self.assertEqual(len(got), 3)
        commands, buttons, reason = got
        self.assertEqual(buttons, [("close", 7, "q2"), ("on", 3, "q5")])
        self.assertEqual(commands, [("/note", SINCE + 5, "hello world")])
        self.assertIsNone(reason)
        offset = state / "telegram-offset"
        self.assertTrue(offset.exists())
        self.assertEqual(offset.read_bytes(), b"8")

        # b. unless, true once the answer has come: nothing kept and the offset left as it was.
        state = self.state()
        offset = state / "telegram-offset"
        offset.write_bytes(b"1")
        before = len(self.updates_asked(fake))
        got = caught(driver.telegram.read_all, str(state), conf(fake), SINCE, unless=lambda: True)
        self.assertEqual(len(got), 3)
        self.assertEqual(got[1], [])
        self.assertEqual(got[0], [])
        self.assertIsNone(got[2])
        self.assertEqual(offset.read_bytes(), b"1")
        self.assertEqual((before, len(self.updates_asked(fake))), (1, 2))

        # c. read keeps its (word, date) pairs.
        state = self.state()
        got = caught(driver.telegram.read, str(state), conf(fake), SINCE)
        self.assertEqual(got, ([("/note", SINCE + 5)], None))
        # With no run start, read asks nothing and keeps nothing: a command from before the run
        # is never kept (D24.38).
        before = len(self.updates_asked(fake))
        got = caught(driver.telegram.read, str(self.state()), conf(fake), None)
        self.assertEqual(len(got), 2)
        self.assertEqual(got[0], [])
        self.assertIsInstance(got[1], str)
        self.assertEqual(len(self.updates_asked(fake)), before)

        # d. since None keeps a command from before the run; since drops it.
        old = self.fake(updates=[update(1, CHAT, "/note old", SINCE - 1)])
        got = caught(driver.telegram.read_all, str(self.state()), conf(old), SINCE)
        self.assertEqual(got, ([], [], None))
        got = caught(driver.telegram.read_all, str(self.state()), conf(old), None)
        self.assertEqual(got, ([("/note", SINCE - 1, "old")], [], None))

        # e. A long poll answered after 12 s, past BOUND_SECONDS but within timeout plus it.
        late = self.fake(updates=[update(1, CHAT, "/status", SINCE + 1)], mode="late", late=12)
        got = caught(driver.telegram.read_all, str(self.state()), conf(late), SINCE, timeout=25)
        self.assertEqual(got, ([("/status", SINCE + 1, "")], [], None))
        asked = self.updates_asked(late)
        self.assertEqual(len(asked), 1)
        self.assertIn("timeout", asked[0][2])
        self.assertEqual(asked[0][2]["timeout"], "25")

    def test_ask_and_pressed(self):
        import driver.telegram

        fake = self.fake()

        # a. ask sends the message with the two buttons for the issue.
        got = caught(driver.telegram.ask, conf(fake), "park: x\n#7", 7)
        self.assertIsNone(got)
        self.assertEqual(len(fake.requests), 1)
        method, name, _, body = fake.requests[0]
        keyboard = [
            [
                {"text": "close", "callback_data": "close:7"},
                {"text": "close and on", "callback_data": "on:7"},
            ]
        ]
        expected = {
            "chat_id": CHAT,
            "text": "park: x\n#7",
            "reply_markup": {"inline_keyboard": keyboard},
        }
        self.assertEqual((method, name), ("POST", "sendMessage"))
        self.assertEqual(sorted(body), ["chat_id", "reply_markup", "text"])
        self.assertEqual(body, expected)

        # b. pressed answers the press by its id.
        got = caught(driver.telegram.pressed, conf(fake), "q1", "closed #7")
        self.assertIsNone(got)
        self.assertEqual(len(fake.requests), 2)
        method, name, _, body = fake.requests[1]
        self.assertEqual(
            (method, name, body),
            ("POST", "answerCallbackQuery", {"callback_query_id": "q1", "text": "closed #7"}),
        )

        # c. A server that is gone: a reason from each, never the token.
        gone = self.fake(mode="refused")
        for call, args in (
            (driver.telegram.ask, (conf(gone), "park: x\n#7", 7)),
            (driver.telegram.pressed, (conf(gone), "q1", "closed #7")),
        ):
            got = caught(call, *args)
            self.assertIsInstance(got, str)
            self.assertFalse(has_token(got))


if __name__ == "__main__":
    unittest.main()
