"""The driver's messages to the maintainer's phone (Day 25, C25.1 to C25.3): a step told from its start
to its merge, the other events told, a message that fails stops nothing, and <state>/quiet mutes the
messages but not a park's or a halt's. The `on` harness is tests/test_on.py's with the reviewer of
tests/test_review_loop.py and the bot's file of tests/test_telegram_stop.py; the in-process merge wait
is that of tests/test_merge_wait.py, borrowed, not inherited, so that their tests do not run twice. Each test imports driver.notify first, so that each is red alone.
The texts are compared by short names, and no compared value holds a path, a pid or a uuid."""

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

from driver.tests import test_merge_wait as merge_wait
from driver.tests import test_telegram_merge as telegram_merge
from driver.tests import test_telegram_stop as telegram_stop
from driver.tests.fake_review import fake_review
from driver.tests.fake_telegram import FakeTelegram, update
from driver.tests.test_dry_run import drift_of
from driver.tests.test_merge_wait import view
from driver.tests.test_on import GREEN, RED, OnCase
from driver.tests.test_once import DASHED
from driver.tests.test_once_park_issues import PARKED, parked_issues
from driver.tests.test_once_park_issues import build as once_build
from driver.tests.test_review_loop import HEAD, NONE_ONLY, ReviewCase, rewrite, same
from driver.tests.test_telegram_stop import CHAT, bot_file, name_bot, sent
from driver.tests.test_tree import recorder
from driver.tests.test_wait import RUN_ISSUE, STOP_ISSUE

STARTED = f"started: {DASHED}\n/status shows it; /stop halts"
OPENED = "opened: #5\nnothing to send yet"
READY = "ready: #5 waits for your merge\n/merge merges it"
MERGED = "merged: #5"
RED_FIX = "checks red: #5, fix round 1 of 2\nnothing to send yet"
BLOCKERS_FIX = "review: #5, blockers 2, fix round 1 of 2\nnothing to send yet"
STOP_HALT = "halted: STOP issue #9"
TOLD = [
    f"told: started: {DASHED}",
    "told: opened: #5",
    "told: ready: #5 waits for your merge",
    "told: merged: #5",
]
TWO_BLOCKERS = "found: blocker — no test\nfound: blocker — no note\nREVIEW: blocker"
# The texts by short names, so that a failure line is short and the same on every run.
NAMES = {
    STARTED: "started",
    OPENED: "opened",
    READY: "ready",
    MERGED: "merged",
    RED_FIX: "checks red",
    BLOCKERS_FIX: "blockers",
    STOP_HALT: "stop issue",
    f"merged #5 at {telegram_merge.H[:7]}": "merged by telegram",
    "merged: #7": "merged 7",
    "done: Day 03 closed, #7's evidence run is green": "done",
    "halted: Telegram /stop": "telegram stop",
}
# The reviewer on, no blocker: the reviewer's read, one OPEN read that waits, then the merge.
REVIEWED = [view("OPEN", head=HEAD), view("OPEN", head=HEAD), view("MERGED", head=HEAD)]
# The same with three OPEN reads in the merge wait: ready is told once a head, not once a poll.
WAITED = [view("OPEN", head=HEAD)] * 4 + [view("MERGED", head=HEAD)]
# A failure reason that quotes the request's URL, as an error's text may: the token is in its path.
QUOTED = "telegram: HTTP 502 at http://x/bot123:secret/sendMessage"
QUOTED_LINE = "telegram: no message: telegram: HTTP 502 at http://x/bot<token>/sendMessage"


def named(texts):
    return [NAMES.get(text, "another text") for text in texts]


def held(test, criterion, found, expected):
    # same(), its failure line led by the criterion it proves.
    try:
        same(test, found, expected)
    except test.failureException as error:
        raise test.failureException(f"{criterion}: {error}") from None


class NotifyTest(OnCase, unittest.TestCase):
    # The merge wait's case is borrowed under a name of its own: OnCase.build is the `on` case's. The
    # bot is this file's own, as test_telegram_merge's writes <state>/quiet.
    wait_build = merge_wait.MergeWaitTest.build
    on_sleep = merge_wait.MergeWaitTest.on_sleep
    run_log = ReviewCase.run_log

    def told_run(self, name, telegram=True, fail=(), quiet=False, replies=None, **build):
        # One `on` run of one step, with the reviewer when replies are given, a bot holding no update
        # unless telegram is false, and <state>/quiet when quiet. Returns the exit code, the stdout
        # and stderr lines, the sendMessage texts and the run log's events.
        self.build(name, steps=1, **build)
        if replies is not None:
            fake_review(self.folder / "claude", replies)
            rewrite(self.folder / "driver.json", review=True)
        fake = None
        if telegram:
            fake = FakeTelegram(fail=fail).start()
            self.addCleanup(fake.stop)
            name_bot(self.folder / "driver.json", bot_file(self.folder, fake.api))
        if quiet:
            (self.state / "quiet").write_bytes(b"")
        code, out, err = self.on()
        texts = [] if fake is None else [body["text"] for body in sent(fake)]
        events = [record.get("event") for record in self.run_log()]
        return code, out.splitlines(), err.splitlines(), texts, events

    def in_process(self, views, issues=None, text=None, gate=None, runs=None):
        # The merge wait's case with a bot holding the command text, dated a second after the run's
        # start and handed out once gate() is true, or no update; returns the fake server.
        self.loop = importlib.import_module("driver.loop")
        self.read_facts = merge_wait.run_steps().read_facts
        self.wait_build(views, issues=issues, runs=runs)
        now = int(time.time())
        updates = [] if text is None else [update(10, CHAT, text, now + 1)]
        fake = FakeTelegram(updates, gates=None if gate is None else {10: gate}).start()
        self.addCleanup(fake.stop)
        self.args.telegram = {"token": "123:secret", "chat_id": CHAT, "api": fake.api}
        self.args.started = now
        return fake

    def test_a_step_told(self):
        # C25.1: started, opened, ready and merged, in order, and the run log as with no bot.
        import driver.notify  # noqa: F401

        code, out, _, texts, events = self.told_run(
            "told", replies=[{"text": NONE_ONLY}], views=WAITED
        )
        _, _, _, _, events_off = self.told_run(
            "told_off", telegram=False, replies=[{"text": NONE_ONLY}], views=WAITED
        )

        # --once's session opens #5: its start and its pull request are told.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        flags = once_build(folder, drift=drift_of(DASHED))
        once_fake = FakeTelegram().start()
        self.addCleanup(once_fake.stop)
        name_bot(folder / "driver.json", bot_file(folder, once_fake.api))
        run = telegram_stop.TelegramStopTest.popen(self, flags)
        once_out = telegram_stop.TelegramStopTest.ended(self, run, 60)
        held(
            self,
            "C25.1",
            {
                "texts": named(texts),
                "told": [line for line in out if line.startswith("told: ")],
                "events": events == events_off,
                "code": code,
                "once texts": named([body["text"] for body in sent(once_fake)]),
                "once told": [line for line in once_out if line.startswith("told: ")],
            },
            {
                "texts": ["started", "opened", "ready", "merged"],
                "told": TOLD,
                "events": True,
                "code": 0,
                "once texts": ["started", "opened"],
                "once told": TOLD[:2],
            },
        )

    def test_red_checks_and_blockers_told(self):
        # C25.2: a red check's fix and a reviewer's two blockers are told before the pull request waits.
        import driver.notify  # noqa: F401

        _, _, _, red, _ = self.told_run(
            "red", checks=[RED, GREEN], views=[view("OPEN", head=HEAD), view("MERGED", head=HEAD)]
        )
        _, _, _, blocked, _ = self.told_run(
            "blocked",
            replies=[{"text": TWO_BLOCKERS}, {"text": NONE_ONLY}],
            views=[*REVIEWED[:2], view("OPEN", head=HEAD), view("MERGED", head=HEAD)],
        )
        held(
            self,
            "C25.2",
            {"red": named(red), "blocked": named(blocked)},
            {
                "red": ["started", "opened", "checks red", "ready", "merged"],
                "blocked": ["started", "opened", "blockers", "ready", "merged"],
            },
        )

    def test_merge_by_telegram_told_once(self):
        # C25.2: a /merge's own answer tells the merge; no `merged: #5` is sent besides.
        import driver.notify  # noqa: F401

        H = telegram_merge.H
        opened = []
        fake = self.in_process(
            [view("OPEN", head=H), view("MERGED", head=H)], text="/merge", gate=lambda: bool(opened)
        )
        with self.on_sleep(lambda: opened.append(True)), contextlib.redirect_stdout(io.StringIO()):
            line, code, _ = self.loop.wait_merge(
                self.args, self.project, 5, self.record, [], self.read_facts, recorder(self.root)
            )
        held(
            self,
            "C25.2",
            {"texts": named([body["text"] for body in sent(fake)]), "result": (line, code)},
            {"texts": ["ready", "merged by telegram"], "result": (None, 0)},
        )

    def test_stop_issue_told(self):
        # C25.2: a STOP issue's halt is sent before the session's tree is killed, and when a wait reads it.
        import driver.notify  # noqa: F401

        once = importlib.import_module("driver.once")
        state = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, state, ignore_errors=True)
        args = SimpleNamespace(
            state=state, telegram={"token": "123:secret", "chat_id": CHAT, "api": "http://x"}
        )
        happened = []
        real_run = subprocess.run

        def run(argv, *a, **k):
            if argv[:1] == ["taskkill"]:
                happened.append("kill")
                return subprocess.CompletedProcess(argv, 0)
            return real_run(argv, *a, **k)

        def answer(conf, text):
            happened.append(NAMES.get(text, "another text"))

        proc = SimpleNamespace(pid=1, wait=lambda: 0)
        with (
            mock.patch("driver.telegram.answer", side_effect=answer),
            mock.patch.object(subprocess, "run", side_effect=run),
            mock.patch.object(
                os, "killpg", create=True, side_effect=lambda *a: happened.append("kill")
            ),
            mock.patch.object(os, "getpgid", create=True, return_value=0),
            mock.patch(
                "driver.session.end_container", side_effect=lambda *a: happened.append("box")
            ),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            once.stop_session(proc, args, None, None, {"step": DASHED}, 9)

        # A STOP issue read in a wait, as `on` reads it between steps.
        fake = self.in_process([view("OPEN", head=HEAD)], issues=[RUN_ISSUE, STOP_ISSUE])
        with contextlib.redirect_stdout(io.StringIO()):
            switches = self.loop.read_switches(self.args, self.project, self.record)
        held(
            self,
            "C25.2",
            {
                "session": happened,
                "wait": named([body["text"] for body in sent(fake)]),
                "switches": switches[1],
            },
            {"session": ["stop issue", "kill"], "wait": ["stop issue"], "switches": 1},
        )

    def test_day_done_told(self):
        # C25.2: the closing PR's merge and green evidence tell the Day done; a reviewer's start is not
        # told.
        import driver.notify  # noqa: F401

        fake = self.in_process([view("MERGED", head=HEAD)])
        self.record["step"] = "Day 03: the closing PR"
        with self.on_sleep(lambda: None), contextlib.redirect_stdout(io.StringIO()):
            line, code, _ = self.loop.wait_merge(
                self.args, self.project, 7, self.record, [], self.read_facts, recorder(self.root)
            )
        done = named([body["text"] for body in sent(fake)])

        # The same step with its evidence run red: merged, and no Day done.
        fake = self.in_process(
            [view("MERGED", head=HEAD)], runs=[merge_wait.run("completed", "failure")]
        )
        self.record["step"] = "Day 03: the closing PR"
        with self.on_sleep(lambda: None), contextlib.redirect_stdout(io.StringIO()):
            red_line, _, _ = self.loop.wait_merge(
                self.args, self.project, 7, self.record, [], self.read_facts, recorder(self.root)
            )
        red = named([body["text"] for body in sent(fake)])

        # The reviewer's session starts through review.run, with the prefix review.
        _, _, _, texts, _ = self.told_run("reviewer", replies=[{"text": NONE_ONLY}], views=REVIEWED)
        prefixes = [r.get("prefix") for r in self.run_log() if r.get("event") == "start"]
        held(
            self,
            "C25.2",
            {
                "done": done,
                "result": (line, code),
                "red evidence": red,
                "red ended": red_line is not None,
                "review started": prefixes[1:],
                "started": sum(text.startswith("started: ") for text in texts),
            },
            {
                "done": ["merged 7", "done"],
                "result": (None, 0),
                "red evidence": ["merged 7"],
                "red ended": True,
                "review started": ["review"],
                "started": 1,
            },
        )

    def test_a_failing_bot_stops_nothing(self):
        # C25.3: every sendMessage refused: the run is the one with no bot, and each failure is a line.
        import driver.notify  # noqa: F401

        code, out, err, _, events = self.told_run(
            "failing", fail={"sendMessage"}, replies=[{"text": NONE_ONLY}], views=REVIEWED
        )
        code_off, out_off, _, _, events_off = self.told_run(
            "failing_off", telegram=False, replies=[{"text": NONE_ONLY}], views=REVIEWED
        )
        held(
            self,
            "C25.3",
            {
                "code": code == code_off,
                "last line": out[-1:] == out_off[-1:],
                "events": events == events_off,
                "no message lines": sum(line.startswith("telegram: no message: ") for line in out),
                "token": any("123:secret" in line for line in out + err),
                "told": any(line.startswith("told:") for line in out),
            },
            {
                "code": True,
                "last line": True,
                "events": True,
                "no message lines": 4,
                "token": False,
                "told": False,
            },
        )

    def test_tell_returns_nothing(self):
        # C25.3: tell returns None whatever happens; muted or with no bot it sends and prints nothing.
        import driver.notify  # noqa: F401

        notify = importlib.import_module("driver.notify")

        state = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, state, ignore_errors=True)
        found = {}

        def told(name, args, fake=None):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                result = notify.tell(args, "ready: #5 waits for your merge\n/merge merges it")
            requests = None if fake is None else len(fake.requests)
            found[name] = (result, out.getvalue().splitlines(), requests)

        live = FakeTelegram().start()
        self.addCleanup(live.stop)
        conf = {"token": "123:secret", "chat_id": CHAT, "api": live.api}
        told("sent", SimpleNamespace(state=state, telegram=conf), live)
        failing = FakeTelegram(fail={"sendMessage"}).start()
        self.addCleanup(failing.stop)
        told("failed", SimpleNamespace(state=state, telegram={**conf, "api": failing.api}))
        muted = FakeTelegram().start()
        self.addCleanup(muted.stop)
        Path(state, "quiet").write_bytes(b"")
        told("quiet", SimpleNamespace(state=state, telegram={**conf, "api": muted.api}), muted)
        os.remove(os.path.join(state, "quiet"))
        told("no bot", SimpleNamespace(state=state, telegram=None))
        told("no attribute", SimpleNamespace(state=state))
        with mock.patch("driver.telegram.answer", side_effect=RuntimeError):
            told("raised", SimpleNamespace(state=state, telegram=conf))
        with mock.patch("driver.telegram.answer", return_value=QUOTED):
            told("quoted", SimpleNamespace(state=state, telegram=conf))

        # halted: the same returns and lines, sent or not.
        def halted(name, conf, **patch):
            out = io.StringIO()
            with (
                mock.patch("driver.telegram.answer", **patch)
                if patch
                else contextlib.nullcontext(),
                contextlib.redirect_stdout(out),
            ):
                result = notify.halted(SimpleNamespace(state=state, telegram=conf), 9)
            found[name] = (result, out.getvalue().splitlines())

        halted("halt sent", conf)
        halted("halt failed", {**conf, "api": failing.api})
        halted("halt raised", conf, side_effect=RuntimeError)
        halted("halt quoted", conf, return_value=QUOTED)
        failed, halt_failed = found["failed"], found["halt failed"]
        held(
            self,
            "C25.3",
            {
                **found,
                "failed": (
                    failed[0],
                    [line.startswith("telegram: no message: ") for line in failed[1]],
                ),
                "halt failed": (
                    halt_failed[0],
                    [line.startswith("telegram: no message: ") for line in halt_failed[1]],
                ),
            },
            {
                "sent": (None, ["told: ready: #5 waits for your merge"], 1),
                "failed": (None, [True]),
                "quiet": (None, [], 0),
                "no bot": (None, [], None),
                "no attribute": (None, [], None),
                "raised": (None, ["telegram: no message: RuntimeError"], None),
                "quoted": (None, [QUOTED_LINE], None),
                "halt sent": (None, []),
                "halt failed": (None, [True]),
                "halt raised": (None, ["telegram: no message: RuntimeError"]),
                "halt quoted": (None, [QUOTED_LINE]),
            },
        )

    def test_parks_and_halts_come_when_quiet(self):
        # C25.3: with <state>/quiet a run tells nothing, and a park's buttons and both halts still go.
        import driver.notify  # noqa: F401

        quiet_code, out, _, texts, quiet_events = self.told_run("quiet", quiet=True)

        # A --once run whose session ends in a park, as test_telegram_park's `parked`.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        flags = once_build(folder, drift=drift_of(DASHED), result=PARKED)
        (folder / "state").mkdir(exist_ok=True)
        (folder / "state" / "quiet").write_bytes(b"")
        parks = FakeTelegram().start()
        self.addCleanup(parks.stop)
        name_bot(folder / "driver.json", bot_file(folder, parks.api))
        run = telegram_stop.TelegramStopTest.popen(self, flags)
        telegram_stop.TelegramStopTest.ended(self, run, 60)
        numbers = [issue["number"] for issue in parked_issues(folder)]
        park = [
            (
                body.get("reply_markup", {}).get("inline_keyboard", [[]])[0][:2],
                body["text"].endswith(f"\n#{numbers[0]}") if numbers else False,
            )
            for body in sent(parks)
        ]
        buttons = [
            {"text": "close", "callback_data": f"close:{numbers[0] if numbers else 0}"},
            {"text": "close and on", "callback_data": f"on:{numbers[0] if numbers else 0}"},
        ]

        # A /stop and a STOP issue read in a wait, each in its own case.
        halts = []
        for text, issues in (("/stop", None), (None, [RUN_ISSUE, STOP_ISSUE])):
            fake = self.in_process([view("OPEN", head=HEAD)], issues=issues, text=text)
            Path(self.args.state, "quiet").write_bytes(b"")
            with contextlib.redirect_stdout(io.StringIO()):
                self.loop.read_switches(self.args, self.project, self.record)
            halts += named([body["text"] for body in sent(fake)])
        held(
            self,
            "C25.3",
            {
                "texts": texts,
                "told": [line for line in out if line.startswith("told:")],
                "run": (quiet_code, "start" in quiet_events, "merged" in quiet_events),
                "park": park,
                "halts": halts,
            },
            {
                "texts": [],
                "told": [],
                "run": (0, True, True),
                "park": [(buttons, True)],
                "halts": ["telegram stop", "stop issue"],
            },
        )


if __name__ == "__main__":
    unittest.main()
