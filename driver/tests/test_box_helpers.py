"""Day 22 Track B1, every helper container named, recorded and bounded (P3): C22.7 to C22.11. The
boxed spec-drift.py, each boxed git command and the image's claude run as `driver-<kind>-<suffix>`,
recorded while they run as an empty file <state>/containers/<name>; past its bound each is killed by
name and its caller gets a failed result, and `docker kill` is bounded too. driver.containers is
imported inside each test, so this file loads on the code before it and each test fails alone."""

import importlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_docker import docker_box_runs, docker_calls, fake_docker
from driver.tests.test_box_git import box_config, fakes, run_steps
from driver.tests.test_dry_run import SCRIPT_TEMPLATE, drift_of, git, make_project
from driver.tests.test_once import DASHED
from driver.tests.test_review_loop import same
from driver.tests.test_tree import behind

DRIFT_LINE = (
    "cannot read the project: scripts/spec-drift.py in `driver-drift-U` ran past 1 s, killed"
)
# A kill that never ends by itself: nothing kills `nobody`, so the fake waits its 30 s.
HUNG_KILL = {"until_kill": "nobody"}
# docker's answer to the kill of a container that has already gone.
GONE = {
    "stderr": "Error response from daemon: cannot kill container: driver-git-gone: "
    "No such container: driver-git-gone\n",
    "code": 1,
}
# Appended to the boxed --once's spec-drift.py: whether its record file is there while it runs.
MARKER = """
import os

with open(__MARKER__, "ab") as f:
    f.write((str(os.path.exists(__RECORD__)) + "\\n").encode("utf-8"))
"""


def scratch(test):
    # On Windows a killed cmd.exe leaves the fake's python running up to 30 s, holding its folder.
    folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    test.addCleanup(folder.cleanup)
    return Path(folder.name)


def boxed(root):
    # The fake docker's folder, its program and the secrets file a box is held with.
    (root / "docker").mkdir()
    secrets = root / "secrets.env"
    secrets.write_bytes(b"GH_TOKEN=x\n")
    (root / "home").mkdir()
    return root / "docker", secrets, root / "home"


def name_of(args):
    # The --name value of a run's arguments, or None when it has none.
    if "--name" in args and args.index("--name") + 1 < len(args):
        return args[args.index("--name") + 1]
    return None


def records(state):
    folder = Path(state) / "containers"
    return sorted(os.listdir(folder)) if folder.is_dir() else []


class HelperNameTest(unittest.TestCase):
    def test_helpers_named(self):
        # C22.7: boxed, the drift and a git read each run as driver-<kind>-U, its --name right after
        # `run --rm`, recorded while it runs and not after; a boxed --once records its drift too.
        boxgit = importlib.import_module("driver.boxgit")
        preflight = importlib.import_module("driver.preflight")
        root = scratch(self)
        project = make_project(root)
        folder, secrets, home = boxed(root)
        docker = fake_docker(folder)
        state = root / "state"
        real = subprocess.Popen
        seen = []

        def spy(*args, **kwargs):
            command = list(args[0] if args else kwargs.get("args", []))
            name = name_of(command)
            if name is not None:
                seen.append(os.path.exists(state / "containers" / name))
            return real(*args, **kwargs)

        held = boxgit.held(docker, "img:1", str(secrets), str(project), str(home), state=state)
        with held:
            containers = importlib.import_module("driver.containers")
            with (
                mock.patch("driver.containers.suffix", return_value="U"),
                mock.patch.object(containers.subprocess, "Popen", side_effect=spy),
            ):
                preflight.run_drift(project)
                boxgit.read(project, "status", "--porcelain")
        runs = docker_box_runs(folder)
        placed = tuple(
            args[3]
            if args[:3] == ["run", "--rm", "--name"]
            else f"not after run --rm: {name_of(args)}"
            for args in runs
        )

        # A boxed --once: its spec-drift.py writes whether its record file is there as it runs.
        root_b = scratch(self)
        project_b = behind(root_b)
        state_b = root_b / "state"
        marker = root_b / "marker.txt"
        record = state_b / "containers" / "driver-drift-U"
        script = SCRIPT_TEMPLATE.format(drift=json.dumps(drift_of(DASHED)))
        script += MARKER.replace("__MARKER__", repr(marker.as_posix())).replace(
            "__RECORD__", repr(record.as_posix())
        )
        (project_b / "scripts" / "spec-drift.py").write_bytes(script.encode("utf-8"))
        git(project_b, "commit", "-am", "spec-drift.py says whether it is recorded")
        copy, claude, gh = fakes(root_b)
        config, docker_b, _, _ = box_config(root_b, project_b)
        flags = ["--config", str(config), "--state", str(state_b), "--claude", claude]
        with mock.patch("driver.containers.suffix", return_value="U"):
            run_steps(copy, "--once", *flags, "--gh", gh, "--docker", docker_b)
        words = marker.read_bytes().decode("utf-8").split() if marker.exists() else []

        same(
            self,
            (placed, tuple(seen), records(state), bool(words) and set(words) == {"True"}),
            (("driver-drift-U", "driver-git-U"), (True, True), [], True),
        )


class HelperBoundTest(unittest.TestCase):
    def test_drift_bounded(self):
        # C22.8: the boxed spec-drift.py past its bound is killed by name, and kit_lines says so.
        containers = importlib.import_module("driver.containers")
        boxgit = importlib.import_module("driver.boxgit")
        preflight = importlib.import_module("driver.preflight")
        root = scratch(self)
        project = make_project(root)
        folder, secrets, home = boxed(root)
        run = [{"tail": ["--cache", "/out/cache.json"], "until_kill": "driver-drift-U"}]
        docker = fake_docker(folder, run=run)
        state = root / "state"
        with (
            mock.patch("driver.containers.DRIFT_SECONDS", 1),
            mock.patch("driver.containers.suffix", return_value="U"),
        ):
            begun = time.monotonic()
            with boxgit.held(docker, "img:1", str(secrets), str(project), str(home), state=state):
                lines, _ = preflight.kit_lines(project)
            elapsed = time.monotonic() - begun

        same(
            self,
            (containers.DRIFT_SECONDS, containers.BOUND_SECONDS, containers.KILL_SECONDS),
            (900, 120, 10),
        )
        same(
            self,
            (
                lines[0] if len(lines) == 1 else f"{len(lines)} lines",
                ["kill", "driver-drift-U"] in docker_calls(folder),
                (state / "containers" / "driver-drift-U").exists(),
                elapsed < 20,
            ),
            (DRIFT_LINE, True, False, True),
        )

    def test_git_bounded(self):
        # C22.9: a boxed git command past its bound is killed by name and read as a failed git.
        importlib.import_module("driver.containers")
        boxgit = importlib.import_module("driver.boxgit")
        root = scratch(self)
        project = root / "project"
        project.mkdir()
        folder, secrets, home = boxed(root)
        docker = fake_docker(
            folder, run=[{"tail": ["git", "status"], "until_kill": "driver-git-U"}]
        )
        state = root / "state"
        with (
            mock.patch("driver.containers.BOUND_SECONDS", 1),
            mock.patch("driver.containers.suffix", return_value="U"),
        ):
            begun = time.monotonic()
            with boxgit.held(docker, "img:1", str(secrets), str(project), str(home), state=state):
                out = boxgit.read(project, "status")
            elapsed = time.monotonic() - begun

        same(
            self,
            (
                out,
                ["kill", "driver-git-U"] in docker_calls(folder),
                (state / "containers" / "driver-git-U").exists(),
                elapsed < 20,
            ),
            (None, True, False, True),
        )


class ShortBoundTest(unittest.TestCase):
    def test_image_claude_named_and_bounded(self):
        # C22.10: the image's claude runs as driver-claude-U, and past its bound it is killed.
        importlib.import_module("driver.containers")
        root = scratch(self)
        (root / "docker").mkdir()
        run = [{"tail": ["claude", "--version"], "until_kill": "driver-claude-U"}]
        docker = fake_docker(root / "docker", run=run)
        state = root / "state"
        with (
            mock.patch("driver.containers.BOUND_SECONDS", 1),
            mock.patch("driver.containers.suffix", return_value="U"),
        ):
            preflight = importlib.import_module("driver.preflight")
            livecheck = importlib.import_module("driver.livecheck")
            begun = time.monotonic()
            version = livecheck.version(*preflight.image_claude(docker, "img:1", state))
            elapsed = time.monotonic() - begun
        calls = docker_calls(root / "docker")
        runs = [args for args in calls if args[:1] == ["run"]]

        same(
            self,
            (
                version,
                name_of(runs[0]) if runs else None,
                ["kill", "driver-claude-U"] in calls,
                elapsed < 20,
            ),
            ("", "driver-claude-U", True, True),
        )

    def test_probe_bounded(self):
        # C22.10: the probe past its bound is killed by its name, and the start refuses with why.
        importlib.import_module("driver.containers")
        box = importlib.import_module("driver.box")
        root = scratch(self)
        folder, secrets, home = boxed(root)
        docker = fake_docker(folder, run=[{"tail": box.PROBE, "until_kill": "driver-probe-s1"}])
        state = root / "state"
        project = root / "project"
        project.mkdir()
        with mock.patch("driver.containers.BOUND_SECONDS", 1):
            begun = time.monotonic()
            line = box.reach(
                docker, "img:1", str(secrets), str(home), str(state), str(project), "s1"
            )
            elapsed = time.monotonic() - begun

        same(
            self,
            (line, ["kill", "driver-probe-s1"] in docker_calls(folder), elapsed < 20),
            (
                "cannot start: the session's container cannot run the probe: ran past 1 s",
                True,
                True,
            ),
        )


class KillBoundTest(unittest.TestCase):
    def test_kill_bounded(self):
        # C22.11: a docker kill that hangs is given up on at its bound.
        importlib.import_module("driver.containers")
        once = importlib.import_module("driver.once")
        root = scratch(self)
        (root / "docker").mkdir()
        docker = fake_docker(root / "docker", kill=HUNG_KILL)
        with mock.patch("driver.containers.KILL_SECONDS", 1):
            begun = time.monotonic()
            once.kill_container(docker, "driver-s1")
            elapsed = time.monotonic() - begun

        same(self, (elapsed < 10,), (True,))

    def test_halt_says_kill_hung(self):
        # C22.11: halt, with the run log naming a live container whose kill hangs, says the kill ran
        # past its bound, at the real 10 s, and that no driver is running.
        runlog = importlib.import_module("driver.runlog")
        lock = importlib.import_module("driver.lock")
        root = scratch(self)
        state = root / "state"
        started = lock.now().strftime(lock.STAMP)
        runlog.start(state, "x", "day-10/track-d2", "s1", "1", container="driver-s1")
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait(timeout=10)
        runlog.pid(state, "s1", child.pid, started, container="driver-s1")
        (root / "docker").mkdir()
        docker = fake_docker(root / "docker", kill=HUNG_KILL)
        command = [sys.executable, str(ROOT / "run-steps.py"), "halt", "--state", str(state)]
        command += ["--docker", docker]
        begun = time.monotonic()
        done = subprocess.run(command, check=False, capture_output=True, text=True, timeout=60)
        elapsed = time.monotonic() - begun

        same(
            self,
            (done.stdout.splitlines(), elapsed < 25),
            (
                [
                    "halt: set; could not kill container `driver-s1`: docker kill ran past 10 s",
                    "halt: set; no driver is running",
                ],
                True,
            ),
        )


class HaltHelperTest(unittest.TestCase):
    def test_halt_kills_a_helper(self):
        # C22.12: halt kills a helper the run log does not name, found by its record file, and
        # removes the record of one already gone with no line.
        boxgit = importlib.import_module("driver.boxgit")
        preflight = importlib.import_module("driver.preflight")
        root = scratch(self)
        project = make_project(root)
        folder, secrets, home = boxed(root)
        run = [{"tail": ["--cache", "/out/cache.json"], "until_kill": "driver-drift-U"}]
        docker = fake_docker(folder, run=run)
        state = root / "state"
        command = [sys.executable, str(ROOT / "run-steps.py"), "halt", "--state", str(state)]
        command += ["--docker", docker]
        with (
            mock.patch("driver.containers.suffix", return_value="U"),
            boxgit.held(docker, "img:1", str(secrets), str(project), str(home), state=state),
        ):
            thread = threading.Thread(target=preflight.run_drift, args=(project,), daemon=True)
            thread.start()
            self.addCleanup(thread.join, 40)
            record = state / "containers" / "driver-drift-U"
            deadline = time.monotonic() + 10
            while not record.exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            if not record.exists():
                self.fail("the drift's record file was never written")
            done = subprocess.run(command, check=False, capture_output=True, text=True, timeout=60)
            left = records(state)
            thread.join(timeout=40)

        same(
            self,
            (
                ["kill", "driver-drift-U"] in docker_calls(folder),
                "halt: set; killed container `driver-drift-U`" in done.stdout.splitlines(),
                left == [],
            ),
            (True, True, True),
        )

        # A record left for a container that is gone: removed, with no line of its own.
        gone = root / "gone"
        (gone / "containers").mkdir(parents=True)
        (gone / "containers" / "driver-git-gone").write_bytes(b"")
        (root / "docker-gone").mkdir()
        docker_gone = fake_docker(root / "docker-gone", kills={"driver-git-gone": GONE})
        command = [sys.executable, str(ROOT / "run-steps.py"), "halt", "--state", str(gone)]
        command += ["--docker", docker_gone]
        done = subprocess.run(command, check=False, capture_output=True, text=True, timeout=60)
        calls = docker_calls(root / "docker-gone")

        same(
            self,
            (done.stdout.splitlines(), records(gone), ["kill", "driver-git-gone"] in calls),
            (["halt: set; no driver is running"], [], True),
        )


if __name__ == "__main__":
    unittest.main()
