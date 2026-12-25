"""run-steps.py listen (Day 24, C24.10 to C24.16): the maintainer's bot read at the PC while no driver
runs. It refuses without a bot, with the bot's file where a container could read it, and beside
another listener; it reads nothing while a driver's lock lives, and a read the lock overtook leaves
the updates to the driver; /on starts `on` detached, once a read, and not while halted; a park's
buttons close it, and `close and on` starts `on` too; /stop halts, /status answers as a running
driver does, /note and /merge say no run is going; each is one switch-log line. `on --telegram-on`
mirrors the /on on the run's issue, or on the park it ends at. The refusals and `on` run as
processes on a copy of the driver (tests/test_on.py's harness); the rest run listen.run in-process
on the fake server of tests/fake_telegram.py, its start_on patched, with dates fixed far ahead of
the listener's start or before it. No compared value holds a path or a pid."""

import argparse
import contextlib
import importlib
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import lock, status, telegram
from driver.config import load as load_config
from driver.tests.fake_telegram import FakeTelegram, press, update
from driver.tests.test_github import fake_gh, read_bodies
from driver.tests.test_on import OnCase
from driver.tests.test_once import write_config
from driver.tests.test_review_loop import same
from driver.tests.test_status import T1, encode, end, start
from driver.tests.test_telegram_steer import mirrored, named
from driver.tests.test_telegram_stop import (
    CHAT,
    bot_file,
    gets,
    gh_log,
    halt_reason,
    issue_bodies,
    name_bot,
    run_issue,
    sent,
)

# Dates far ahead of any listener's start, and far before it.
FUTURE = 4102444800
PAST = 1000000000
PID = 4242
# Two parks of the maintainer's and an open issue of theirs that is not a park.
PARKS = [
    {"number": 41, "title": "park: x", "labels": ["parked"], "state": "open", "author": "me"},
    {"number": 42, "title": "a note", "labels": [], "state": "open", "author": "me"},
    {"number": 43, "title": "park: y", "labels": ["parked"], "state": "open", "author": "me"},
]
NO_RUN = "no run is going"
HALTED = "halted: clear at the PC first"
STOPPED = "halted: nothing starts until clear at the PC"


class ListenTest(OnCase, unittest.TestCase):
    def setUp(self):
        # Each call of the patched start_on: (argv, log).
        self.starts = []

    def started_on(self, argv, log):
        self.starts.append((list(argv), log))
        return PID

    def case(self, name, updates=(), gates=None, issues=()):
        # A folder with a plain project, a fake gh holding issues, a state folder, the fake server
        # and the bot's file it names, and driver.json naming the file; self.args is listen's.
        folder = Path(self.root) / name
        folder.mkdir()
        project = folder / "project"
        project.mkdir()
        (folder / "gh").mkdir()
        gh = fake_gh(folder / "gh", issues=list(issues))
        state = folder / "state"
        state.mkdir()
        fake = FakeTelegram(updates, gates=gates).start()
        self.addCleanup(fake.stop)
        bot = bot_file(folder, fake.api)
        config = write_config(folder, project)
        name_bot(config, bot)
        self.folder = folder
        self.state = str(state)
        self.conf = {"token": "123:secret", "chat_id": CHAT, "api": fake.api}
        self.args = argparse.Namespace(
            config=config,
            project=None,
            state=str(state),
            gh=gh,
            docker="docker",
            claude="claude",
            model="opus",
            poll=0.05,
            wait_minutes=30.0,
            session_minutes=120.0,
            limit_hours=6.0,
        )
        return fake

    def listen(self, listen, turns=1):
        # listen.run in-process, its start_on recorded and its printed lines kept out of the run.
        out = io.StringIO()
        with (
            mock.patch.object(listen, "start_on", side_effect=self.started_on),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(out),
        ):
            return listen.run(self.args, ROOT, turns=turns)

    def log(self):
        return os.path.join(self.state, "on.log")

    def telegram_lines(self):
        # The switch log's telegram lines, as (command, outcome).
        path = Path(self.state) / "switches.jsonl"
        if not path.exists():
            return []
        records = [json.loads(line) for line in path.read_bytes().decode("utf-8").splitlines()]
        return [(r.get("command"), r.get("outcome")) for r in records if r["event"] == "telegram"]

    def driver_lock(self):
        # The driver's lock, as a live driver writes it: this process's pid, started now.
        record = {"pid": os.getpid(), "started": lock.now().strftime(lock.STAMP)}
        Path(self.state, "lock").write_bytes(json.dumps(record).encode("utf-8"))

    def listen_process(self, config, state):
        # run-steps.py listen on the copy, as the maintainer types it; a listener still running after
        # its bound is stopped, and its code is None.
        try:
            done = subprocess.run(
                [
                    sys.executable,
                    str(self.copy / "run-steps.py"),
                    "listen",
                    "--config",
                    str(config),
                    "--state",
                    str(state),
                ],
                capture_output=True,
                check=False,
                timeout=60,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
        except subprocess.TimeoutExpired:
            return None, ""
        return done.returncode, done.stderr.decode("utf-8")

    def test_refusals(self):
        # C24.10: no bot, the bot's file in the state folder, and a second listener: exit 2 each.
        folder = Path(self.root) / "refusals"
        folder.mkdir()
        project = folder / "project"
        project.mkdir()
        state = folder / "state"
        state.mkdir()
        config = write_config(folder, project)
        found = {}
        code, err = self.listen_process(config, state)
        found["no bot"] = (code, "cannot listen: driver.json names no telegram file" in err)

        inside = bot_file(state, "http://127.0.0.1:9")
        name_bot(config, inside)
        want = telegram.where(
            str(inside), None, [str(project), str(state), os.path.join(str(self.copy), "driver")]
        )
        code, err = self.listen_process(config, state)
        found["bot in the state"] = (code, want is not None and want in err.splitlines())

        name_bot(config, bot_file(folder, "http://127.0.0.1:9"))
        record = {"pid": os.getpid(), "started": lock.now().strftime(lock.STAMP)}
        (state / "listen.lock").write_bytes(json.dumps(record).encode("utf-8"))
        code, err = self.listen_process(config, state)
        line = f"cannot listen: a listener is already running (pid {os.getpid()})"
        found["second listener"] = (code, line in err.splitlines())
        same(self, found, {key: (2, True) for key in found})

    def test_on_starts_the_driver(self):
        # C24.11: /on starts `on` once a read; halted, nothing starts; an old /on is not answered.
        listen = importlib.import_module("driver.listen")
        fake = self.case(
            "on_starts", [update(1, CHAT, "/on", FUTURE), update(2, CHAT, "/on", FUTURE)]
        )
        self.args.project = self.folder / "project"
        code = self.listen(listen)
        a = self.args
        argv = [
            sys.executable,
            os.path.join(ROOT, "run-steps.py"),
            "on",
            "--project",
            str(a.project),
            "--config",
            str(a.config),
            "--state",
            a.state,
            "--gh",
            a.gh,
            "--docker",
            "docker",
            "--claude",
            "claude",
            "--model",
            "opus",
            "--poll",
            "0.05",
            "--wait-minutes",
            "30.0",
            "--session-minutes",
            "120.0",
            "--limit-hours",
            "6.0",
            "--telegram-on",
            str(FUTURE),
        ]
        names = {f"on: started (pid {PID}); its output in {self.log()}": "started"}
        names.update({"a run is starting": "starting", HALTED: "halted"})
        self.assertEqual(len(self.starts), 1)
        same(self, self.starts[0][0], argv)
        first = {
            "code": code,
            "log": self.starts[0][1] == self.log(),
            "answers": named([body["text"] for body in sent(fake)], names),
        }
        same(self, first, {"code": 0, "log": True, "answers": ["started", "starting"]})

        Path(self.state, "halt").write_bytes(b"halted at 2026-01-01T00:00:00Z: by hand")
        fake.updates.append(update(3, CHAT, "/on", FUTURE))
        self.listen(listen)
        halted = (len(self.starts), named([body["text"] for body in sent(fake)][2:], names))
        same(self, halted, (1, ["halted"]))

        os.remove(Path(self.state, "halt"))
        fake.updates.append(update(4, CHAT, "/on", PAST))
        self.listen(listen)
        same(self, (len(self.starts), len(sent(fake)), gets(fake)), (1, 3, 3))

    def test_one_reader_at_a_time(self):
        # C24.12: no read while a driver's lock lives; a read the lock overtook keeps nothing and
        # leaves the offset; after a press the listener handled, nothing is left to read.
        listen = importlib.import_module("driver.listen")
        written = []

        def takes_the_lock():
            # Stands for a driver starting while the read is in flight: the lock, on the first call.
            if not written:
                written.append(True)
                self.driver_lock()
            return True

        fake = self.case(
            "one_reader", [update(5, CHAT, "/on", FUTURE)], {5: takes_the_lock}, issues=PARKS
        )
        found = {}
        self.driver_lock()
        self.listen(listen, turns=3)
        found["reads while driving"] = gets(fake)

        os.remove(lock.path(self.state))
        offset = Path(self.state, telegram.OFFSET)
        before = offset.read_bytes() if offset.exists() else None
        self.listen(listen)
        after = offset.read_bytes() if offset.exists() else None
        found["overtaken read"] = (len(sent(fake)), len(self.starts), before == after)

        os.remove(lock.path(self.state))
        commands, buttons, reason = telegram.read_all(self.state, self.conf, None)
        found["left to the driver"] = ([c[0] for c in commands], buttons, reason)
        found["lock after the read"] = os.path.exists(lock.path(self.state))

        before = gets(fake)
        fake.updates.append(press(6, CHAT, "on:41"))
        # Served from the run's second read: its first is the queue.
        fake.gates[6] = lambda: gets(fake) > before + 1
        self.listen(listen, turns=2)
        commands, buttons, reason = telegram.read_all(self.state, self.conf, None)
        found["press"] = (len(self.starts), commands, buttons, reason)
        same(
            self,
            found,
            {
                "reads while driving": 0,
                "overtaken read": (0, 0, True),
                "left to the driver": (["/on"], [], None),
                "lock after the read": False,
                "press": (1, [], [], None),
            },
        )

    def test_on_is_mirrored(self):
        # C24.13: the /on's mirror on the run's issue, on the park the run ends at, and none without it.
        date = 1700000000
        mirror = mirrored("/on", date, "started")
        found = {}
        self.build("mirror_step", steps=1)
        code, _, _ = self.on("--telegram-on", str(date))
        number = run_issue(self.folder)
        found["step"] = (
            code,
            number is not None,
            issue_bodies(self.folder, number)[:1] == [mirror],
        )

        self.build("mirror_park")
        path = self.folder / "gh" / "fake.json"
        spec = json.loads(path.read_bytes())
        spec["issues"] = [PARKS[0]]
        path.write_bytes(json.dumps(spec).encode("utf-8"))
        code, out, _ = self.on("--telegram-on", str(date))
        lines = out.splitlines()
        parked = lines[-1:] == ["wait: parked #41"]
        found["park"] = (code, parked, issue_bodies(self.folder, 41) == [mirror])

        self.build("mirror_none", steps=1)
        code, _, _ = self.on()
        bodies = (
            read_bodies(self.folder / "gh")
            if (self.folder / "gh" / "bodies.jsonl").exists()
            else []
        )
        found["none"] = (code, any(r["body"].startswith("Telegram ") for r in bodies))
        same(self, found, {"step": (0, True, True), "park": (0, True, True), "none": (0, False)})

    def test_buttons_while_off(self):
        # C24.14: close closes an open park; close and on closes it and starts on; a press on an
        # issue that is not an open park closes nothing and starts nothing, an on:<n> press too.
        listen = importlib.import_module("driver.listen")
        fake = self.case(
            "buttons",
            [press(1, CHAT, "close:41"), press(2, CHAT, "on:43"), press(3, CHAT, "on:42")],
            # Served from the second read: the first is the queue.
            {i: lambda: gets(fake) > 1 for i in (1, 2, 3)},
            issues=PARKS,
        )
        code = self.listen(listen, turns=2)
        names = {
            "closed #41": "closed 41",
            f"closed #43; on: started (pid {PID}); its output in {self.log()}": "closed 43, on",
            "#42 is not an open park": "42 no park",
        }
        texts = [body["text"] for body in sent(fake)]
        closes = [call[2] for call in gh_log(self.folder) if call[:2] == ["issue", "close"]]
        comments = [
            body.startswith("closed from Telegram at ") for body in issue_bodies(self.folder, 41)
        ]
        with fake.lock:
            pressed = sum(name == "answerCallbackQuery" for _, name, _, _ in fake.requests)
        tail = [argv[-2:][0] for argv, _ in self.starts]
        same(
            self,
            {
                "code": code,
                "answers": named(texts, names),
                "closes": closes,
                "comments": comments,
                "starts": tail,
                "pressed": pressed,
                "log": [command for command, _ in self.telegram_lines()],
            },
            {
                "code": 0,
                "answers": ["closed 41", "closed 43, on", "42 no park"],
                "closes": ["41", "43"],
                "comments": [True],
                "starts": ["--telegram-on"],
                "pressed": 3,
                "log": ["close:41", "on:43", "on:42"],
            },
        )

    def test_commands_while_off(self):
        # C24.15: /status, /note, /merge and /stop in one read, each one switch-log line. C25.13: with
        # seven ended steps in the run log, /status is the header and the last five, /status all the
        # whole report.
        listen = importlib.import_module("driver.listen")
        fake = self.case(
            "commands",
            [
                update(1, CHAT, "/status", FUTURE),
                update(2, CHAT, "/status all", FUTURE),
                update(3, CHAT, "/note xq-note-7", FUTURE),
                update(4, CHAT, "/merge", FUTURE),
                update(5, CHAT, "/stop", FUTURE),
            ],
        )
        seven = []
        for n in range(1, 8):
            seven += [start(f"s-{n}", f"Day 07 Track {n}", T1), end(f"s-{n}", "done", 0.5, 0)]
        Path(self.state, "run.jsonl").write_bytes(b"".join(encode(record) for record in seven))
        config, _ = load_config(self.args.config)
        lines = status.report_lines(config["project"], self.args.gh, self.state, level=1)[0]
        # The short answer built by hand: status.short is not called here (C25.13's red).
        self.assertIn("steps:", lines)
        i = lines.index("steps:")
        steps = [line for line in lines[i + 1 :] if line.startswith("  ")]
        short = [
            *lines[:i],
            "steps: the last 5 of 7",
            *steps[-5:],
            "/status all sends the full list",
        ]
        code = self.listen(listen)
        names = {
            "\n".join(short): "status",
            "\n".join(lines): "status all",
            NO_RUN: "no run",
            STOPPED: "stopped",
        }
        logged = self.telegram_lines()
        held = (Path(self.state) / "switches.jsonl").read_bytes() if logged else b""
        same(
            self,
            {
                "code": code,
                "answers": named([body["text"] for body in sent(fake)], names),
                "halt": halt_reason(self.state),
                "log": [(command, names.get(outcome, outcome)) for command, outcome in logged],
                "note's text": b"xq-note-7" in held,
            },
            {
                "code": 0,
                "answers": ["status", "status all", "no run", "no run", "stopped"],
                "halt": "Telegram /stop",
                "log": [
                    ("/status", lines[0]),
                    ("/status", lines[0]),
                    ("/note", "no run"),
                    ("/merge", "no run"),
                    ("/stop", "stopped"),
                ],
                "note's text": False,
            },
        )

    def test_start_on_detaches(self):
        # C24.16: a process group of its own on Windows, with no console and not DETACHED_PROCESS; a
        # session of its own on POSIX; its output appended to the log; the driver's start environment.
        listen = importlib.import_module("driver.listen")
        folder = Path(self.root) / "detaches"
        folder.mkdir()
        log = folder / "on.log"
        log.write_bytes(b"earlier\n")
        calls = []

        def popen(argv, **kwargs):
            out = kwargs.get("stdout")
            calls.append(
                {
                    "creationflags": kwargs.get("creationflags", "absent"),
                    "new session": kwargs.get("start_new_session", "absent"),
                    "one file": out is not None and out is kwargs.get("stderr"),
                    "mode": getattr(out, "mode", None),
                    "the log": getattr(out, "name", None) == str(log),
                    "env": kwargs.get("env", "absent"),
                }
            )
            return SimpleNamespace(pid=PID)

        pids = []
        with mock.patch.object(listen.subprocess, "Popen", side_effect=popen):
            for windows in (True, False):
                with mock.patch.object(listen, "WINDOWS", windows):
                    pids.append(listen.start_on(["prog", "on"], str(log)))
            before = os.environ.get("GIT_CONFIG_COUNT")
            hostgit = importlib.import_module("driver.hostgit")
            with hostgit.held():
                pids.append(listen.start_on(["prog", "on"], str(log)))
        self.assertEqual(len(calls), 3)
        flags = calls[0]["creationflags"]
        env = calls[2]["env"]
        text = log.read_bytes()
        same(
            self,
            {
                "pids": pids,
                "windows": (
                    flags == 0x200 | 0x8000000,
                    isinstance(flags, int) and flags & 0x8 == 0,
                    calls[0]["new session"],
                ),
                "posix": (calls[1]["creationflags"], calls[1]["new session"]),
                "files": [(c["one file"], c["mode"], c["the log"]) for c in calls],
                "earlier kept": text.startswith(b"earlier\n"),
                "lines": text.count(b": on, from Telegram\n"),
                "held env": (
                    isinstance(env, dict),
                    isinstance(env, dict) and env.get("GIT_CONFIG_COUNT") == before,
                ),
            },
            {
                "pids": [PID, PID, PID],
                "windows": (True, True, "absent"),
                "posix": ("absent", True),
                "files": [(True, "ab", True)] * 3,
                "earlier kept": True,
                "lines": 3,
                "held env": (True, True),
            },
        )


if __name__ == "__main__":
    unittest.main()
