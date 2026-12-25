"""A second /on while the first is still starting starts nothing (specs/changes/second-on.md): in a
later read than the start, an /on or a press of `close and on` is answered `a run is starting`
until the started `on` has ended or the listener has seen the driver's lock live; after either, or
after a start that failed, `on` starts again. The listener's case is tests/test_listen.py's,
borrowed, not inherited, so that its tests do not run twice; its start_on is patched to return the
pid of a real child of this test, so that the listener asks a real process. No compared value holds
a path or a pid."""

import importlib
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import lock
from driver.tests import test_listen as listen_case
from driver.tests.fake_telegram import press, update
from driver.tests.test_on import OnCase
from driver.tests.test_review_loop import same
from driver.tests.test_telegram_steer import named
from driver.tests.test_telegram_stop import CHAT, gets, gh_log, sent

FUTURE = listen_case.FUTURE
STARTING = "a run is starting"


class SecondOnTest(OnCase, unittest.TestCase):
    case = listen_case.ListenTest.case
    listen = listen_case.ListenTest.listen
    log = listen_case.ListenTest.log
    telegram_lines = listen_case.ListenTest.telegram_lines
    driver_lock = listen_case.ListenTest.driver_lock

    def setUp(self):
        # Each call of the patched start_on, the pids it returned, and what its first call does.
        self.starts = []
        self.pids = []
        self.first = self.running

    def started_on(self, argv, log):
        self.starts.append((list(argv), log))
        pid = self.first() if len(self.starts) == 1 else self.running()
        self.pids.append(pid)
        return pid

    def child(self, code):
        # Kept on self: subprocess waits for a dropped Popen when the next one is made.
        proc = subprocess.Popen(
            [sys.executable, "-c", code],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.procs = getattr(self, "procs", []) + [proc]
        return proc

    def running(self):
        proc = self.child("import time; time.sleep(60)")
        self.addCleanup(proc.wait, 20)
        self.addCleanup(proc.kill)
        return proc.pid

    def ended(self):
        # Ended and not waited for: on POSIX a zombie, which still answers kill -0.
        proc = self.child("pass")
        if os.name == "nt":
            proc.wait(timeout=20)
            return proc.pid
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            flags = os.WEXITED | os.WNOWAIT | os.WNOHANG
            if os.waitid(os.P_PID, proc.pid, flags) is not None:
                return proc.pid
            time.sleep(0.02)
        self.fail("the child did not end in 20 s")

    def waited(self):
        proc = self.child("pass")
        proc.wait(timeout=20)
        return proc.pid

    def names(self):
        # Each answer by a short name: one entry for each pid start_on returned.
        names = {STARTING: "starting", "on: not started: OSError": "not started"}
        names[f"closed #43; {STARTING}"] = "closed 43, starting"
        for pid in self.pids:
            started = f"on: started (pid {pid}); its output in {self.log()}"
            names[started] = "started"
            names[f"closed #43; {started}"] = "closed 43, on"
        return names

    def found(self, fake, code):
        names = self.names()
        log = [
            (command, names.get(outcome, "another text"))
            for command, outcome in self.telegram_lines()
        ]
        return {
            "code": code,
            "calls": len(self.starts),
            "answers": named([body["text"] for body in sent(fake)], names),
            "log": log,
        }

    def test_an_on_in_the_next_read_starts_nothing(self):
        # S-second-on.1: the second /on is held back until the first started `on`.
        listen = importlib.import_module("driver.listen")
        fake = self.case(
            "next_read_on",
            [update(1, CHAT, "/on", FUTURE), update(2, CHAT, "/on", FUTURE)],
            gates={2: lambda: self.starts},
        )
        code = self.listen(listen, turns=2)
        same(
            self,
            self.found(fake, code),
            {
                "code": 0,
                "calls": 1,
                "answers": ["started", "starting"],
                "log": [("/on", "started"), ("/on", "starting")],
            },
        )

    def test_a_press_in_the_next_read_starts_nothing(self):
        # S-second-on.2: a press of `close and on` in the next read closes the park, starts nothing.
        listen = importlib.import_module("driver.listen")
        fake = self.case(
            "next_read_press",
            [update(1, CHAT, "/on", FUTURE), press(2, CHAT, "on:43")],
            gates={2: lambda: self.starts},
            issues=listen_case.PARKS,
        )
        code = self.listen(listen, turns=2)
        found = self.found(fake, code)
        found["closes"] = [
            call[2] for call in gh_log(self.folder) if call[:2] == ["issue", "close"]
        ]
        same(
            self,
            found,
            {
                "code": 0,
                "calls": 1,
                "answers": ["started", "closed 43, starting"],
                "log": [("/on", "started"), ("on:43", "closed 43, starting")],
                "closes": ["43"],
            },
        )

    def test_an_on_after_a_press_starts_nothing(self):
        # A start made by a press is remembered too: the /on in the next read starts nothing.
        listen = importlib.import_module("driver.listen")
        fake = self.case(
            "next_read_after_press",
            [press(1, CHAT, "on:43"), update(2, CHAT, "/on", FUTURE)],
            # The press from the second read, as the first is the queue; the /on in the read after.
            gates={1: lambda: gets(fake) > 1, 2: lambda: self.starts},
            issues=listen_case.PARKS,
        )
        code = self.listen(listen, turns=3)
        same(
            self,
            self.found(fake, code),
            {
                "code": 0,
                "calls": 1,
                "answers": ["closed 43, on", "starting"],
                "log": [("on:43", "closed 43, on"), ("/on", "starting")],
            },
        )

    def test_an_on_after_the_start_is_over_starts(self):
        # S-second-on.3: ended, waited for, seen at the lock, or not started: `on` starts again.
        listen = importlib.import_module("driver.listen")
        found = {}

        def run(name, first, updates, turns, gated=True):
            self.starts, self.pids, self.first = [], [], first
            gates = {2: lambda: self.starts} if gated else None
            fake = self.case(name.replace(" ", "_"), updates, gates=gates)
            self.listen(listen, turns=turns)
            answers = named([body["text"] for body in sent(fake)], self.names())
            found[name] = (len(self.starts), answers)

        two = [update(1, CHAT, "/on", FUTURE), update(2, CHAT, "/on", FUTURE)]
        run("ended", self.ended, two, 2)
        run("waited for", self.waited, two, 2)

        def at_the_lock():
            pid = self.running()
            self.driver_lock()
            return pid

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
            run("the lock", at_the_lock, two, 3)

        def refused():
            raise OSError()

        run("not started", refused, two, 1, gated=False)
        same(
            self,
            found,
            {
                "ended": (2, ["started", "started"]),
                "waited for": (2, ["started", "started"]),
                "the lock": (2, ["started", "started"]),
                "not started": (2, ["not started", "started"]),
            },
        )


if __name__ == "__main__":
    unittest.main()
