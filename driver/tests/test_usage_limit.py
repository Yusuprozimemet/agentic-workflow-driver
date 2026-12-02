"""--once and the usage limit (Day 9, C09.1 to C09.5): a session whose transcript's last assistant
record is the limit waits for the reset and is resumed once; a reset further than --limit-hours
parks; the halt file stops the wait. The driver runs as a subprocess, with the fake claude of
tests/test_once.py, which writes the session's transcript under CLAUDE_CONFIG_DIR, and the fake gh
of tests/test_github.py."""

import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.test_dry_run import drift_of, make_project
from driver.tests.test_github import fake_gh, read_calls
from driver.tests.test_once import DASHED, driver_copy, fake_claude, write_config

OPEN_PR = {"number": 5, "headRefName": "day-01/track-a-x", "url": "u", "author": "me"}
OPENED = "opened: #5 from `day-01/track-a-x`"
PROMPT = (
    "The usage limit has reset. Carry on with this step as before, open its one pull request, "
    "and stop.\n"
)
WAITING = "limit: the usage limit was reached; waiting until "
HALT = "halt: the halt file was set during the wait for the usage limit (session `<uuid>`)"
AGAIN = "park: the usage limit was reached (session `<uuid>`)"
UNKNOWN = "park: the session ended in an error: `unknown` (session `<uuid>`)"
TEXT = "You've hit your session limit · resets 9:10pm (Europe/Amsterdam)"
LIMITED = {"type": "result", "is_error": True, "result": TEXT}
DONE = {"type": "result", "is_error": False, "result": "done"}
PLAIN = {"type": "assistant", "message": {"content": []}}
# The fake session takes its entry from runs.json by the number of starts so far, records the start
# in starts.jsonl, appends the entry's records to the session's transcript and prints its result.
# A resumed session appends to the same transcript, as the CLI does. A limit record's resetsAt is
# given in seconds ahead and set from the fake's own clock, so that the driver's start-up does not
# use up the wait. An entry with "halt" writes the driver's halt file before the result, as a hook would.
DO = """import time
runs = json.loads((folder / "runs.json").read_bytes())
starts = folder / "starts.jsonl"
entry = runs[len(starts.read_bytes().splitlines()) if starts.exists() else 0]
sid = args[args.index("--resume" if "--resume" in args else "--session-id") + 1]
start = {"at": time.time(), "args": args, "stdin": data.decode("utf-8")}
with starts.open("ab") as log:
    log.write(json.dumps(start).encode("utf-8") + b"\\n")
if entry.get("records"):
    transcript = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / "p" / f"{sid}.jsonl"
    transcript.parent.mkdir(parents=True, exist_ok=True)
    with transcript.open("ab") as log:
        for record in entry["records"]:
            if record.get("apiError"):
                info = record["apiErrorParams"]["rate_limit_info"]
                info["resetsAt"] = time.time() + info["resetsAt"]
            log.write(json.dumps(record).encode("utf-8") + b"\\n")
if entry.get("halt"):
    (folder.parent / "state" / "halt").write_bytes(b"halted by the session\\n")
spec["result"] = entry["result"]
"""


def limit_record(ahead):
    info = {"resetsAt": ahead, "rateLimitType": "five_hour"}
    return {
        "type": "assistant",
        "apiError": "usage_limit_reached",
        "error": "rate_limit",
        "apiErrorParams": {"rate_limit_info": info},
        "message": {"content": [{"type": "text", "text": TEXT}]},
    }


def limit_records(ahead):
    # The CLI's transcript at the limit: the limit record, then two records that are not assistant.
    return [limit_record(ahead), {"type": "last-prompt"}, {"type": "cost-state"}]


def resets(folder):
    # The resetsAt of each limit record the fake wrote, in the order written.
    found = []
    for path in sorted((folder / "config" / "projects" / "p").glob("*.jsonl")):
        for record in jsonl(path):
            if record.get("apiError"):
                found.append(record["apiErrorParams"]["rate_limit_info"]["resetsAt"])
    return found


def jsonl(path):
    # One JSON object per line; a line still being written is skipped, as the log is read live.
    records = []
    for line in path.read_bytes().decode("utf-8").splitlines() if path.exists() else []:
        try:
            records.append(json.loads(line))
        except ValueError:
            continue
    return records


def session_of(folder):
    records = jsonl(folder / "state" / "run.jsonl")
    return next((r["session"] for r in records if r.get("event") == "start"), None)


def events(folder):
    # The run log's events for the case's one session, in order.
    session = session_of(folder)
    records = jsonl(folder / "state" / "run.jsonl")
    return [r.get("event") for r in records if r.get("session") == session]


def starts_of(folder):
    return jsonl(folder / "claude" / "starts.jsonl")


def stamp_of(record):
    # The record's at read with lock.STAMP, or None when it is not one.
    from driver import lock

    try:
        return datetime.datetime.strptime(record.get("at"), lock.STAMP)
    except (TypeError, ValueError):
        return None


def stop(proc):
    # A driver the test left running is killed, so that no case outlives its test.
    if proc.poll() is None:
        proc.kill()
        proc.wait(timeout=60)


def cleaned(folder, out):
    # The stdout bytes as lines (a module function, as test_halt_race borrows finish), with the uuid and the reset's local time replaced.
    text = out.decode("utf-8")
    session = session_of(folder)
    # The reset's local time differs on every run too; only the transcript's own are replaced.
    for reset in resets(folder):
        text = text.replace(time.strftime("%Y-%m-%d %H:%M", time.localtime(reset)), "<when>")
    return (text.replace(session, "<uuid>") if session else text).splitlines()


class UsageLimitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        cls.copy = driver_copy(cls.root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, True)

    def start(self, runs, flags=(), gh_extra=None):
        # One case in its own folder: the fake claude with its runs, the fake gh, and the driver. gh_extra
        # is merged into the fake gh's fake.json, as the sleeps of a busy machine are set there.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        project = make_project(folder, drift_of(DASHED))
        (folder / "claude").mkdir()
        (folder / "gh").mkdir()
        # Written as bytes: on Windows, text mode would add a carriage return to each line.
        (folder / "claude" / "runs.json").write_bytes(json.dumps(runs).encode("utf-8"))
        claude = fake_claude(folder / "claude", do=DO)
        gh = fake_gh(
            folder / "gh", runs=[{"status": "completed", "conclusion": "success"}], prs=[OPEN_PR]
        )
        if gh_extra is not None:
            gh_file = folder / "gh" / "fake.json"
            spec = json.loads(gh_file.read_bytes())
            spec.update(gh_extra)
            gh_file.write_bytes(json.dumps(spec).encode("utf-8"))
        config = write_config(folder, project)
        command = [
            sys.executable,
            str(self.copy / "run-steps.py"),
            "--once",
            "--config",
            str(config),
        ]
        command += ["--state", str(folder / "state"), "--claude", claude, "--gh", gh, "--poll", "1"]
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        env["CLAUDE_CONFIG_DIR"] = str(folder / "config")
        proc = subprocess.Popen(
            [*command, *flags], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env
        )
        self.addCleanup(stop, proc)
        return folder, proc

    def finish(self, folder, proc, bound=60):
        # The driver's code (None when killed at the bound) and its stdout lines, the uuid replaced.
        try:
            out, _ = proc.communicate(timeout=bound)
            code = proc.returncode
        except subprocess.TimeoutExpired:
            proc.kill()
            out, code = proc.communicate(timeout=60)[0], None
        return code, cleaned(folder, out)

    def finish_timed(self, folder, proc, bound=60):
        # As finish, and the time each stdout line was read. The pipes are read by threads, so that neither
        # fills while the driver runs; stderr is dropped.
        out, times = [], []

        def read_out():
            for line in iter(proc.stdout.readline, b""):
                out.append(line)
                times.append(time.monotonic())

        readers = [threading.Thread(target=read_out), threading.Thread(target=proc.stderr.read)]
        for reader in readers:
            reader.start()
        try:
            code = proc.wait(timeout=bound)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=60)
            code = None
        for reader in readers:
            reader.join(60)
        proc.stdout.close()
        proc.stderr.close()
        return code, cleaned(folder, b"".join(out)), times

    def wait_end(self, folder, bound=60):
        # Waits until the run log holds the session's first end line, or the bound passes; returns whether it does.
        until = time.monotonic() + bound
        while "end" not in events(folder) and time.monotonic() < until:
            time.sleep(0.1)
        return "end" in events(folder)

    def halt_after_end(self, folder):
        # Writes the halt file once the run log holds the session's first end line (60 s at most).
        ended = self.wait_end(folder)
        (folder / "state" / "halt").write_bytes(b"halted by the test\n")
        return ended

    def test_waits_and_resumes(self):
        # C09.1: the session hits a limit two seconds ahead and is resumed after it.
        # The resumed session writes a later assistant record, as the CLI would on carrying on.
        runs = [{"records": limit_records(2), "result": LIMITED}]
        folder, proc = self.start(runs + [{"records": [PLAIN], "result": DONE}])
        code, lines = self.finish(folder, proc)
        starts = starts_of(folder)
        resumed = starts[1] if len(starts) > 1 else {"args": [], "at": 0, "stdin": ""}
        args, session = resumed["args"], session_of(folder)
        self.assertEqual((code, len(starts), lines[-1:]), (0, 2, [OPENED]))
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith(WAITING) and lines[0].endswith("(session `<uuid>`)"))
        self.assertEqual(args[args.index("--resume") + 1 :][:1], [session])
        self.assertNotIn("--session-id", args)
        reset = (resets(folder) or [float("inf")])[0]
        self.assertEqual((resumed["at"] >= reset, resumed["stdin"]), (True, PROMPT))
        self.assertEqual(events(folder), ["start", "pid", "end", "pid", "end"])

    def test_second_limit_parks(self):
        # C09.2: the resumed session's last assistant record is the limit again: the step parks.
        runs = [{"records": limit_records(ahead), "result": LIMITED} for ahead in (2, 3)]
        folder, proc = self.start(runs)
        code, lines = self.finish(folder, proc)
        # The run's own issue is created too; the park's is the create call not titled "Driver run".
        creates = [c for c in read_calls(folder / "gh") if c[:2] == ["issue", "create"]]
        parks = [c for c in creates if not any("Driver run" in arg for arg in c)]
        self.assertEqual((code, len(starts_of(folder)), lines[-1:], len(parks)), (1, 2, [AGAIN], 1))

    def test_far_reset_parks(self):
        # C09.3: a reset 30 hours ahead parks at once; with --limit-hours 40 it is waited for. The 10 seconds
        # are counted from the session's start to the park line's end line, not from the driver's start, which
        # a busy machine slows: the start-up and the issue creates before the park line take their time.
        far = "park: the usage limit resets at <when>, more than 6 hours away (session `<uuid>`)"
        runs = [{"records": limit_records(30 * 3600), "result": LIMITED}]
        # Each issue create sleeps six seconds, as on a busy machine.
        folder, proc = self.start(runs, gh_extra={"sleep_on": "create", "sleep": 6})
        ended = self.wait_end(folder)
        code, lines = self.finish(folder, proc)
        session = session_of(folder)
        records = jsonl(folder / "state" / "run.jsonl")
        pid = next(
            (r for r in records if r.get("session") == session and r.get("event") == "pid"), {}
        )
        end = next(
            (r for r in records if r.get("session") == session and r.get("event") == "end"), {}
        )
        began, over = stamp_of(pid), stamp_of(end)
        quick = began is not None and over is not None and 0 <= (over - began).total_seconds() <= 10
        # The lines' first words first, so a failure's report is short and the same on every machine.
        self.assertEqual(
            (ended, quick, code, len(starts_of(folder)), [line.split(":")[0] for line in lines]),
            (True, True, 1, 1, ["park"]),
        )
        self.assertEqual(lines, [far])
        folder, proc = self.start(runs, flags=["--limit-hours", "40"])
        ended = self.halt_after_end(folder)
        code, lines = self.finish(folder, proc)
        self.assertEqual((ended, code, lines[-1:], len(starts_of(folder))), (True, 1, [HALT], 1))

    def test_halt_during_wait(self):
        # C09.4: the halt file written during a 60-second wait stops the driver, and its halt line is printed
        # within 5 seconds of the halt file: the 5 seconds run from the halt file to the halt line, as C09.4
        # says. The run's issue close sleeps six seconds, as on a busy machine, and comes before the exit,
        # which is waited for up to 60 seconds.
        runs = [{"records": limit_records(60), "result": LIMITED}]
        folder, proc = self.start(runs, gh_extra={"sleep_on": "close", "sleep": 6})
        ended = self.halt_after_end(folder)
        written = time.monotonic()
        code, lines, times = self.finish_timed(folder, proc)
        quick = len(lines) == len(times) > 0 and lines[-1] == HALT and 0 <= times[-1] - written <= 5
        # The last line's first word first, so a failure's report is short and the same on every machine.
        self.assertEqual(
            (
                ended,
                quick,
                code,
                [line.split(":")[0] for line in lines[-1:]],
                len(starts_of(folder)),
            ),
            (True, True, 1, ["halt"], 1),
        )
        self.assertEqual(lines[-1:], [HALT])
        self.assertEqual(events(folder), ["start", "pid", "end"])

    def test_earlier_limit_is_not_the_last(self):
        # C09.5: no transcript, or a limit followed by a later assistant record, is no usage limit.
        # The limit is 30 hours ahead: read as the last, it would park at once, not wait.
        later = [limit_record(30 * 3600), {"type": "last-prompt"}, PLAIN]
        cases = {
            "no transcript": [{"result": LIMITED}],
            "later assistant": [{"records": later, "result": LIMITED}],
        }
        for name, runs in cases.items():
            with self.subTest(case=name):
                folder, proc = self.start(runs)
                code, lines = self.finish(folder, proc)
                self.assertEqual((code, lines, len(starts_of(folder))), (1, [UNKNOWN], 1))
