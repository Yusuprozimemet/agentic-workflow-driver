"""The maintainer's /stop to the bot (Day 23, C23.10 to C23.12): read at a session's poll, between
steps and in the waits, it halts as a STOP issue does but names Telegram, reports on the run's issue,
mirrors the command there and answers once. The fake server of tests/fake_telegram.py hands the /stop
out only from a moment of the run on (its gates). The harnesses are those of tests/test_box_kill.py,
tests/test_on.py, tests/test_wait.py, tests/test_once_stop.py and tests/test_phase_audit.py, borrowed,
not inherited, so that their tests do not run twice. No compared value holds a path or a pid."""

import importlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_box_preflight as preflight
from driver.tests import test_box_session as box_session
from driver.tests import test_phase_audit as phase_audit
from driver.tests import test_wait as wait
from driver.tests.fake_audit import reply
from driver.tests.fake_docker import docker_calls
from driver.tests.fake_telegram import FakeTelegram, update
from driver.tests.test_dry_run import drift_of
from driver.tests.test_github import read_bodies, read_calls
from driver.tests.test_halt import stop
from driver.tests.test_merge_wait import view
from driver.tests.test_on import OnCase
from driver.tests.test_once import DASHED
from driver.tests.test_once_halt import SESSION, close_pipes, kill_left_over
from driver.tests.test_once_park_issues import build as once_build
from driver.tests.test_once_stop import STOP_ISSUE, read_spec, write_spec
from driver.tests.test_review_loop import same

CHAT = 42
STOPPED = "halt: Telegram /stop; the session is stopped"
NOTHING_MORE = "halt: Telegram /stop; nothing more starts"
HALTED = "halted: Telegram /stop"
# Run by the fake claude inside a session: every issue call of the fake gh fails from here until the
# kill ends the session. Only a session no kill ends (the red path) puts the issue calls back, after
# 30 s. It never resets on the halt file: that is written before the report and the mirror.
FAILS_UNTIL_KILLED = """import time
gh_file = folder.parent / "gh" / "fake.json"
gh_spec = json.loads(gh_file.read_bytes())
gh_spec["issue_code"] = 1
gh_file.write_bytes(json.dumps(gh_spec).encode("utf-8"))
with open(folder / "pids", "a") as f:
    f.write(f"{os.getpid()}\\n")
    f.flush()
time.sleep(30)
gh_spec = json.loads(gh_file.read_bytes())
gh_spec["issue_code"] = 0
gh_file.write_bytes(json.dumps(gh_spec).encode("utf-8"))
"""


def bot_file(folder, api):
    # The bot's file beside the case's driver.json: outside the project, the state and <home>/driver.
    path = Path(folder) / "bot.json"
    body = {"token": "123:secret", "chat_id": CHAT, "api": api}
    path.write_bytes(json.dumps(body).encode("utf-8"))
    return path


def name_bot(config, bot):
    # driver.json names the bot's file by its absolute path.
    data = json.loads(Path(config).read_bytes())
    data["telegram"] = str(bot)
    Path(config).write_bytes(json.dumps(data).encode("utf-8"))


def halt_reason(state):
    # The halt file's text after `halted at <stamp>: `, or None when there is no halt file.
    path = Path(state, "halt")
    if not path.exists():
        return None
    return path.read_bytes().decode("utf-8").partition(": ")[2]


def sent(fake):
    # The bodies of the fake server's sendMessage requests, in order.
    with fake.lock:
        return [body for _, name, _, body in fake.requests if name == "sendMessage"]


def gets(fake):
    with fake.lock:
        return sum(name == "getUpdates" for _, name, _, _ in fake.requests)


def mirror(date):
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(date))
    return f"Telegram `/stop` from the maintainer, sent {stamp}: halted"


def run_issue(folder):
    # The run's issue the driver opened, or None when the fake gh holds none.
    numbers = [
        i["number"] for i in read_spec(folder)["issues"] if i["title"].startswith("Driver run")
    ]
    return numbers[0] if len(numbers) == 1 else None


def issue_bodies(folder, number):
    # The bodies of the fake gh's `issue comment <number>` calls, in order.
    if not (Path(folder) / "gh" / "bodies.jsonl").exists():
        return []
    return [
        record["body"]
        for record in read_bodies(Path(folder) / "gh")
        if record["args"][:3] == ["issue", "comment", str(number)]
    ]


def gh_log(folder):
    if not (Path(folder) / "gh" / "calls.jsonl").exists():
        return []
    return read_calls(Path(folder) / "gh")


def reported_then_mirrored(folder, number, date, last=True):
    # The run's issue got the halt's report and was closed, then the mirror was posted, once. With
    # last, the mirror is the issue's last comment: `on`'s finish closes the issue again after it.
    if number is None or date is None:
        return False
    calls = gh_log(folder)
    closes = [i for i, call in enumerate(calls) if call[:3] == ["issue", "close", str(number)]]
    comments = [i for i, call in enumerate(calls) if call[:3] == ["issue", "comment", str(number)]]
    bodies = issue_bodies(folder, number)
    if not closes or len(comments) != len(bodies) or mirror(date) not in bodies:
        return False
    at = bodies.index(mirror(date))
    return (
        comments[at] > closes[0]
        and bodies.count(mirror(date)) == 1
        and any(body.startswith("halted at ") for body in bodies[:at])
        and (not last or at == len(bodies) - 1)
    )


def issue_state(folder, number):
    states = [i["state"] for i in read_spec(folder)["issues"] if i["number"] == number]
    return states[0] if len(states) == 1 else None


class TelegramStopTest(OnCase, unittest.TestCase):
    # The runner and the case builders are borrowed, not inherited: a subclass would run every
    # test of their classes again.
    run_steps = preflight.BoxPreflightTest.run_steps
    box = box_session.BoxSessionTest.box
    hidden = box_session.BoxSessionTest.hidden
    wait_build = wait.WaitTest.build
    on_sleep = wait.WaitTest.on_sleep
    audit_build = phase_audit.PhaseAuditTest.build

    def setUp(self):
        # The lock's started, kept when a gate first opens: the lock is gone once the run ends.
        self.started = None

    def serve(self, folder, state, config, updates, test=None, mode=None):
        # A fake server holding the updates (id, text), dated a second after the run's start, each
        # handed out once test() is true; the bot's file names it, and driver.json the file.
        fake = FakeTelegram(
            [update(i, CHAT, text, {"after_started": 1}) for i, text in updates],
            mode=mode,
            state=str(state),
            gates={i: self.gate(fake_of=lambda: fake, test=test) for i, _ in updates}
            if test
            else None,
        )
        fake.start()
        self.addCleanup(fake.stop)
        name_bot(config, bot_file(folder, fake.api))
        return fake

    def gate(self, fake_of, test):
        def opened():
            if not test():
                return False
            if self.started is None:
                self.started = fake_of().started()
            return True

        return opened

    def date(self):
        return None if self.started is None else self.started + 1

    def popen(self, flags):
        driver = subprocess.Popen(
            [sys.executable, str(self.copy / "run-steps.py"), "--once", *flags],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        # Registered first, so the pipes close after the driver is stopped.
        self.addCleanup(close_pipes, driver)
        self.addCleanup(stop, driver)
        return driver

    def ended(self, driver, seconds):
        # The driver's stdout lines; a driver still running after `seconds` is stopped, and the
        # test's assertions say what it did not do.
        try:
            out, _ = driver.communicate(timeout=seconds)
        except subprocess.TimeoutExpired:
            stop(driver)
            return []
        return out.decode("utf-8").splitlines()

    def after_first_view(self, verb=None):
        # True once the fake gh's log holds a `pr view`, and, given a verb, that verb after the first.
        calls = gh_log(self.folder)
        views = [i for i, call in enumerate(calls) if call[:2] == ["pr", "view"]]
        if not views:
            return False
        return verb is None or any(call[:2] == verb for call in calls[views[0] + 1 :])

    def test_stop_during_a_session(self):
        # C23.10: the /stop at the second poll, a /status after it in the same read.
        U = box_session.U
        self.box(
            "session",
            run=[{"tail": ["--session-id", U], "until_kill": f"driver-{U}", "code": 137}],
        )
        (self.state / "quiet").write_bytes(b"")
        self.flags = [*self.flags, "--session-minutes", "5", "--poll", "0.05"]
        fake = self.serve(
            self.folder,
            self.state,
            self.folder / "driver.json",
            [(10, "/stop"), (11, "/status")],
            test=lambda: gets(fake) >= 2,
        )
        # On POSIX the stop kills --once's own group, which here is the test runner: not killed.
        with (
            mock.patch("uuid.uuid4", return_value=uuid.UUID(U)),
            mock.patch.object(os, "killpg", create=True),
        ):
            code, out, _ = self.run_steps("--once")
        exists = Path(self.state, "halt").exists()
        number = run_issue(self.folder)
        same(
            self,
            (
                exists,
                halt_reason(self.state),
                STOPPED in out.splitlines(),
                reported_then_mirrored(self.folder, number, self.date()),
                sent(fake),
                docker_calls(self.folder / "docker")[-1:],
                code,
            ),
            (
                True,
                "Telegram /stop",
                True,
                True,
                [{"chat_id": CHAT, "text": HALTED}],
                [["kill", f"driver-{U}"]],
                1,
            ),
        )

    def between(self, name, verb, views=None):
        # An `on` run of two steps, the /stop handed out once the fake gh's log shows the moment.
        self.build(name, views=views)
        (self.state / "quiet").write_bytes(b"")
        fake = self.serve(
            self.folder,
            self.state,
            self.folder / "driver.json",
            [(10, "/stop")],
            test=lambda: self.after_first_view(verb),
        )
        code, out, _ = self.on()
        number = run_issue(self.folder)
        lines = out.splitlines()
        same(
            self,
            (
                halt_reason(self.state),
                reported_then_mirrored(self.folder, number, self.date(), last=False),
                issue_state(self.folder, number),
                sent(fake),
                lines[-1:],
                code,
                len(self.sessions()),
            ),
            (
                "Telegram /stop",
                True,
                "closed",
                [{"chat_id": CHAT, "text": HALTED}],
                [NOTHING_MORE],
                1,
                1,
            ),
        )

    def test_stop_between_steps(self):
        # C23.11: read by the switches' read after the first merge's evidence run.
        self.between("between", ["run", "list"])

    def test_stop_in_the_merge_wait(self):
        # C23.11: read by the merge wait's poll, before its second `pr view`.
        self.between("merge_wait", None, views=[view("OPEN"), view("MERGED")])

    def test_stop_and_stop_issue_one_halt(self):
        # C23.11: a /stop and a STOP issue read at the same poll halt once, naming Telegram.
        self.loop = importlib.import_module("driver.loop")
        self.wait_build([wait.PENDING])
        now = int(time.time())
        opened = []
        fake = FakeTelegram(
            [update(10, CHAT, "/stop", now + 1)], gates={10: lambda: bool(opened)}
        ).start()
        self.addCleanup(fake.stop)
        self.args.telegram = {"token": "123:secret", "chat_id": CHAT, "api": fake.api}
        self.args.started = now

        def stop_both():
            path = self.folder / "gh" / "fake.json"
            spec = json.loads(path.read_bytes())
            spec["issues"].append(STOP_ISSUE)
            path.write_bytes(json.dumps(spec).encode("utf-8"))
            opened.append(True)

        with self.on_sleep(stop_both):
            result = self.loop.wait_pr(self.args, self.project, 12, self.record, self.command)
        bodies = issue_bodies(self.folder, 7)
        same(
            self,
            (
                result,
                halt_reason(self.folder / "state"),
                len(bodies),
                [body.startswith("halted at ") for body in bodies[:1]],
                bodies[1:],
                sent(fake),
            ),
            (
                (NOTHING_MORE, 1),
                "Telegram /stop",
                2,
                [True],
                [mirror(now + 1)],
                [{"chat_id": CHAT, "text": HALTED}],
            ),
        )

    def test_stop_with_issue_calls_failing(self):
        # C23.12: the /stop is handed out only while every issue call fails; the mirror fails too.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        flags = once_build(folder, drift=drift_of(DASHED), do=FAILS_UNTIL_KILLED)
        (folder / "state").mkdir(exist_ok=True)
        (folder / "state" / "quiet").write_bytes(b"")
        gh_file = folder / "gh" / "fake.json"
        fake = self.serve(
            folder,
            folder / "state",
            folder / "driver.json",
            [(10, "/stop")],
            test=lambda: json.loads(gh_file.read_bytes()).get("issue_code") == 1,
        )
        driver = self.popen([*flags, "--poll", "0.5"])
        self.addCleanup(kill_left_over, folder / "claude")
        self.ended(driver, 60)
        number = run_issue(folder)
        same(
            self,
            (halt_reason(folder / "state"), driver.returncode, sent(fake)),
            (
                "Telegram /stop",
                1 if os.name == "nt" else -9,
                [{"chat_id": CHAT, "text": f"{HALTED} (no mirror on #{number}: exit 1)"}],
            ),
        )

    def test_stop_in_the_audit(self):
        # C23.12: the phase end's audit at a run's first step has no run's issue to report or mirror on.
        case = self.audit_build("audit", reply(phase_audit.REPORT, do=SESSION))
        pids = case["folder"] / "claude" / "pids"
        fake = self.serve(
            case["folder"],
            case["state"],
            case["folder"] / "driver.json",
            [(10, "/stop")],
            test=pids.exists,
        )
        driver = self.popen([*case["flags"], "--poll", "0.5"])
        self.addCleanup(kill_left_over, case["folder"] / "claude")
        self.ended(driver, 30)
        comments = [call for call in gh_log(case["folder"]) if call[:2] == ["issue", "comment"]]
        same(
            self,
            (halt_reason(case["state"]), len(comments), sent(fake)),
            (
                "Telegram /stop",
                0,
                [{"chat_id": CHAT, "text": f"{HALTED} (no run's issue to mirror on)"}],
            ),
        )

    def test_refused_port_stop_issue_halts(self):
        # Green before Track C1 too: a bot that cannot be reached leaves the STOP issue's halt as it is.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        flags = once_build(folder, drift=drift_of(DASHED), do=SESSION)
        self.serve(folder, folder / "state", folder / "driver.json", [], mode="refused")
        driver = self.popen([*flags, "--poll", "0.5"])
        self.addCleanup(kill_left_over, folder / "claude")
        pids = folder / "claude" / "pids"
        deadline = time.monotonic() + 30
        while not pids.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        self.assertTrue(pids.exists(), "the session did not start within 30 s")
        spec = read_spec(folder)
        spec["issues"].append(STOP_ISSUE)
        write_spec(folder, spec)
        self.ended(driver, 30)
        same(
            self,
            (halt_reason(folder / "state"), (folder / "state" / "telegram-offset").exists()),
            ("STOP issue #9", False),
        )
