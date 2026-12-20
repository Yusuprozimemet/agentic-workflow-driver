"""The driver's `still running` message (Day 25, C25.5): after 20 minutes with no message it quotes the
last one, then every 20, in a session and in the waits, and the usage limit's wait is told when it
begins. The `on` harness is tests/test_on.py's and the bot's helpers those of tests/test_notify.py
and tests/test_telegram_stop.py, borrowed, not inherited. The first two tests read notify.still first,
so that each is red alone; the third touches nothing this track adds before its assertion. No
compared value holds a path, a pid or a uuid."""

import calendar
import contextlib
import importlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_telegram import FakeTelegram
from driver.tests.test_merge_wait import view
from driver.tests.test_notify import held
from driver.tests.test_on import GREEN, OnCase
from driver.tests.test_telegram_stop import CHAT, bot_file, name_bot, sent
from driver.tests.test_wait import PENDING

STARTED = "started: Day 01 Track A: C01.1"
OPENED = "opened: #5\nnothing to send yet"
WAITING = "waiting: the usage limit, until 03:10Z"
# Runs run-steps.py with notify.STILL_SECONDS at 1, in the driver's own process: the copy's folder
# first on sys.path, so that `driver` loads from the copy, not from the repository.
STILL_AT_ONE = (
    "import os, runpy, sys; sys.path.insert(0, os.path.dirname(sys.argv[1])); "
    "import driver.notify as n; n.STILL_SECONDS = 1; sys.argv = sys.argv[1:]; "
    "runpy.run_path(sys.argv[0], run_name='__main__')"
)
# The fake claude's session lasts 3 s.
THREE_SECONDS = "import time\ntime.sleep(3)\n"


class StillRunningTest(OnCase, unittest.TestCase):
    def bot(self):
        fake = FakeTelegram().start()
        self.addCleanup(fake.stop)
        return fake

    def scratch(self):
        state = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, state, ignore_errors=True)
        return state

    def test_every_twenty_minutes(self):
        # C25.5: nothing before a text, then 20m and 40m after it, counted again from the next text.
        import driver.notify

        still = driver.notify.still
        notify = driver.notify
        fake = self.bot()
        state = self.scratch()
        args = SimpleNamespace(
            state=state, telegram={"token": "123:secret", "chat_id": CHAT, "api": fake.api}
        )
        clock = [1_000_000.0]
        t = clock[0]
        with (
            mock.patch.object(notify, "time", SimpleNamespace(time=lambda: clock[0])),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            still(args, now=t)
            notify.tell(args, STARTED)
            for at in (1199, 1200, 2399, 2400):
                still(args, now=t + at)
            clock[0] = u = t + 3000
            notify.tell(args, OPENED)
            for at in (1199, 1200):
                still(args, now=u + at)
            Path(state, "quiet").write_bytes(b"")
            still(args, now=u + 5000)
        held(
            self,
            "C25.5",
            {"seconds": notify.STILL_SECONDS, "texts": [body["text"] for body in sent(fake)]},
            {
                "seconds": 1200,
                "texts": [
                    STARTED,
                    f'still running: 20m since "{STARTED}"',
                    f'still running: 40m since "{STARTED}"',
                    OPENED,
                    'still running: 20m since "opened: #5"',
                ],
            },
        )

    def test_in_a_session_and_in_a_wait(self):
        # C25.5: with STILL_SECONDS at 1, a 3 s session sends one and 6 s of pending checks send three or
        # more: the merge and evidence waits send at most one each, so wait_pr's own are counted.
        import driver.notify

        still = driver.notify.still  # noqa: F841 - read first, so that the red is the missing name
        self.build(
            "still_on",
            steps=1,
            do=THREE_SECONDS,
            checks=[PENDING] * 12 + [GREEN],
            views=[view("MERGED")],
        )
        fake = self.bot()
        name_bot(self.folder / "driver.json", bot_file(self.folder, fake.api))
        try:
            done = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    STILL_AT_ONE,
                    str(self.copy / "run-steps.py"),
                    "on",
                    *self.flags,
                    "--poll",
                    "0.5",
                ],
                capture_output=True,
                check=False,
                timeout=120,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
            code = done.returncode
        except subprocess.TimeoutExpired:
            code = None
        texts = [body["text"] for body in sent(fake)]
        held(
            self,
            "C25.5",
            {
                "in the session": any(
                    text.startswith('still running: 0m since "started: ') for text in texts
                ),
                "in the wait": sum(
                    text.startswith('still running: 0m since "opened: #5"') for text in texts
                )
                >= 3,
                "code": code,
            },
            {"in the session": True, "in the wait": True, "code": 0},
        )

    def test_limit_wait_told(self):
        # C25.5: the usage limit's wait is told before it begins, its reset in UTC.
        import driver.notify  # noqa: F401

        once = importlib.import_module("driver.once")
        fake = self.bot()
        state = self.scratch()
        args = SimpleNamespace(
            state=state,
            telegram={"token": "123:secret", "chat_id": CHAT, "api": fake.api},
            limit_hours=10**6,
            poll=0.05,
        )
        reset = calendar.timegm((2026, 12, 21, 3, 10, 0))
        record = {"session": "s", "step": "x", "issue": None}
        at_wait = []

        def wait_limit(*_):
            # The texts sent when the wait begins; the halt line ends usage_limit there.
            at_wait.extend(body["text"] for body in sent(fake))
            return "halt: the test's halt"

        with (
            mock.patch.object(once, "wait_limit", side_effect=wait_limit),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            result = once.usage_limit(
                ["claude", "--session-id", "s"], args, None, record, "", reset
            )
        held(
            self,
            "C25.5",
            {"waiting told": WAITING in at_wait, "result": result},
            {"waiting told": True, "result": ("halt: the test's halt", 1)},
        )

    def test_still_at_each_wait(self):
        # C25.5: poll (the merge and evidence waits) and the usage limit's wait each call still at
        # their polls; the session's and wait_pr's calls are seen by test_in_a_session_and_in_a_wait.
        notify = importlib.import_module("driver.notify")
        loop = importlib.import_module("driver.loop")
        once = importlib.import_module("driver.once")
        args = SimpleNamespace(state=self.scratch(), poll=0.01, wait_minutes=1)
        calls = {}
        with mock.patch.object(notify, "still") as still:
            with mock.patch.object(loop, "read_switches", return_value=(None, None, None)):
                result = loop.poll(args, None, {"issue": 1}, lambda: (("end", 0), None))
            calls["poll"] = (still.call_count, result)
            still.reset_mock()
            once.wait_limit(args, time.time(), "s")
            calls["wait_limit"] = still.call_count >= 1
        held(
            self,
            "C25.5",
            calls,
            {"poll": (1, ("end", 0)), "wait_limit": True},
        )


if __name__ == "__main__":
    unittest.main()
