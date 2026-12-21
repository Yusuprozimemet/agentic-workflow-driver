"""The short /status on Telegram (Day 25, C25.12): status.short keeps the header and the last five
steps of `status`'s lines, and telegram.parts cuts a long text at line ends into messages Telegram
takes. A /status during a session is answered with the short lines in one message, and a /status all
with every line, in as many messages as it needs, each mirrored on the run's issue. The --once
harness is that of tests/test_telegram_status.py and the bot's helpers those of
tests/test_telegram_stop.py, borrowed, not inherited. The driver is a subprocess, so its progress
lines (the time a session has run) can differ from the test's read: those are compared by their
count, the steps and what follows them exactly. No compared value holds a path or a pid."""

import importlib
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_telegram_stop as telegram_stop
from driver.tests.test_dry_run import drift_of
from driver.tests.test_github import fake_gh
from driver.tests.test_on import OnCase
from driver.tests.test_once import DASHED
from driver.tests.test_once_halt import kill_left_over
from driver.tests.test_once_park_issues import build as once_build
from driver.tests.test_review_loop import same
from driver.tests.test_status import T1, encode, end, start
from driver.tests.test_telegram_status import WAITS_FOR_GO, answered
from driver.tests.test_telegram_stop import gets, halt_reason, issue_bodies, run_issue, sent

ALL = "/status all sends the full list"


def ended_steps(n, unended=0):
    # A run log of n ended steps and `unended` started ones with no end, as runlog writes them.
    records = []
    for i in range(1, n + 1):
        records += [start(f"s-{i}", f"Day 07 Track {i}", T1), end(f"s-{i}", "done", 0.5, 0)]
    for i in range(n + 1, n + unended + 1):
        records.append(start(f"s-{i}", f"Day 07 Track {i}", T1))
    return b"".join(encode(record) for record in records)


def split_at_steps(lines):
    # (the header's line count, the lines from the steps line on).
    i = next((k for k, line in enumerate(lines) if line.startswith("steps")), len(lines))
    return i, lines[i:]


def mirrored_all(date):
    return answered(date).replace("`/status`", "`/status all`")


class ShortStatusTest(OnCase, unittest.TestCase):
    serve = telegram_stop.TelegramStopTest.serve
    gate = telegram_stop.TelegramStopTest.gate
    date = telegram_stop.TelegramStopTest.date
    popen = telegram_stop.TelegramStopTest.popen
    ended = telegram_stop.TelegramStopTest.ended

    def setUp(self):
        # The lock's started, kept when a gate first opens: the lock is gone once the run ends.
        self.started = None

    def report(self, log):
        # report_lines' lines for a run log, read in-process with a fake gh that holds no issue.
        status = importlib.import_module("driver.status")
        folder = Path(tempfile.mkdtemp(dir=self.root))
        (folder / "gh").mkdir()
        (folder / "project").mkdir()
        (folder / "state").mkdir()
        (folder / "state" / "run.jsonl").write_bytes(log)
        gh = fake_gh(folder / "gh", issues=[])
        return status.report_lines(str(folder / "project"), gh, str(folder / "state"))[0]

    def answered_once(self, fake):
        # True once the fake server got a sendMessage and a getUpdates after the last one: the poll
        # that answered has ended, every piece sent. At most 30 s.
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            with fake.lock:
                names = [name for _, name, _, _ in fake.requests]
            if "sendMessage" in names:
                last = len(names) - 1 - names[::-1].index("sendMessage")
                if "getUpdates" in names[last:]:
                    return True
            time.sleep(0.05)
        return False

    def during_a_session(self, log, text):
        # A --once run whose session waits for `go`, with the run log `log` planted before it and
        # `text` handed out at the session's poll. Returns (sendMessage texts, report_lines' lines read
        # while the session still ran, the driver's exit code, the folder).
        status = importlib.import_module("driver.status")
        folder = Path(tempfile.mkdtemp(dir=self.root))
        self.flags = once_build(folder, drift=drift_of(DASHED), do=WAITS_FOR_GO)
        state = folder / "state"
        state.mkdir(exist_ok=True)
        (state / "run.jsonl").write_bytes(log)
        (state / "quiet").write_bytes(b"")
        # Handed out at the second read: the first is the one before the session, with no run's issue.
        fake = self.serve(
            folder, state, folder / "driver.json", [(10, text)], test=lambda: gets(fake) >= 2
        )
        driver = self.popen([*self.flags, "--poll", "0.05"])
        self.addCleanup(kill_left_over, folder / "claude")
        self.answered_once(fake)
        gh = self.flags[self.flags.index("--gh") + 1]
        lines = status.report_lines(str(folder / "project"), gh, str(state))[0]
        (folder / "claude" / "go").write_bytes(b"")
        self.ended(driver, 60)
        return [body["text"] for body in sent(fake)], lines, driver.returncode, folder

    def test_short_lines(self):
        # C25.12: the header, `steps: the last 5 of 8`, the last five and the last line; five steps
        # whole; `steps: none` and a report with no steps line as they are.
        status = importlib.import_module("driver.status")
        telegram = importlib.import_module("driver.telegram")
        eight = self.report(ended_steps(7, unended=1))
        five = self.report(ended_steps(5))
        got = {
            "eight": status.short(eight),
            "five": status.short(five),
            "none": status.short(["mode: off", "steps: none", "parks by reason: none"]),
            "unread": status.short(["mode: off", "in progress: unknown", "run log: torn"]),
        }
        self.assertIn("steps:", eight)
        self.assertIn("steps:", five)
        i, j = eight.index("steps:"), five.index("steps:")
        steps = [line for line in eight[i + 1 :] if line.startswith("  ")]
        fives = [line for line in five[j + 1 :] if line.startswith("  ")]
        self.assertEqual((len(steps), len(fives)), (8, 5))
        text = "\n".join(f"line {n:03} " + "x" * 50 for n in range(120))
        pieces = telegram.parts(text)
        whole = [line for piece in pieces for line in piece.split("\n")]
        same(
            self,
            {
                **got,
                "pieces": len(pieces) > 1,
                "within": all(len(piece) <= 4096 for piece in pieces),
                "lines": whole == text.split("\n"),
                "joined": "\n".join(pieces) == text,
            },
            {
                "eight": [*eight[:i], "steps: the last 5 of 8", *steps[-5:], ALL],
                "five": five[: j + 6],
                "none": ["mode: off", "steps: none"],
                "unread": ["mode: off", "in progress: unknown", "run log: torn"],
                "pieces": True,
                "within": True,
                "lines": True,
                "joined": True,
            },
        )

    def test_status_is_short(self):
        # C25.12: a /status during a session with seven ended steps is the short lines, one message,
        # mirrored as answered; the session goes on to its end.
        status = importlib.import_module("driver.status")
        texts, lines, code, folder = self.during_a_session(ended_steps(7), "/status")
        short = status.short(lines)
        got = texts[0].split("\n") if texts else []
        header, steps = split_at_steps(got)
        number = run_issue(folder)
        same(
            self,
            {
                "messages": len(texts),
                "header": header,
                "steps": steps,
                "first": steps[0] if steps else None,
                "mirror": issue_bodies(folder, number).count(answered(self.date())),
                "end": (code, halt_reason(folder / "state")),
            },
            {
                "messages": 1,
                "header": split_at_steps(short)[0],
                "steps": split_at_steps(short)[1],
                "first": "steps: the last 5 of 8",
                "mirror": 1,
                "end": (0, None),
            },
        )

    def test_status_all_is_whole(self):
        # C25.12: a /status all with 120 steps is every line, in more than one message, each within
        # Telegram's limit and ending at a line's end; mirrored once as `/status all`.
        status = importlib.import_module("driver.status")
        texts, lines, code, folder = self.during_a_session(ended_steps(120), "/status all")
        short = status.short(lines)
        got = "\n".join(texts).split("\n")
        header, rest = split_at_steps(got)
        whole = set(lines)
        number = run_issue(folder)
        same(
            self,
            {
                "messages": len(texts) > 1,
                "within": all(len(text) <= 4096 for text in texts),
                "line ends": all(text.split("\n")[-1] in whole for text in texts),
                "header": header,
                "lines": rest,
                "not short": got != short,
                "mirror": issue_bodies(folder, number).count(mirrored_all(self.date())),
                "end": (code, halt_reason(folder / "state")),
            },
            {
                "messages": True,
                "within": True,
                "line ends": True,
                "header": split_at_steps(lines)[0],
                "lines": split_at_steps(lines)[1],
                "not short": True,
                "mirror": 1,
                "end": (0, None),
            },
        )


if __name__ == "__main__":
    unittest.main()
