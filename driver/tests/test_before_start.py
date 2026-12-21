"""A stop waiting when a step is about to start (C25.7): `on` reads the switches once more after the
project's read and before a session starts, the bot alone on a run's first pass, and --once reads the
bot right after ready(), so a /stop or a STOP issue found there halts with no session started. The
fake server of tests/fake_telegram.py holds the /stop back until the project's spec-drift.py has been
read for step 2 (the window). The harnesses are those of tests/test_on.py, tests/test_telegram_stop.py
and tests/test_phase_audit.py, borrowed, not inherited. No compared value holds a path or a pid."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_phase_audit as phase_audit
from driver.tests import test_telegram_stop as telegram_stop
from driver.tests.fake_audit import reply
from driver.tests.test_dry_run import drift_of, git
from driver.tests.test_on import DRIFT_FILE_SCRIPT, SECOND, OnCase
from driver.tests.test_once import DASHED
from driver.tests.test_once_stop import STOP_ISSUE
from driver.tests.test_review_loop import same
from driver.tests.test_telegram_stop import (
    CHAT,
    HALTED,
    NOTHING_MORE,
    halt_reason,
    issue_state,
    reported_then_mirrored,
    run_issue,
    sent,
)

# The project's spec-drift.py: the drift from drift.json, and, the first time it is read after step 1
# merged and its evidence run was read (a `run list` after a `pr view` in the fake gh's log), the
# window file the fake server's gate waits on; with <folder>/add-stop-issue, the STOP issue #9 too.
WINDOW_SCRIPT = (
    DRIFT_FILE_SCRIPT
    + f"""import json

folder = Path(__file__).resolve().parents[2]
calls_file = folder / "gh" / "calls.jsonl"
calls = []
if calls_file.exists():
    calls = [json.loads(line) for line in calls_file.read_bytes().decode("utf-8").splitlines()]
views = [i for i, call in enumerate(calls) if call[:2] == ["pr", "view"]]
merged = bool(views) and any(call[:2] == ["run", "list"] for call in calls[views[0] + 1 :])
if merged and not (folder / "window").exists():
    if (folder / "add-stop-issue").exists():
        gh_file = folder / "gh" / "fake.json"
        gh_spec = json.loads(gh_file.read_bytes())
        gh_spec["issues"].append({json.dumps(STOP_ISSUE)})
        gh_file.write_bytes(json.dumps(gh_spec).encode("utf-8"))
    (folder / "window").write_bytes(b"")
"""
)
# Run by the fake claude in step 1's session: the merge moves main on to step 2.
TO_SECOND = (
    f"text = {json.dumps(drift_of(SECOND))!r}\n"
    '(folder.parent / "drift.json").write_bytes(text.encode("utf-8"))\n'
)
FIRST_ANSWER = f"{HALTED} (no run's issue to mirror on)"


def records(state):
    path = Path(state) / "run.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_bytes().decode("utf-8").splitlines()]


def starts(state, step=None, prefix=None):
    # The run log's start lines, of one step or one prefix when given.
    return [
        r
        for r in records(state)
        if r.get("event") == "start"
        and (step is None or r.get("step") == step)
        and (prefix is None or r.get("prefix") == prefix)
    ]


def branches(project):
    # The checkout's current branch, and every local branch's name, sorted.
    head = git(project, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    names = git(project, "branch", "--list", "--format=%(refname:short)").stdout.split()
    return head, sorted(names)


class BeforeStartTest(OnCase, unittest.TestCase):
    # Borrowed, not inherited: a subclass would run every test of their classes again.
    serve = telegram_stop.TelegramStopTest.serve
    gate = telegram_stop.TelegramStopTest.gate
    date = telegram_stop.TelegramStopTest.date
    audit_build = phase_audit.PhaseAuditTest.build
    run_driver = phase_audit.PhaseAuditTest.run_driver

    def setUp(self):
        # The lock's started, kept when a gate first opens: the lock is gone once the run ends.
        self.started = None

    def window(self, name):
        # Two steps: step 1's session moves the drift to SECOND, and the window opens at the
        # project's read for step 2.
        self.build(name, script=WINDOW_SCRIPT, do=TO_SECOND)
        (self.folder / "drift.json").write_bytes(json.dumps(drift_of(DASHED)).encode("utf-8"))
        (self.state / "quiet").write_bytes(b"")

    def once(self, flags):
        done = subprocess.run(
            [sys.executable, str(self.copy / "run-steps.py"), "--once", *flags],
            capture_output=True,
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=120,
        )
        return done.returncode, done.stdout.decode("utf-8")

    def clear(self):
        subprocess.run(
            [sys.executable, str(self.copy / "run-steps.py"), "clear", "--state", str(self.state)],
            capture_output=True,
            check=False,
            timeout=60,
        )

    def test_stop_before_the_next_step(self):
        self.window("next_step")
        fake = self.serve(
            self.folder,
            self.state,
            self.folder / "driver.json",
            [(10, "/stop")],
            test=lambda: (self.folder / "window").exists(),
        )
        code, out, _ = self.on()
        number = run_issue(self.folder)
        found = (
            len(starts(self.state, step=SECOND)),
            halt_reason(self.state),
            sent(fake),
            reported_then_mirrored(self.folder, number, self.date(), last=False),
            issue_state(self.folder, number),
            out.splitlines()[-1:],
            code,
            len(self.sessions()),
            branches(self.folder / "project"),
        )
        # After `clear`, a new `on` starts step 2 with no park; one step, so it does not loop on it.
        self.clear()
        config = self.folder / "driver.json"
        data = json.loads(config.read_bytes())
        data["steps_per_night"] = 1
        config.write_bytes(json.dumps(data).encode("utf-8"))
        _, again, _ = self.on()
        same(
            self,
            (
                *found,
                len(starts(self.state, step=SECOND)),
                [line for line in again.splitlines() if line.startswith("park:")],
            ),
            (
                0,
                "Telegram /stop",
                [{"chat_id": CHAT, "text": HALTED}],
                True,
                "closed",
                [NOTHING_MORE],
                1,
                1,
                ("main", ["main"]),
                1,
                [],
            ),
        )

    def test_stop_issue_before_the_next_step(self):
        self.window("stop_issue")
        (self.folder / "add-stop-issue").write_bytes(b"")
        code, out, _ = self.on()
        same(
            self,
            (
                len(starts(self.state, step=SECOND)),
                halt_reason(self.state),
                out.splitlines()[-1:],
                code,
            ),
            (0, "STOP issue #9", ["halt: the STOP issue #9 is open; nothing more starts"], 1),
        )

    def first(self, run):
        # A /stop waiting from the run's start, with no gate; run(flags) runs the driver.
        self.build(run.__name__)
        (self.state / "quiet").write_bytes(b"")
        fake = self.serve(self.folder, self.state, self.folder / "driver.json", [(10, "/stop")])
        code, out = run(self.flags)
        same(
            self,
            (
                starts(self.state),
                halt_reason(self.state),
                sent(fake),
                out.splitlines()[-1:],
                code,
                self.sessions(),
            ),
            (
                [],
                "Telegram /stop",
                [{"chat_id": CHAT, "text": FIRST_ANSWER}],
                [NOTHING_MORE],
                1,
                [],
            ),
        )

    def test_stop_before_the_first_step(self):
        def on(flags):
            code, out, _ = self.on()
            return code, out

        self.first(on)

    def test_stop_before_once(self):
        self.first(self.once)

    def test_stop_before_the_audit(self):
        found = {}
        for words in (("on", "--poll", "0.01", "--wait-minutes", "0.5"), ("--once",)):
            case = self.audit_build(f"audit_{words[0].strip('-')}", reply(phase_audit.REPORT))
            (case["state"] / "quiet").write_bytes(b"")
            self.serve(
                case["folder"], case["state"], case["folder"] / "driver.json", [(10, "/stop")]
            )
            code, _ = self.run_driver(case, *words)
            found[words[0]] = (
                len(starts(case["state"], prefix="audit")),
                halt_reason(case["state"]),
                code,
            )
        same(
            self,
            found,
            {"on": (0, "Telegram /stop", 1), "--once": (0, "Telegram /stop", 1)},
        )


if __name__ == "__main__":
    unittest.main()
