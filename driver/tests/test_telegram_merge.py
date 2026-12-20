"""The maintainer's /merge to a running driver (Day 24, C24.7 to C24.9). A `merged` line with
`"by": "telegram"` is the maintainer's merge in both counts: level 2's counts it, and a level 3 span
holding it does not count (C24.7). A /merge read at the merge wait's poll after the waited pull
request's path check passed merges it at the head its checks went green on, the run log's `merged`
line says `"by": "telegram"`, and the run goes on to main and the evidence; a head that moved since is
not merged (C24.8). A /merge with nothing waited, during a session, between steps or at the poll of a
pull request the path check parks, merges nothing and is answered and mirrored so (C24.9). The
in-process merge wait is that of tests/test_merge_wait.py, the --once harness that of
tests/test_telegram_steer.py with what it borrows, both borrowed, not inherited, so that their tests
do not run twice. The heads are fixed strings, and no compared value holds a path or a pid."""

import importlib
import json
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import status
from driver.tests import test_escape as escape
from driver.tests import test_merge_wait as merge_wait
from driver.tests import test_telegram_status as telegram_status
from driver.tests import test_telegram_steer as steer
from driver.tests import test_telegram_stop as telegram_stop
from driver.tests.fake_telegram import FakeTelegram, update
from driver.tests.test_github import read_bodies
from driver.tests.test_level_2_blocker import container_merges
from driver.tests.test_merge_wait import view
from driver.tests.test_on import OnCase
from driver.tests.test_review_loop import same
from driver.tests.test_telegram_steer import mirrored
from driver.tests.test_telegram_stop import CHAT, gh_log, sent
from driver.tests.test_tree import MERGE, recorded

# The head the checks went green on, and one pushed after it.
H = "0123456789abcdef" * 2 + "01234567"
M = "fedcba9876543210" * 2 + "fedcba98"
NO_WAIT = "no pull request waits for your merge"
OTHER = "this driver takes /status, /stop, /note, /merge and /on"
MOVED = "not merged: #12 moved after its checks went green"


class TelegramMergeTest(OnCase, unittest.TestCase):
    build = merge_wait.MergeWaitTest.build
    wait = merge_wait.MergeWaitTest.wait
    gh_of = merge_wait.MergeWaitTest.gh_of
    on_sleep = merge_wait.MergeWaitTest.on_sleep
    serve = telegram_stop.TelegramStopTest.serve
    gate = telegram_stop.TelegramStopTest.gate
    date = telegram_stop.TelegramStopTest.date
    popen = telegram_stop.TelegramStopTest.popen
    ended = telegram_stop.TelegramStopTest.ended
    session = telegram_status.TelegramStatusTest.session
    steered = steer.TelegramSteerTest.steered

    def setUp(self):
        # Imported here, as in test_merge_wait; the lock's started as in test_telegram_steer.
        self.loop = importlib.import_module("driver.loop")
        self.read_facts = merge_wait.run_steps().read_facts
        self.started = None

    def bot(self, text, gate=None):
        # The in-process wait's bot, holding one command dated a second after the run's start, handed
        # out once gate() is true (from the first read when no gate). Returns the fake and the date.
        now = int(time.time())
        fake = FakeTelegram(
            [update(10, CHAT, text, now + 1)], gates=None if gate is None else {10: gate}
        ).start()
        self.addCleanup(fake.stop)
        self.args.telegram = {"token": "123:secret", "chat_id": CHAT, "api": fake.api}
        self.args.started = now
        Path(self.args.state, "quiet").write_bytes(b"")
        return fake, now + 1

    def told(self, fake, date):
        # The `Telegram ` comments on the run's issue 7, each by the short name of the outcome of this
        # /merge's mirror, and the answers' texts by the same names, so that a failure line is short.
        bodies = []
        if (self.root / "gh" / "bodies.jsonl").exists():
            bodies = [
                record["body"]
                for record in read_bodies(self.root / "gh")
                if record["args"][:3] == ["issue", "comment", "7"]
                and record["body"].startswith("Telegram ")
            ]
        prefix = mirrored("/merge", date, "")
        outcomes = [b.removeprefix(prefix) if b.startswith(prefix) else "another" for b in bodies]
        names = {f"merged #12 at {H[:7]}": "merged", MOVED: "moved", NO_WAIT: "no wait"}
        texts = [body["text"] for body in sent(fake)]
        return steer.named(outcomes, names), steer.named(texts, names)

    def merged_by(self):
        # The `by` of each `merged` line for #12 in the run log, None when it has none.
        path = self.root / "state" / "run.jsonl"
        if not path.exists():
            return []
        records = [json.loads(line) for line in path.read_bytes().decode("utf-8").splitlines()]
        return [r.get("by") for r in records if r.get("event") == "merged" and r.get("pr") == 12]

    def test_merge_counts_as_the_maintainers(self):
        # C24.7: level 2 counts a telegram merge; a level 3 span holding one does not count.
        records = container_merges(101, 3)
        self.assertEqual(records[-1]["event"], "merged")
        records[-1] = {**records[-1], "by": "telegram"}
        self.assertEqual(status.level_2_run(records), 3)
        spans, telegram, no_by = escape.phase_spans(), escape.phase_spans(), escape.phase_spans()
        self.assertEqual((telegram[6]["event"], telegram[6].get("by")), ("merged", "driver"))
        telegram[6]["by"] = "telegram"
        del no_by[6]["by"]
        # The newer span decides: with its merge not the driver's, the count is not that of all held.
        self.assertNotEqual(status.level_3_run(spans, ()), status.level_3_run(no_by, ()))
        if status.level_3_run(telegram, ()) != status.level_3_run(no_by, ()):
            self.fail("telegram merge counted")

    def test_merge_the_waited_pr(self):
        # C24.8: the /merge read at the poll after the path check passed merges at the green's head.
        with self.subTest("head unchanged"):
            self.build([view("OPEN", head=H), view("MERGED", head=H)])
            opened = []
            fake, date = self.bot("/merge", gate=lambda: bool(opened))
            with self.on_sleep(lambda: opened.append(True)):
                result = self.wait()
            merge = ["pr", "merge", "12", "--merge", "--match-head-commit", H]
            same(
                self,
                {
                    "result": result,
                    "merges": [call == merge for call in self.gh_of("pr", "merge")],
                    "views": len(self.gh_of("pr", "view")),
                    "by": self.merged_by(),
                    "told": self.told(fake, date),
                    "main pulled": recorded(self.root) == MERGE,
                    "evidence": self.gh_of("run", "list") != [],
                },
                {
                    "result": (None, 0),
                    "merges": [True],
                    "views": 2,
                    "by": ["telegram"],
                    "told": (["merged"], ["merged"]),
                    "main pulled": True,
                    "evidence": True,
                },
            )

        with self.subTest("head moved after the green"):
            # Read 1 gives H, read 2 gives M; the /merge is read at poll 3, then read 3 gives CLOSED.
            self.build([view("OPEN", head=H), view("OPEN", head=M), view("CLOSED")])
            sleeps = []

            def slept(poll):
                sleeps.append(poll)
                if len(sleeps) > 5:
                    raise AssertionError("the wait did not end on the closed pull request")

            fake, date = self.bot("/merge", gate=lambda: len(sleeps) >= 2)
            with mock.patch.object(self.loop, "sleep", side_effect=slept):
                result = self.wait()
            same(
                self,
                {
                    "result": result,
                    "merges": len(self.gh_of("pr", "merge")),
                    "views": len(self.gh_of("pr", "view")),
                    "told": self.told(fake, date),
                    "left": "waited" in self.record,
                },
                {
                    "result": ("park: #12 was closed without a merge", 1),
                    "merges": 0,
                    "views": 3,
                    "told": (["moved"], ["moved"]),
                    "left": False,
                },
            )

    def test_merge_only_when_waited(self):
        # C24.9: with nothing waited, a /merge merges nothing and is answered and mirrored so.
        with self.subTest("during a session"):
            code, folder, number, bodies, texts = self.steered(
                [(10, "/merge"), (11, "/merge now")], 2
            )
            self.assertIsNotNone(number)
            self.assertIsNotNone(self.date())
            merges = [call for call in gh_log(folder) if call[:2] == ["pr", "merge"]]
            same(
                self,
                {
                    "mirrors": [
                        body == mirrored("/merge", self.date(), NO_WAIT) for body in bodies
                    ],
                    "answers": steer.named(texts, {NO_WAIT: "no wait", OTHER: "other text"}),
                    "merges": len(merges),
                    "code": code,
                },
                {"mirrors": [True], "answers": ["no wait", "other text"], "merges": 0, "code": 0},
            )

        with self.subTest("at the poll of a gated pull request"):
            # read_switches runs before read(): the /merge is read before the path check parks.
            self.build([view("OPEN", paths=["docs/kit.md"], head=H)])
            fake, date = self.bot("/merge")
            with self.on_sleep(lambda: None):
                result = self.wait(("docs/",))
            same(
                self,
                {
                    "result": result,
                    "merges": len(self.gh_of("pr", "merge")),
                    "told": self.told(fake, date),
                },
                {
                    "result": ("park: #12 touches a human-only path: `docs/kit.md`", 1),
                    "merges": 0,
                    "told": (["no wait"], ["no wait"]),
                },
            )

        with self.subTest("between steps"):
            # The call `on` makes between steps: no merge wait, so nothing waits.
            self.build([view("OPEN", head=H)])
            fake, date = self.bot("/merge")
            switches = self.loop.read_switches(self.args, self.project, self.record)
            same(
                self,
                {
                    "switches": switches,
                    "merges": len(self.gh_of("pr", "merge")),
                    "told": self.told(fake, date),
                },
                {"switches": (None, None, None), "merges": 0, "told": (["no wait"], ["no wait"])},
            )


if __name__ == "__main__":
    unittest.main()
