"""The phone's heartbeat comment (Day 11, Track E1) and its stale comment (Track E2): a --once run that is in a
session at a poll edits one comment on the run's issue in place, and a comment that fails is tried again at the
next poll. A session quiet for stale_minutes gets one stale comment, and a resumed session keeps its comment.
Each case runs a fake claude that prints its init line and sleeps for four seconds (the heartbeat case waits
for the fake gh's reads instead), with the driver's --poll at 0.3 seconds or at 30, and reads the bodies the
fake gh recorded. No report here names a pid, uuid or path."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_once_outcome as outcome
from driver.tests.test_dry_run import drift_of
from driver.tests.test_github import read_bodies
from driver.tests.test_once import DASHED, driver_copy
from driver.tests.test_once_halt import kill_left_over
from driver.tests.test_once_park_issues import build, gh_issues

SYSTEM = {"type": "system", "subtype": "init"}
PREFIXES = ("running: ", "last event: ", "tokens so far:")
PATCH = ["api", "--method", "PATCH", "repos/{owner}/{repo}/issues/comments/99", "--input", "-"]


def parsed(text):
    # A patch's body as an object, or None when it is not JSON.
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def line_at(lines, prefix):
    # The index of the first line that starts with the prefix, or -1.
    return next((i for i, line in enumerate(lines) if line.startswith(prefix)), -1)


def wait_for_reads(calls, more, cap):
    # Python for the fake claude to run: it waits until the fake gh has recorded `more` issue list calls
    # in calls.jsonl beyond those there at its start, or cap seconds have passed. The fake gh records each
    # call in calls.jsonl before it sleeps, so the fake claude can act as a poll's issue read begins.
    return (
        "import json, time\n"
        "from pathlib import Path\n"
        "def reads():\n"
        "    # The issue list calls so far; a line still being written, or no file yet, counts as none.\n"
        "    try:\n"
        f"        lines = Path({str(calls)!r}).read_bytes().splitlines()\n"
        "    except OSError:\n"
        "        return 0\n"
        "    count = 0\n"
        "    for line in lines:\n"
        "        try:\n"
        "            args = json.loads(line.decode('utf-8'))\n"
        "        except ValueError:\n"
        "            continue\n"
        "        if isinstance(args, list) and args[:2] == ['issue', 'list']:\n"
        "            count += 1\n"
        "    return count\n"
        "start = reads()\n"
        f"deadline = time.monotonic() + {cap}\n"
        f"while reads() < start + {more} and time.monotonic() < deadline:\n"
        "    time.sleep(0.02)\n"
    )


class PhoneTest(unittest.TestCase):
    setUp = outcome.OutcomeTest.setUp

    def live_run(
        self,
        poll,
        comment_id=None,
        comment_code=None,
        stale_minutes=None,
        before="",
        after=None,
        gh_extra=None,
    ):
        # One --once run whose session prints its init line and sleeps for four seconds: it ends before a
        # poll of 30 seconds, and is in progress at each poll of 0.3 seconds. The fake gh's comment id and
        # its comment failure code are set in its fake.json, as build leaves them. before is Python run at
        # the start of the fake claude, before its init line; stale_minutes is set in driver.json. after is
        # called with the fake gh's folder and returns Python run after the init line, in place of the
        # four-second sleep; gh_extra is merged into the fake gh's fake.json, beside comment_id.
        folder = Path(tempfile.mkdtemp(dir=self.root))
        init = f"{before}print({json.dumps(SYSTEM)!r}, flush=True)\n"
        do = init + (after(folder / "gh") if after else "import time; time.sleep(4)\n")
        flags = build(folder, drift=drift_of(DASHED), do=do)
        if stale_minutes is not None:
            config_file = folder / "driver.json"
            config = json.loads(config_file.read_bytes())
            config["stale_minutes"] = stale_minutes
            config_file.write_bytes(json.dumps(config).encode("utf-8"))
        gh_file = folder / "gh" / "fake.json"
        spec = json.loads(gh_file.read_bytes())
        if comment_id is not None:
            spec["comment_id"] = comment_id
        if comment_code is not None:
            spec["comment_code"] = comment_code
        if gh_extra is not None:
            spec.update(gh_extra)
        gh_file.write_bytes(json.dumps(spec).encode("utf-8"))
        copy = driver_copy(tempfile.mkdtemp(dir=self.root))
        self.addCleanup(kill_left_over, folder / "claude")
        try:
            completed = subprocess.run(
                [sys.executable, str(copy / "run-steps.py"), "--once", *flags]
                + ["--poll", str(poll), "--session-minutes", "1"],
                capture_output=True,
                check=False,
                timeout=120,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
        except subprocess.TimeoutExpired:
            self.fail("the driver did not end")
        runs = []
        if (folder / "state" / "run.jsonl").exists():
            text = (folder / "state" / "run.jsonl").read_bytes().decode("utf-8")
            runs = [json.loads(line) for line in text.splitlines() if line.strip()]
        starts = [record for record in runs if record.get("event") == "start"]
        start = starts[0] if starts else {}
        numbers = [
            issue["number"]
            for issue in gh_issues(folder)
            if issue["title"].startswith("Driver run")
        ]
        number = numbers[0] if numbers else None
        bodies = read_bodies(folder / "gh") if (folder / "gh" / "bodies.jsonl").exists() else []
        return folder, completed, start, number, bodies

    def test_heartbeat_comment_edited_in_place(self):
        # C11.16: the first beat posts a comment, the later beats edit it through the API, and the run's
        # closing comment comes last. The run that polls at 30 seconds has no heartbeat, so it is the
        # reference for the return code and the output. Each poll's issue read sleeps a second, as on a
        # busy machine, and the fake prints its result as the third poll's read begins, so that poll's
        # heartbeat is built after the result line. A patch made after the result line says "last event:
        # result", which is true and no failure: the last check reads the last patch made before it.
        _, first, start, number, bodies = self.live_run(
            0.3,
            comment_id=99,
            after=lambda gh: wait_for_reads(gh / "calls.jsonl", 3, 30),
            gh_extra={"sleep_on": "list", "sleep": 1},
        )
        _, second, _, _, _ = self.live_run(30)
        comments = [
            record
            for record in bodies
            if record["args"] == ["issue", "comment", str(number), "--body-file", "-"]
        ]
        beats = comments[:-1]
        patches = [record for record in bodies if record["args"] == PATCH]
        lines = beats[0]["body"].split("\n") if beats else []
        patch_objects = [parsed(record["body"]) for record in patches]
        # The last patch made before the result line: one made after it says "last event: result".
        before_result = [
            obj
            for obj in patch_objects
            if not (isinstance(obj, dict) and "last event: result" in str(obj.get("body", "")))
        ]
        last = before_result[-1] if before_result and isinstance(before_result[-1], dict) else {}
        order = [line_at(lines, prefix) for prefix in PREFIXES]
        checks = (
            len(beats) == 1,
            lines[:2] == [f"step: {start.get('step')}", f"session: {start.get('session')}"],
            all(index > 1 for index in order) and order == sorted(order) and len(set(order)) == 3,
            len(patches) >= 1,
            all(isinstance(obj, dict) and sorted(obj) == ["body"] for obj in patch_objects),
            "last event: system init" in str(last.get("body", "")),
            first.returncode == second.returncode,
            first.stdout == second.stdout,
        )
        self.assertEqual(checks, (True,) * len(checks), "no heartbeat comment edited in place")

    def test_failed_comment_skipped(self):
        # C11.18: a heartbeat comment that fails is tried again at the next poll, and the run goes on as
        # the run whose comments work does.
        _, failed, _, number, bodies = self.live_run(0.3, comment_code=1)
        _, working, _, _, _ = self.live_run(0.3)
        beats = [
            record
            for record in bodies
            if record["args"] == ["issue", "comment", str(number), "--body-file", "-"]
            and record["body"].startswith("step: ")
        ]
        checks = (
            failed.returncode == working.returncode,
            failed.stdout == working.stdout,
            len(beats) >= 2,
        )
        self.assertEqual(
            checks,
            (True,) * len(checks),
            "a failed heartbeat comment was not skipped and tried again",
        )

    def test_stale_comment_once(self):
        # C11.17: a session quiet for stale_minutes gets one stale comment on the run's issue, and the run
        # goes on as the run without it does. The reference run has no stale_minutes, so no stale comment.
        _, stale, start, number, bodies = self.live_run(0.3, stale_minutes=0.02)
        _, reference, _, _, _ = self.live_run(0.3)
        comments = [
            record
            for record in bodies
            if record["args"] == ["issue", "comment", str(number), "--body-file", "-"]
        ]
        expected = f"stale: session `{start.get('session')}` has sent no event for 0.02 minutes; it is not stopped"
        checks = (
            len([record for record in comments if record["body"].strip() == expected]) == 1,
            len([record for record in comments if record["body"].startswith("step: ")]) == 1,
            stale.returncode == reference.returncode,
            stale.stdout == reference.stdout,
        )
        self.assertEqual(checks, (True,) * len(checks), "no single stale comment")

    def test_not_stale_before_stale_minutes(self):
        # C11.17: with stale_minutes absent the limit is 10 minutes, so a session of four seconds gets its
        # heartbeat comment and no stale comment.
        _, _, _, number, bodies = self.live_run(0.3)
        comments = [
            record
            for record in bodies
            if record["args"] == ["issue", "comment", str(number), "--body-file", "-"]
        ]
        checks = (
            len([record for record in comments if record["body"].startswith("step: ")]) == 1,
            not any(record["body"].startswith("stale: ") for record in comments),
        )
        self.assertEqual(checks, (True,) * len(checks), "a stale comment before stale_minutes")

    def test_resumed_session_keeps_its_comment(self):
        # C11.17: the session's comment file already holds comment 99 and a stale flag, as a session that
        # ran before and went quiet leaves it. The first poll edits comment 99 and makes no comment.
        before = (
            'sid = args[args.index("--session-id") + 1]\n'
            'comment = state / "sessions" / f"{sid}.comment.json"\n'
            "comment.parent.mkdir(parents=True, exist_ok=True)\n"
            'comment.write_bytes(b\'{"id": 99, "stale": true}\')\n'
        )
        _, _, _, number, bodies = self.live_run(1.0, stale_minutes=0.02, before=before)
        comments = [
            record
            for record in bodies
            if record["args"] == ["issue", "comment", str(number), "--body-file", "-"]
        ]
        checks = (
            not any(record["body"].startswith("step: ") for record in comments),
            any(record["args"] == PATCH for record in bodies),
            not any(record["body"].startswith("stale: ") for record in comments),
        )
        self.assertEqual(
            checks, (True,) * len(checks), "a resumed session did not keep its comment"
        )
