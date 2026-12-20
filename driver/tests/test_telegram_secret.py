"""The bot's token stays out of everything the driver writes or prints (Day 23, C23.17): after a run
in which a /status was answered and then a /stop halted it, no file of the case holds the token
(the state folder, the fake gh's calls and comment bodies, the fake docker's calls, the container's
secrets file and the project it mounts; the bot's own file aside), nor does any printed line. The boxed
in-process harness is that of tests/test_box_kill.py, and the bot's helpers those of
tests/test_telegram_stop.py, borrowed, not inherited. The token is in the fake server's request
paths, which are not checked: they are the Bot API's, not the driver's. Day 24 (C24.20): after an
in-process merge wait (tests/test_merge_wait.py's) that acts on a /note, a /merge and a press, and a
listener that starts `on` for an /on and halts for a /stop, no file of the case (on.log and
listen.lock included), no fake gh call and no printed line holds the token either."""

import argparse
import contextlib
import importlib
import io
import json
import os
import sys
import time
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_box_preflight as preflight
from driver.tests import test_box_session as box_session
from driver.tests import test_merge_wait as merge_wait
from driver.tests import test_telegram_stop as telegram_stop
from driver.tests.fake_telegram import FakeTelegram, press, update
from driver.tests.test_merge_wait import view
from driver.tests.test_on import OnCase
from driver.tests.test_telegram_merge import H
from driver.tests.test_telegram_stop import (
    CHAT,
    HALTED,
    gets,
    halt_reason,
    issue_bodies,
    name_bot,
    sent,
)
from driver.tests.test_wait import RUN_ISSUE

# A string nowhere else in the repository, so that finding it anywhere is the token leaking.
TOKEN = "123:never-shown-7f3a"


def holding(folder, label, skip=None):
    # The files under folder whose bytes hold the token, each named by label and its relative path;
    # skip, the bot's own file, is left out.
    found = []
    for path in sorted(Path(folder).rglob("*")):
        if (
            path != skip
            and path.is_file()
            and TOKEN in path.read_bytes().decode("utf-8", errors="replace")
        ):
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
        (self.state / "quiet").write_bytes(b"")
        # The /stop is handed out from the third read: the /status's answer is sent at the second
        # read, before the third, so the order holds; on main the /status is dropped and the /stop
        # still halts, so the red is one answer, not a run that waits for its bound.
        self.flags = [*self.flags, "--session-minutes", "5", "--poll", "0.05"]
        fake = FakeTelegram(
            [
                update(10, CHAT, "/status", {"after_started": 1}),
                update(11, CHAT, "/stop", {"after_started": 1}),
            ],
            state=str(self.state),
            gates={
                10: self.gate(fake_of=lambda: fake, test=lambda: gets(fake) >= 2),
                11: self.gate(fake_of=lambda: fake, test=lambda: gets(fake) >= 3),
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
        # The whole case folder: the state folder, the fake gh's and the fake docker's logs, the
        # container's secrets file and the project the container mounts (N54), all but the bot's file.
        places = [*holding(self.folder, "folder", skip=bot)]
        if TOKEN in out:
            places.append("stdout")
        if TOKEN in err:
            places.append("stderr")
        self.assertEqual(places, [], "the token is in these places")

    def test_steer_and_listen_keep_the_token(self):
        # C24.20: a merge wait acts on a /note, a press and a /merge; then a listener, on the same
        # state folder, starts `on` for an /on and halts for a /stop. Its Popen is patched, not its
        # start_on, so that on.log is written; listen.lock is read while it is held.
        listen = importlib.import_module("driver.listen")
        self.loop = importlib.import_module("driver.loop")
        self.read_facts = merge_wait.run_steps().read_facts
        park = {"number": 41, "title": "park: x", "labels": ["parked"], "state": "open"}
        park["author"] = "me"
        merge_wait.MergeWaitTest.build(
            self, [view("OPEN", head=H), view("MERGED", head=H)], issues=[RUN_ISSUE, park]
        )
        now = int(time.time())
        opened = []
        fake = FakeTelegram(
            [
                update(10, CHAT, "/note xq-note-8", now + 1),
                press(11, CHAT, "close:41"),
                update(12, CHAT, "/merge", now + 1),
            ],
            gates={12: lambda: bool(opened)},
        ).start()
        self.addCleanup(fake.stop)
        bot = self.root / "bot.json"
        bot.write_bytes(json.dumps({"token": TOKEN, "chat_id": CHAT, "api": fake.api}).encode())
        self.args.telegram = {"token": TOKEN, "chat_id": CHAT, "api": fake.api}
        self.args.started = now
        out = io.StringIO()
        with (
            merge_wait.MergeWaitTest.on_sleep(self, lambda: opened.append(True)),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(out),
        ):
            result = merge_wait.MergeWaitTest.wait(self)
        gh_of = merge_wait.MergeWaitTest.gh_of
        acted = {
            "result": result,
            "note": any(b.startswith("Telegram `/note`") for b in issue_bodies(self.root, 7)),
            "press": len(gh_of(self, "issue", "close", "41")),
            "merge": len(gh_of(self, "pr", "merge")),
        }
        self.assertEqual(acted, {"result": (None, 0), "note": True, "press": 1, "merge": 1})

        config = self.root / "driver.json"
        record = {"project": self.project, "human_only": [], "budget_usd": 5, "steps_per_night": 1}
        config.write_bytes(json.dumps({**record, "telegram": str(bot)}).encode("utf-8"))
        state = self.args.state
        args = argparse.Namespace(
            config=config,
            project=None,
            state=state,
            gh=self.args.gh,
            docker="docker",
            claude="claude",
            model="opus",
            poll=0.05,
            wait_minutes=30.0,
            session_minutes=120.0,
            limit_hours=6.0,
        )
        # Above the merge wait's offset, so that the listener is served them.
        fake.updates += [update(20, CHAT, "/on", now + 3600), update(21, CHAT, "/stop", now + 3600)]
        held = []

        def popen(argv, **kwargs):
            held.append(Path(state, "listen.lock").read_bytes())
            return SimpleNamespace(pid=4242)

        with (
            mock.patch.object(listen.subprocess, "Popen", side_effect=popen),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(out),
        ):
            code = listen.run(args, ROOT, turns=1)
        self.assertEqual(
            (code, len(held), halt_reason(state), Path(state, "on.log").exists()),
            (0, 1, "Telegram /stop", True),
        )
        places = [*holding(self.root, "folder", skip=bot)]
        if any(TOKEN in text.decode("utf-8", errors="replace") for text in held):
            places.append("listen.lock")
        if any(TOKEN in line for line in out.getvalue().splitlines()):
            places.append("printed")
        self.assertEqual(places, [], "the token is in these places")


if __name__ == "__main__":
    unittest.main()
