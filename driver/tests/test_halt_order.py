"""Day 22 Track B2, halt kills before it reports (P4): C22.13. With a live lock holder and a run log
naming a session in `driver-s1`, halt kills the tree and the container first and reports on the
run's issue once, after both, its `issues.close` bounded at 10 s."""

import contextlib
import importlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_docker import fake_docker
from driver.tests.test_dry_run import make_project
from driver.tests.test_halt import STAND_IN, new_group, stop
from driver.tests.test_review_loop import same


class HaltOrderTest(unittest.TestCase):
    def test_halt_kills_before_it_reports(self):
        # C22.13: the lock's kill and the container's kill are said before the report's line, and
        # the report's issues.close gets timeout=10.
        lock = importlib.import_module("driver.lock")
        runlog = importlib.import_module("driver.runlog")
        switches = importlib.import_module("driver.switches")
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        state = root / "state"
        state.mkdir()

        # The lock holder, and its child: the session, inside the holder's tree.
        pidfile = str(root / "standin.pids")
        standin = subprocess.Popen([sys.executable, "-c", STAND_IN, pidfile], **new_group())
        self.addCleanup(stop, standin)
        pids = []
        deadline = time.monotonic() + 10
        while len(pids) < 2 and time.monotonic() < deadline:
            time.sleep(0.05)
            if os.path.exists(pidfile):
                pids = Path(pidfile).read_text().split()
        self.assertEqual(len(pids), 2)
        child = int(pids[1])

        started = lock.now().strftime(lock.STAMP)
        body = json.dumps({"pid": standin.pid, "started": started})
        Path(lock.path(state)).write_bytes(body.encode("utf-8"))
        runlog.start(state, "x", "day-10/track-d2", "s1", "1", container="driver-s1")
        runlog.pid(state, "s1", child, started, container="driver-s1")
        record = {
            "project": str(make_project(root)),
            "gh": "gh",
            "issue": 4,
            "step": "day-10/track-d2",
            "session": "s1",
        }
        (state / "run.json").write_bytes(json.dumps(record).encode("utf-8"))
        (root / "docker").mkdir()
        docker = fake_docker(root / "docker")

        # The second reading is the state the lock's kill leaves: on Linux the killed child is a
        # zombie until reaped, and os.kill(pid, 0) still succeeds on it.
        readings = [("s1", child, None), (None, None, None)]
        with (
            mock.patch("driver.runlog.live_session", side_effect=readings),
            mock.patch("driver.issues.close", return_value=None) as close,
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            switches.halt(str(state), docker=docker)
        timeout = close.call_args.kwargs.get("timeout") if close.call_args else "not called"

        same(
            self,
            (out.getvalue().splitlines(), timeout),
            (
                [
                    f"halt: set; killed pid {standin.pid} and the processes it started",
                    "halt: set; killed container `driver-s1` of session `s1`",
                    "halt: reported on #4",
                ],
                10,
            ),
        )


if __name__ == "__main__":
    unittest.main()
