"""The maintainer's /quiet and /watch (Day 25, C25.6): during a run they mute and turn back on the
progress messages, each answered and mirrored on the run's issue; with no driver the listener answers
them the same, with no comment, and a run started after /quiet tells nothing. The `on` harness is
tests/test_on.py's, the gates those of tests/test_telegram_stop.py and the listener's case that of
tests/test_listen.py, borrowed, not inherited, so that their tests do not run twice. Each test touches
nothing this track adds before its assertion, so that each is red alone. No compared value holds a
path, a pid or a uuid."""

import importlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_listen as listen_case
from driver.tests import test_telegram_stop as telegram_stop
from driver.tests.fake_telegram import FakeTelegram, update
from driver.tests.test_merge_wait import view
from driver.tests.test_notify import MERGED, STARTED, held
from driver.tests.test_on import OnCase
from driver.tests.test_once import DASHED
from driver.tests.test_review_loop import HEAD
from driver.tests.test_telegram_steer import mirrored
from driver.tests.test_telegram_stop import (
    CHAT,
    bot_file,
    gh_log,
    issue_bodies,
    name_bot,
    run_issue,
    sent,
)

QUIET = "quiet: no progress messages until /watch; parks and halts still come"
WATCH = "watch: progress messages are on"
OTHER = "this driver takes /status, /stop, /note, /merge and /on"
# The texts by short names, so that a failure line is short and the same on every run.
NAMES = {STARTED: "started", MERGED: "merged", QUIET: "quiet", WATCH: "watch", OTHER: "commands"}
# Run by the fake claude inside a session: it marks the session begun, waits (at most 20 s) until the
# run's issue holds two /quiet mirrors, notes whether <state>/quiet is there, and ends as the step's
# session does, opening the step's pull request.
WAITS_FOR_QUIET = """import time
(folder / "in-session").write_bytes(b"")
bodies = folder.parent / "gh" / "bodies.jsonl"
deadline = time.monotonic() + 20
while time.monotonic() < deadline:
    if bodies.exists() and bodies.read_bytes().count(b"Telegram `/quiet`") >= 2:
        break
    time.sleep(0.05)
quiet = (folder.parent / "state" / "quiet").exists()
(folder / "quiet-seen").write_bytes(b"yes" if quiet else b"no")
"""


def named(texts):
    return [NAMES.get(text, "another text") for text in texts]


class QuietTest(OnCase, unittest.TestCase):
    gate = telegram_stop.TelegramStopTest.gate
    date = telegram_stop.TelegramStopTest.date
    after_first_view = telegram_stop.TelegramStopTest.after_first_view
    case = listen_case.ListenTest.case
    listen = listen_case.ListenTest.listen
    started_on = listen_case.ListenTest.started_on
    telegram_lines = listen_case.ListenTest.telegram_lines

    def setUp(self):
        # The lock's started, kept when a gate first opens; the listener's starts of `on`.
        self.started = None
        self.starts = []

    def test_quiet_then_watch_during_a_run(self):
        # C25.6: two /quiet in the session mute opened and ready; a /watch in the merge wait lets
        # merged through.
        import driver.notify  # noqa: F401

        self.build(
            "quiet_run",
            steps=1,
            do=WAITS_FOR_QUIET,
            views=[view("OPEN", head=HEAD), view("MERGED", head=HEAD)],
        )
        in_session = self.folder / "claude" / "in-session"
        # The /watch at the merge wait's first read: ready is told inside that read, and the next
        # getUpdates is the following poll's.
        fake = FakeTelegram(
            [
                update(i, CHAT, text, {"after_started": 1})
                for i, text in ((10, "/quiet"), (11, "/quiet"), (12, "/watch"))
            ],
            state=str(self.state),
            gates={
                10: self.gate(fake_of=lambda: fake, test=in_session.exists),
                11: self.gate(fake_of=lambda: fake, test=in_session.exists),
                12: self.gate(fake_of=lambda: fake, test=self.after_first_view),
            },
        )
        fake.start()
        self.addCleanup(fake.stop)
        name_bot(self.folder / "driver.json", bot_file(self.folder, fake.api))
        code, out, _ = self.on()
        seen = self.folder / "claude" / "quiet-seen"
        number = run_issue(self.folder)
        date = self.date()
        comments = [b for b in issue_bodies(self.folder, number) if b.startswith("Telegram ")]
        lines = out.splitlines()
        held(
            self,
            "C25.6",
            {
                "texts": named([body["text"] for body in sent(fake)]),
                "quiet seen": seen.read_bytes() if seen.exists() else None,
                "comments": comments
                == [
                    mirrored("/quiet", date, "quiet"),
                    mirrored("/quiet", date, "quiet"),
                    mirrored("/watch", date, "watch"),
                ],
                "told": [line for line in lines if line.startswith("told: ")],
                "file at the end": (self.state / "quiet").exists(),
                "code": code,
            },
            {
                "texts": ["started", "quiet", "quiet", "watch", "merged"],
                "quiet seen": b"yes",
                "comments": True,
                "told": [f"told: started: {DASHED}", "told: merged: #5"],
                "file at the end": False,
                "code": 0,
            },
        )

        # A /watch with no file gives the same answer and leaves no file.
        notify = importlib.import_module("driver.notify")
        state = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, state, ignore_errors=True)
        held(
            self,
            "C25.6",
            {"answer": notify.watch(state), "file": Path(state, "quiet").exists()},
            {"answer": WATCH, "file": False},
        )

    def test_quiet_while_off(self):
        # C25.6: the listener answers /quiet, /watch and /quiet, writing, removing and writing the
        # file, with no comment; the run started after tells nothing.
        import driver.notify  # noqa: F401

        listen = importlib.import_module("driver.listen")
        self.build("quiet_off_run", steps=1)
        run_folder, run_state = self.folder, self.state
        turn = [0]
        listener_fake = self.case(
            "quiet_off_listener",
            [
                update(1, CHAT, "/quiet", listen_case.FUTURE),
                update(2, CHAT, "/watch", listen_case.FUTURE),
                update(3, CHAT, "/quiet", listen_case.FUTURE),
            ],
            gates={i: (lambda i=i: turn[0] >= i) for i in (1, 2, 3)},
        )
        listener_folder = self.folder
        # The listener reads the state folder of the run that follows.
        self.args.state = self.state = str(run_state)
        files = []
        codes = []
        for i in (1, 2, 3):
            turn[0] = i
            codes.append(self.listen(listen))
            files.append((run_state / "quiet").exists())
        logged = self.telegram_lines()
        answers = [body["text"] for body in sent(listener_fake)]
        comments = [call for call in gh_log(listener_folder) if call[:2] == ["issue", "comment"]]

        # The run after /quiet, with a bot of its own.
        self.folder, self.state = run_folder, run_state
        fake = FakeTelegram().start()
        self.addCleanup(fake.stop)
        name_bot(self.folder / "driver.json", bot_file(self.folder, fake.api))
        code, out, _ = self.on()
        texts = [body["text"] for body in sent(fake)]
        held(
            self,
            "C25.6",
            {
                "answers": named(answers),
                "codes": codes,
                "file": files,
                "log": [(command, NAMES.get(outcome, outcome)) for command, outcome in logged],
                "comments": len(comments),
                "run started told": any(text.startswith("started: ") for text in texts),
                "run told": [line for line in out.splitlines() if line.startswith("told: ")],
                "run code": code,
            },
            {
                "answers": ["quiet", "watch", "quiet"],
                "codes": [0, 0, 0],
                "file": [True, False, True],
                "log": [("/quiet", "quiet"), ("/watch", "watch"), ("/quiet", "quiet")],
                "comments": 0,
                "run started told": False,
                "run told": [],
                "run code": 0,
            },
        )


if __name__ == "__main__":
    unittest.main()
