"""A start from the phone, its limits gone (specs/changes/phone-start-limits.md): `on --telegram-on`
takes every command it reads as its own, so a /stop dated before the lock halts the run, while `on`
started at the PC still drops it; and the listener's first answered read is the queue, so an
`on:<n>` press waiting there from before the listener started is acknowledged and ignored. The
harnesses are tests/test_on.py's and tests/test_listen.py's, borrowed, not inherited, so that their
tests do not run twice; the listener's start_on is patched to return a constant pid. No compared
value holds a path or a pid."""

import importlib
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import lock, telegram
from driver.tests import test_listen as listen_case
from driver.tests.fake_telegram import FakeTelegram, press, update
from driver.tests.test_before_start import FIRST_ANSWER
from driver.tests.test_on import OnCase
from driver.tests.test_review_loop import same
from driver.tests.test_telegram_steer import named
from driver.tests.test_telegram_stop import (
    CHAT,
    NOTHING_MORE,
    bot_file,
    gets,
    gh_log,
    halt_reason,
    name_bot,
    sent,
)

FUTURE = listen_case.FUTURE
PAST = listen_case.PAST
DROPPED = "dropped: sent before this run started"


class PhoneStartTest(OnCase, unittest.TestCase):
    case = listen_case.ListenTest.case
    listen = listen_case.ListenTest.listen
    log = listen_case.ListenTest.log
    telegram_lines = listen_case.ListenTest.telegram_lines
    driver_lock = listen_case.ListenTest.driver_lock
    started_on = listen_case.ListenTest.started_on

    def setUp(self):
        # Each call of the patched start_on: (argv, log).
        self.starts = []

    def stop_case(self, name):
        # One step, notifications off, and a /stop dated one second before the lock's started.
        self.build(name, steps=1)
        (self.state / "quiet").write_bytes(b"")
        fake = FakeTelegram(
            [update(10, CHAT, "/stop", {"after_started": -1})], state=str(self.state)
        )
        fake.start()
        self.addCleanup(fake.stop)
        name_bot(self.folder / "driver.json", bot_file(self.folder, fake.api))
        return fake

    def test_a_stop_before_the_lock_halts_a_phone_start(self):
        # S-phone-start-limits.1: an /on's date before the /stop's, and a press's after it.
        found, expected = {}, {}
        for name, date in (("on", PAST), ("press", FUTURE)):
            fake = self.stop_case(f"phone_{name}")
            code, out, _ = self.on("--telegram-on", str(date))
            found[f"{name} halt"] = halt_reason(self.state)
            found[f"{name} sessions"] = len(self.sessions())
            found[f"{name} sent"] = [body["text"] for body in sent(fake)]
            found[f"{name} last"] = out.splitlines()[-1:]
            found[f"{name} code"] = code
            expected[f"{name} halt"] = "Telegram /stop"
            expected[f"{name} sessions"] = 0
            expected[f"{name} sent"] = [FIRST_ANSWER]
            expected[f"{name} last"] = [NOTHING_MORE]
            expected[f"{name} code"] = 1
        same(self, found, expected)

    def test_a_stop_before_the_lock_is_dropped_at_the_pc(self):
        # S-phone-start-limits.2: started at the PC, the same /stop is dropped and the step runs.
        fake = self.stop_case("at_the_pc")
        code, _, _ = self.on()
        same(
            self,
            {
                "pc halt": halt_reason(self.state),
                "pc sessions": len(self.sessions()),
                "pc sent": [body["text"] for body in sent(fake)],
                "pc code": code,
            },
            {"pc halt": None, "pc sessions": 1, "pc sent": [DROPPED], "pc code": 0},
        )

    def names(self):
        # Each answer of the listener by a short name: the started one holds a pid and a path.
        started = f"on: started (pid {listen_case.PID}); its output in {self.log()}"
        return {f"closed #43; {started}": "closed 43, on", "closed #41": "closed 41"}

    def offset(self):
        path = Path(self.state, telegram.OFFSET)
        return path.read_bytes() if path.exists() else None

    def closes(self):
        return [call[2] for call in gh_log(self.folder) if call[:2] == ["issue", "close"]]

    def test_a_queued_on_press_is_ignored(self):
        # S-phone-start-limits.3: a press waiting before the listener's start, in its first read.
        listen = importlib.import_module("driver.listen")
        found = {}
        fake = self.case("queued", [press(1, CHAT, "on:43")], issues=listen_case.PARKS)
        self.args.poll = 30
        self.listen(listen, turns=1)
        with fake.lock:
            requests = list(fake.requests)
        reads = [query for _, name, query, _ in requests if name == "getUpdates"]
        found["queued starts"] = len(self.starts)
        found["queued closes"] = self.closes()
        found["queued sent"] = named([body["text"] for body in sent(fake)], self.names())
        found["queued answered"] = any(name == "answerCallbackQuery" for _, name, _, _ in requests)
        found["queued log"] = self.telegram_lines()
        found["queued offset"] = self.offset()
        found["queued timeout"] = reads[0].get("timeout") if reads else "no read"

        # The first read fails: the second one, which serves the press, is still the queue.
        self.starts = []
        fake = self.case("failed_first", [press(1, CHAT, "on:43")], issues=listen_case.PARKS)
        real = telegram.read_each
        calls = []

        def read_each(*args, **kwargs):
            calls.append(True)
            if len(calls) == 1:
                return [], "telegram: down"
            return real(*args, **kwargs)

        with mock.patch.object(telegram, "read_each", side_effect=read_each):
            self.listen(listen, turns=2)
        found["failed starts"] = len(self.starts)
        found["failed closes"] = self.closes()
        found["failed sent"] = named([body["text"] for body in sent(fake)], self.names())
        found["failed offset"] = self.offset()
        same(
            self,
            found,
            {
                "queued starts": 0,
                "queued closes": [],
                "queued sent": [],
                "queued answered": False,
                "queued log": [],
                "queued offset": b"2",
                "queued timeout": "0",
                "failed starts": 0,
                "failed closes": [],
                "failed sent": [],
                "failed offset": b"2",
            },
        )

    def test_what_the_first_read_still_does(self):
        # S-phone-start-limits.4: a later read, a close press and a dated /on, a driver seen.
        listen = importlib.import_module("driver.listen")
        found = {}
        # The case's fake server, for a gate that counts its reads.
        holder = {}

        def run(name, updates, turns, gates=None, before=None):
            self.starts = []
            holder["fake"] = self.case(
                name.replace(" ", "_"), updates, gates=gates, issues=listen_case.PARKS
            )
            if before is not None:
                before()
            self.listen(listen, turns=turns)
            found[f"{name} closes"] = self.closes()
            found[f"{name} starts"] = len(self.starts)

        run(
            "second read",
            [press(1, CHAT, "on:43")],
            2,
            gates={1: lambda: gets(holder["fake"]) > 1},
        )
        run("first read", [press(1, CHAT, "close:41"), update(2, CHAT, "/on", FUTURE)], 1)

        real = lock.lives
        seen = []

        def lives(pid, started):
            # The driver's lock seen live once, then gone: the next turn reads.
            answer = real(pid, started)
            if answer and pid == os.getpid() and not seen:
                seen.append(True)
                os.remove(Path(self.state, "lock"))
            return answer

        with mock.patch.object(lock, "lives", side_effect=lives):
            run("after a driver", [press(1, CHAT, "on:43")], 2, before=self.driver_lock)

        # The reads after the queue keep the long poll.
        fake = self.case("long_poll")
        self.args.poll = 30
        self.listen(listen, turns=2)
        with fake.lock:
            reads = [query for _, name, query, _ in fake.requests if name == "getUpdates"]
        found["long poll timeouts"] = [query.get("timeout") for query in reads][1:]
        same(
            self,
            found,
            {
                "second read closes": ["43"],
                "second read starts": 1,
                "first read closes": ["41"],
                "first read starts": 1,
                "after a driver closes": ["43"],
                "after a driver starts": 1,
                "long poll timeouts": ["25"],
            },
        )


if __name__ == "__main__":
    unittest.main()
