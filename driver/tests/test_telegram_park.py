"""The park's buttons pressed while a run goes (Day 24, C24.5). A running driver reads a press at a
session's poll: `close:<n>` on an open park of the maintainer's closes it with the comment `closed
from Telegram at <stamp>` and is answered `closed #<n>`, `on:<n>` closes it too and is answered that
nothing more starts while a run goes, and a press on an issue that is not an open park closes
nothing. Each answer is sent both as the press's answer and as a message; a refused press answer is
only printed. The parks are added to the fake gh once the run's issue is open, as
tests/test_telegram_stop.py adds its STOP issue. The --once harness and the bot's helpers are those
of tests/test_telegram_status.py and tests/test_telegram_stop.py, borrowed, not inherited; the wait
is this file's own, as the borrowed one drops the driver's stdout. A park with a bot sends its line
and the two buttons for its issue, and a refused send leaves the park as it is (C24.9). No compared
value holds a path or a pid."""

import json
import re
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
from driver.tests.fake_telegram import FakeTelegram, press
from driver.tests.test_dry_run import drift_of
from driver.tests.test_on import OnCase
from driver.tests.test_once import DASHED
from driver.tests.test_once_halt import kill_left_over
from driver.tests.test_once_park_issues import CLOSE, PARKED, created_bodies, parked_issues
from driver.tests.test_once_park_issues import build as once_build
from driver.tests.test_review_loop import same
from driver.tests.test_telegram_stop import (
    CHAT,
    bot_file,
    gh_log,
    halt_reason,
    issue_bodies,
    name_bot,
    run_issue,
    sent,
)

# Two parks of the maintainer's and an open issue of theirs that is not a park.
PARKS = [
    {"number": 41, "title": "park: x", "labels": ["parked"], "state": "open", "author": "me"},
    {"number": 42, "title": "a note", "labels": [], "state": "open", "author": "me"},
    {"number": 43, "title": "park: y", "labels": ["parked"], "state": "open", "author": "me"},
]
ANSWERS = {
    "closed #41": "closed 41",
    "closed #43; a run is going, so nothing more starts": "closed 43, on",
    "#42 is not an open park": "42 no park",
}
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
CLOSED = re.compile(r"closed from Telegram at \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")


def closing(folder, number):
    # How many of the issue's comments are the press's closing comment, and how many in all.
    bodies = issue_bodies(folder, number)
    return sum(CLOSED.fullmatch(body) is not None for body in bodies), len(bodies)


def closes(folder):
    # The numbers of the fake gh's `issue close` calls, in order.
    return [call[2] for call in gh_log(folder) if call[:2] == ["issue", "close"]]


def named(text):
    # The answer by a short name, so that a failure line is short and the same on every run.
    return ANSWERS.get(text, "another text")


def steady(text):
    # A park's text with the session's id as <uuid>, and without the body's lines that differ by run:
    # its session, last commit and stamp.
    drop = ("session: ", "last commit: ", "at: ")
    lines = [UUID.sub("<uuid>", line) for line in text.splitlines()]
    return [line for line in lines if not line.startswith(drop)]


class TelegramParkTest(OnCase, unittest.TestCase):
    gate = telegram_stop.TelegramStopTest.gate
    popen = telegram_stop.TelegramStopTest.popen
    ended = telegram_stop.TelegramStopTest.ended

    def setUp(self):
        # The lock's started, kept when a gate first opens: the lock is gone once the run ends.
        self.started = None

    def parks_added(self, folder):
        # True from the first call at which the run's issue is open, the parks added then, once.
        added = []

        def test():
            if added:
                return True
            if run_issue(folder) is None:
                return False
            path = folder / "gh" / "fake.json"
            spec = json.loads(path.read_bytes())
            spec["issues"].extend(PARKS)
            path.write_bytes(json.dumps(spec).encode("utf-8"))
            added.append(True)
            return True

        return test

    def pressed(self, presses, answers, fail=()):
        # The --once run whose session reads the presses, held until the fake server got `answers`
        # sendMessage requests (at most 30 s); returns the exit code, the driver's stdout lines, the
        # folder and the fake server.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        self.flags = once_build(folder, drift=drift_of(DASHED), do=telegram_status.WAITS_FOR_GO)
        (folder / "state").mkdir(exist_ok=True)
        (folder / "state" / "quiet").write_bytes(b"")
        test = self.parks_added(folder)
        gate = self.gate(fake_of=lambda: fake, test=test)
        fake = FakeTelegram(
            [press(i, CHAT, data) for i, data in presses],
            state=str(folder / "state"),
            gates={i: gate for i, _ in presses},
            fail=fail,
        )
        fake.start()
        self.addCleanup(fake.stop)
        name_bot(folder / "driver.json", bot_file(folder, fake.api))
        driver = self.popen([*self.flags, "--poll", "0.05"])
        self.addCleanup(kill_left_over, folder / "claude")
        deadline = time.monotonic() + 30
        while len(sent(fake)) < answers and time.monotonic() < deadline:
            time.sleep(0.05)
        (folder / "claude" / "go").write_bytes(b"")
        lines = self.ended(driver, 60)
        return driver.returncode, lines, folder, fake

    def press_answers(self, fake):
        with fake.lock:
            return [
                (body["callback_query_id"], body["text"])
                for _, name, _, body in fake.requests
                if name == "answerCallbackQuery"
            ]

    def test_buttons_while_a_run_goes(self):
        # C24.5: close and on on open parks close them; a press on an issue no park closes nothing.
        code, lines, folder, fake = self.pressed(
            [(10, "close:41"), (11, "on:43"), (12, "close:42")], 3
        )
        number = run_issue(folder)
        self.assertIsNotNone(number)
        # The run's issue is closed last, by `once.finish` at the step's end.
        self.assertEqual(closes(folder), ["41", "43", str(number)])
        self.assertEqual([closing(folder, n) for n in (41, 42, 43)], [(1, 1), (0, 0), (1, 1)])
        self.assertEqual(
            [(query, named(text)) for query, text in self.press_answers(fake)],
            [("q10", "closed 41"), ("q11", "closed 43, on"), ("q12", "42 no park")],
        )
        self.assertEqual(
            [named(body["text"]) for body in sent(fake)],
            ["closed 41", "closed 43, on", "42 no park"],
        )
        self.assertEqual((code, halt_reason(folder / "state")), (0, None))

        # A refused press answer: the close and the message are the same, and stdout says so.
        code, lines, folder, fake = self.pressed(
            [(10, "close:41")], 1, fail={"answerCallbackQuery"}
        )
        number = run_issue(folder)
        self.assertIsNotNone(number)
        self.assertEqual(closes(folder), ["41", str(number)])
        self.assertEqual(
            (
                closing(folder, 41),
                len(self.press_answers(fake)),
                [named(body["text"]) for body in sent(fake)],
                any(line.startswith("telegram: no press answer: ") for line in lines),
                code,
                halt_reason(folder / "state"),
            ),
            ((1, 1), 1, ["closed 41"], True, 0, None),
        )

    def parked(self, fail=()):
        # A --once run whose session ends in a park, as test_once_park_issues's "parked" case, with a
        # bot holding no update; returns the exit code, the driver's stdout lines, the folder and the
        # fake server.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        flags = once_build(folder, drift=drift_of(DASHED), result=PARKED)
        (folder / "state").mkdir(exist_ok=True)
        (folder / "state" / "quiet").write_bytes(b"")
        fake = FakeTelegram(fail=fail)
        fake.start()
        self.addCleanup(fake.stop)
        name_bot(folder / "driver.json", bot_file(folder, fake.api))
        driver = self.popen(flags)
        lines = self.ended(driver, 60)
        return driver.returncode, lines, folder, fake

    def test_park_sends_its_buttons(self):
        # C24.9: the park's issue gets one message with its line and its two buttons.
        code, lines, folder, fake = self.parked()
        parks = parked_issues(folder)
        self.assertEqual(len(parks), 1)
        n, line = parks[0]["number"], parks[0]["title"]
        buttons = {
            "inline_keyboard": [
                [
                    {"text": "close", "callback_data": f"close:{n}"},
                    {"text": "close and on", "callback_data": f"on:{n}"},
                ]
            ]
        }
        same(
            self,
            [
                (b["text"].startswith(line), b["text"].endswith(f"\n#{n}"), b.get("reply_markup"))
                for b in sent(fake)
            ],
            [(True, True, buttons)],
        )

        # A refused send: the park's issue, its body and its line are as with a sent one.
        code_2, lines_2, folder_2, _ = self.parked(fail={"sendMessage"})
        bodies = [steady(body) for body in created_bodies(folder) if CLOSE in body]
        same(
            self,
            {
                "parks": [
                    (steady(i["title"]), i["state"], i["labels"]) for i in parked_issues(folder_2)
                ],
                "bodies": [steady(body) for body in created_bodies(folder_2) if CLOSE in body],
                "park line": [steady(x) for x in lines_2 if x.startswith("park:")],
                "code": code_2,
                "no park message": any(
                    x.startswith("telegram: no park message: ") for x in lines_2
                ),
            },
            {
                "parks": [(steady(line), "open", ["parked"])],
                "bodies": bodies,
                "park line": [steady(x) for x in lines if x.startswith("park:")],
                "code": code,
                "no park message": True,
            },
        )


if __name__ == "__main__":
    unittest.main()
