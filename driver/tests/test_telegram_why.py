"""A STOP issue still names itself (Day 23, C23.13): with the bot's /stop read beside it, a session a
STOP issue stops writes `STOP issue #9` as the halt's reason and prints today's line, in a run whose
driver.json names a bot with nothing to say and in one with no bot at all. The harness is that of
tests/test_once_stop.py; the bot's helpers are tests/test_telegram_stop.py's."""

import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_telegram import FakeTelegram
from driver.tests.test_dry_run import drift_of
from driver.tests.test_halt import stop
from driver.tests.test_once import DASHED, driver_copy
from driver.tests.test_once_halt import SESSION, close_pipes, kill_left_over
from driver.tests.test_once_park_issues import build
from driver.tests.test_once_stop import STOP_ISSUE, STOPPED, read_spec, write_spec
from driver.tests.test_review_loop import same
from driver.tests.test_telegram_stop import bot_file, halt_reason, name_bot


class TelegramWhyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        cls.copy = driver_copy(cls.root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def stopped(self, bot):
        # A session that a STOP issue stops once its pids are written, as tests/test_once_stop.py's.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        flags = build(folder, drift=drift_of(DASHED), do=SESSION)
        if bot:
            fake = FakeTelegram(state=str(folder / "state")).start()
            self.addCleanup(fake.stop)
            name_bot(folder / "driver.json", bot_file(folder, fake.api))
        driver = subprocess.Popen(
            [sys.executable, str(self.copy / "run-steps.py"), "--once", *flags, "--poll", "0.5"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        # Registered first, so the pipes close after the driver is stopped.
        self.addCleanup(close_pipes, driver)
        self.addCleanup(stop, driver)
        self.addCleanup(kill_left_over, folder / "claude")
        pids = folder / "claude" / "pids"
        deadline = time.monotonic() + 30
        while not pids.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        self.assertTrue(pids.exists(), "the session did not start within 30 s")
        spec = read_spec(folder)
        spec["issues"].append(STOP_ISSUE)
        write_spec(folder, spec)
        try:
            out, _ = driver.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            stop(driver)
            out = b""
        return halt_reason(folder / "state"), STOPPED in out.decode("utf-8").splitlines()

    def test_stop_issue_named_with_a_bot(self):
        same(self, self.stopped(bot=True), ("STOP issue #9", True))

    def test_stop_issue_named_without_a_bot(self):
        same(self, self.stopped(bot=False), ("STOP issue #9", True))
