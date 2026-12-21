"""What a stop leaves (Day 25, C25.9, C25.10): the stopped session's end line, written before the
kill; and at the next start one park, which names the command that removes a branch of the step the
stop left with nothing of its own, a command the driver does not run. The harnesses are borrowed from
tests/test_telegram_stop.py and tests/test_phase_audit.py, not inherited, so that their tests do not
run twice. No compared value holds a path, a pid or a session's id."""

import contextlib
import importlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_phase_audit as phase_audit
from driver.tests import test_telegram_stop as telegram_stop
from driver.tests.fake_telegram import FakeTelegram
from driver.tests.test_dry_run import commit_file, drift_of, git
from driver.tests.test_once import DASHED, driver_copy, once
from driver.tests.test_once_halt import SESSION, kill_left_over
from driver.tests.test_once_park_issues import CLOSE, build, created_bodies, parked_issues
from driver.tests.test_once_stop import STOPPED, read_spec, write_spec
from driver.tests.test_review_loop import same
from driver.tests.test_status import T1, T2, encode, end, start
from driver.tests.test_telegram_stop import CHAT, bot_file, issue_bodies, name_bot, sent

TRACK_B = "Day 01 Track B: C01.1–C01.3"
BRANCH = "day-01/track-b-x"
ON_BRANCH = f"park: the project is on {BRANCH}, not on main"
BESIDE = f"park: a branch of this step exists: {BRANCH}"
COMMAND = f"git switch main; git branch -d {BRANCH}"
COMMENT = (
    f"The branch {BRANCH} holds no commit of its own and the tree is clean. To remove it, at the PC,"
    f" in the project's folder:\n\n    {COMMAND}"
)
TELEGRAM_STOPPED = "halt: Telegram /stop; the session is stopped"
VERDICT = "audit: Phase 1, verdict: no plan change"
GIT_SUB = re.compile(r"trace: built-in: git (\S+)")


def records(state):
    # The run log's records, read as bytes; none when there is no log yet.
    path = Path(state, "run.jsonl")
    text = path.read_bytes().decode("utf-8") if path.exists() else ""
    return [json.loads(line) for line in text.splitlines()]


def events(state):
    return [record.get("event") for record in records(state)]


def session_log(session, prefix, step, outcome=STOPPED, ended=True):
    # A session's start, pid and, when ended, its end line, as runlog writes them; a stop's end has
    # no cost.
    lines = [
        {**start(session, step, T1), "prefix": prefix},
        {"event": "pid", "at": T1, "session": session, "pid": 999999, "started": T1},
        end(session, outcome, None if outcome == STOPPED else 0.5, 0, at=T2),
    ]
    return lines[: 3 if ended else 2]


def log_bytes(lines):
    return b"".join(encode(line) for line in lines)


def git_commands(trace):
    # The sub-commands of the git commands the trace names, sorted; only `built-in:` lines are read,
    # as the folders' names may hold any word.
    if not trace.exists():
        return []
    text = trace.read_bytes().decode("utf-8", errors="replace")
    return sorted({match.group(1) for match in GIT_SUB.finditer(text)})


def buttons(n):
    pairs = (("close", "close"), ("close and on", "on"))
    return {"inline_keyboard": [[{"text": t, "callback_data": f"{c}:{n}"} for t, c in pairs]]}


def on_branch(project):
    git(project, "switch", "-c", BRANCH)


class StopLeavesTest(unittest.TestCase):
    serve = telegram_stop.TelegramStopTest.serve
    gate = telegram_stop.TelegramStopTest.gate
    popen = telegram_stop.TelegramStopTest.popen
    ended = telegram_stop.TelegramStopTest.ended
    status = phase_audit.PhaseAuditStatusTest.status

    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        cls.copy = driver_copy(cls.root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def setUp(self):
        # The lock's started, kept by the borrowed gate when it first opens.
        self.started = None

    def test_telegram_stop_writes_the_end(self):
        status = importlib.import_module("driver.status")
        runlog = importlib.import_module("driver.runlog")
        folder = Path(tempfile.mkdtemp(dir=self.root))
        flags = build(folder, drift=drift_of(DASHED), do=SESSION)
        state = folder / "state"
        pids = folder / "claude" / "pids"
        # The /stop is handed out only once the session runs: one read before it would halt first.
        self.serve(folder, state, folder / "driver.json", [(10, "/stop")], test=pids.exists)
        driver = self.popen([*flags, "--poll", "0.5"])
        self.addCleanup(kill_left_over, folder / "claude")
        self.ended(driver, 60)
        log = records(state)
        self.assertEqual([record.get("event") for record in log], ["start", "pid", "end"])
        session = log[0].get("session")
        end = [log[-1].get(key) for key in ("outcome", "cost_usd", "denials")]
        same_session = log[-1].get("session") == session
        self.assertEqual((same_session, end), (True, [TELEGRAM_STOPPED, None, 0]))
        text = Path(state, "switches.jsonl").read_bytes().decode("utf-8")
        halts = [json.loads(line) for line in text.splitlines()]
        named = [
            (h.get("event"), h.get("command"), h.get("outcome"))
            if h.get("event") == "telegram"
            else (
                h.get("event"),
                h.get("why"),
                "<uuid>" if h.get("session") == session else "<another>",
            )
            for h in halts
        ]
        self.assertEqual(
            named,
            [("halt", "Telegram /stop", "<uuid>"), ("telegram", "/stop", "halted: Telegram /stop")],
        )
        # The next start names no open session, and status prints the stop's outcome for the step.
        self.assertEqual(runlog.open_session(str(state), "day-01/track-a"), (None, None))
        gh = flags[flags.index("--gh") + 1]
        lines, _, _, _ = status.report_lines(str(folder / "project"), gh, str(state))
        outcomes = [
            line.split(f" {DASHED}: ", 1)[1].split(", $", 1)[0]
            for line in lines
            if f" {DASHED}: " in line
        ]
        self.assertEqual(outcomes, [TELEGRAM_STOPPED])

    def test_end_is_written_before_the_kill(self):
        once_module = importlib.import_module("driver.once")
        state = Path(tempfile.mkdtemp(dir=self.root))
        # Only the start and pid lines: the end line is the stop's to write.
        log = session_log("s-stop", "day-01/track-a", DASHED, ended=False)
        (state / "run.jsonl").write_bytes(log_bytes(log))
        seen = []
        real_run = subprocess.run

        def run(argv, *a, **k):
            # On Windows the kill is taskkill: the run log's events at that moment, and no kill.
            if argv[:1] == ["taskkill"]:
                seen.append(events(state))
                return subprocess.CompletedProcess(argv, 0)
            return real_run(argv, *a, **k)

        args = SimpleNamespace(state=str(state), gh="gh", docker="docker", telegram=None)
        proc = SimpleNamespace(pid=1, wait=lambda: 0)
        record = {"step": DASHED, "session": "s-stop"}
        with (
            mock.patch.object(subprocess, "run", side_effect=run),
            mock.patch.object(
                os, "killpg", create=True, side_effect=lambda *a: seen.append(events(state))
            ),
            mock.patch.object(os, "getpgid", create=True, return_value=0),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            once_module.stop_session(proc, args, str(state), None, record, 9)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0], ["start", "pid", "end"])

    def test_a_stopped_audit_is_not_counted(self):
        ended = session_log("a1", "audit", DASHED, VERDICT)
        lines = []
        for name, log in (("with", ended + session_log("a2", "audit", DASHED)), ("without", ended)):
            folder = Path(tempfile.mkdtemp(dir=self.root)) / name
            folder.mkdir()
            done = self.status(folder, log)
            lines.append([x for x in done.stdout.splitlines() if x.startswith("phase-end audits")])
        # Compared as bools, so that a failure's line stays short.
        count = "phase-end audits: 1 (1 no plan change, 0 plan change, 0 no verdict)"
        self.assertEqual((lines[0] == lines[1], lines[1] == [count]), (True, True))

    def parked(self, setup, comment_code=0):
        # One --once on a project left as setup leaves it, with a bot holding no update and git's trace
        # on; returns (exit code, stdout's lines, stderr, the folder, the fake server, git's commands).
        folder = Path(tempfile.mkdtemp(dir=self.root))

        def prepared(project, state):
            state.mkdir(exist_ok=True)
            # Quiet: the park's message is the only one sent.
            (state / "quiet").write_bytes(b"")
            (state / "run.jsonl").write_bytes(
                log_bytes(session_log("s", "day-01/track-b", TRACK_B))
            )
            setup(project)

        flags = build(folder, drift=drift_of(TRACK_B), prs=(), setup=prepared)
        if comment_code:
            spec = read_spec(folder)
            spec["comment_code"] = comment_code
            write_spec(folder, spec)
        fake = FakeTelegram()
        fake.start()
        self.addCleanup(fake.stop)
        name_bot(folder / "driver.json", bot_file(folder, fake.api))
        trace = folder / "git-trace.txt"
        with mock.patch.dict(os.environ, {"GIT_TRACE": str(trace)}):
            code, out, err = once(self.copy, *flags)
        return code, out.splitlines(), err, folder, fake, git_commands(trace)

    def park(self, folder):
        # The one park's issue number and whether its body is C07.15's, with the closing sentence.
        parks = parked_issues(folder)
        self.assertEqual(len(parks), 1)
        bodies = [body for body in created_bodies(folder) if CLOSE in body]
        return parks[0]["number"], len(bodies) == 1

    def named(self, setup, line):
        code, lines, _, folder, fake, commands = self.parked(setup)
        number, body = self.park(folder)
        # Each field a short value, so that a failure names the field and not a long text cut short.
        same(
            self,
            (
                code,
                lines[-1:],
                body,
                [text == COMMENT for text in issue_bodies(folder, number)],
                [m.get("text", "").split("\n") for m in sent(fake)],
                [(m.get("chat_id"), m.get("reply_markup") == buttons(number)) for m in sent(fake)],
                [c for c in commands if c in ("switch", "branch")],
            ),
            (
                1,
                [line],
                True,
                [True],
                [[line, f"#{number}", f"at the PC first: {COMMAND}"]],
                [(CHAT, True)],
                [],
            ),
        )
        return commands

    def test_one_park_names_the_command(self):
        self.named(on_branch, ON_BRANCH)

    def test_on_main_beside_the_branch(self):
        def beside(project):
            git(project, "branch", BRANCH)

        self.named(beside, BESIDE)

    def test_no_command_when_work_is_there(self):
        def own_commit(project):
            git(project, "switch", "-c", BRANCH)
            commit_file(project, "work.txt")

        def on_remote(project):
            git(project, "switch", "-c", BRANCH)
            git(project, "push", "origin", BRANCH)

        def other(project):
            # The step's branch stays beside, so that the tree is not moved to main.
            git(project, "branch", BRANCH)
            git(project, "switch", "-c", "day-09/other")

        def dirty(project):
            git(project, "switch", "-c", BRANCH)
            (project / "stray.txt").write_bytes(b"x\n")

        cases = (
            ("own commit", own_commit, ON_BRANCH),
            ("on the remote", on_remote, ON_BRANCH),
            ("not the step's", other, "park: the project is on day-09/other, not on main"),
            ("dirty", dirty, "park: the project's tree is not clean (1 paths)"),
        )
        for name, setup, line in cases:
            with self.subTest(name):
                code, lines, _, folder, fake, _ = self.parked(setup)
                number, body = self.park(folder)
                self.assertEqual((code, lines[-1:], body), (1, [line], True))
                self.assertEqual(len(issue_bodies(folder, number)), 0, "comments on the park")
                self.assertEqual([m.get("text") for m in sent(fake)], [f"{line}\n#{number}"])

        with self.subTest("comment fails"):
            code, lines, err, folder, fake, _ = self.parked(on_branch, comment_code=1)
            failed = "cannot comment on the park's issue: gh issue comment exited 1"
            self.assertEqual((code, lines[-1:], failed in err.splitlines()), (1, [ON_BRANCH], True))
            # The park stays as it is: its one issue, C07.15's body, and the message of three lines.
            number, body = self.park(folder)
            self.assertTrue(body)
            texts = [m.get("text", "").split("\n") for m in sent(fake)]
            self.assertEqual(texts, [[ON_BRANCH, f"#{number}", f"at the PC first: {COMMAND}"]])
