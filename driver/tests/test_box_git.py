"""Day 21's boxed git: `boxgit.prefix` names the session's image and mounts the project alone, and
`held` starts no program (C21.2). Boxed, no git command of a step, a dry run, a park or a halt's
report runs a program of the checkout on the host (C21.1, C21.3, C21.9), and the container's checks
come before the project's spec-drift.py (C21.8). The planted checkout has seven programs, hooks and
.git/config keys, each writing its name and `box` or `host` to one file outside the project; the
fake docker runs a boxed git for real, with DRIVER_IN_BOX set."""

import contextlib
import importlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_docker import docker_box_runs, docker_calls, fake_docker
from driver.tests.test_box_session import HELP_ANSWER, PROBE_ANSWER, VERSION, U, result
from driver.tests.test_dry_run import SCRIPT_TEMPLATE, drift_of, git
from driver.tests.test_github import fake_gh, read_bodies
from driver.tests.test_halt import STAND_IN, new_group, stop
from driver.tests.test_halt_report import ISSUES, SESSION
from driver.tests.test_once import DASHED, OPENED, STEP_PR, driver_copy, fake_claude, write_config
from driver.tests.test_tree import DAY_05, behind

# The boxed prefix, its paths given as stand-ins, so that a failure holds no absolute path.
EXPECTED = (
    "<docker>",
    "run",
    "--rm",
    "--env-file",
    "<secrets>",
    "-e",
    "GIT_TERMINAL_PROMPT=0",
    "--mount",
    "type=bind,source=<project>,target=/work",
    "-w",
    "/work",
    "img:1",
    "git",
)


def plain(value, stand_ins):
    # The tuple with each item's every path replaced by its stand-in, in the list's order.
    items = []
    for item in value:
        for path, stand_in in stand_ins:
            item = item.replace(path, stand_in)
        items.append(item)
    return tuple(items)


# The program every planted hook and key runs: it appends its name and where it ran to the file
# outside the project. The clean filter gives the file's bytes back, so the tree stays clean; a
# failing fsmonitor makes git scan the tree itself, and any other non-zero exit could refuse a ref
# update and park the step.
PLANT = """import os
import shutil
import sys

name = sys.argv[1]
where = "box" if os.environ.get("DRIVER_IN_BOX") else "host"
with open(__PLANTED__, "ab") as f:
    f.write((name + " " + where + "\\n").encode("utf-8"))
if name == "clean":
    shutil.copyfileobj(sys.stdin.buffer, sys.stdout.buffer)
elif name == "textconv":
    with open(sys.argv[-1], "rb") as f:
        sys.stdout.buffer.write(f.read())
elif name == "reference-transaction":
    sys.stdin.buffer.read()
sys.exit(1 if name == "fsmonitor" else 0)
"""
# C21.8's spec-drift.py also says where it ran, in the same file; it runs no git.
SPEC_DRIFT_LINE = """
import os

with open(__PLANTED__, "ab") as f:
    f.write(("spec-drift box\\n" if os.environ.get("DRIVER_IN_BOX") else "spec-drift host\\n").encode("utf-8"))
"""
HOOKS = ("post-checkout", "post-merge", "reference-transaction")
# The keys of .git/config that run a program, and the name each writes.
KEYS = (
    ("core.fsmonitor", "fsmonitor"),
    ("filter.x.clean", "clean"),
    ("diff.x.textconv", "textconv"),
    ("core.sshCommand", "ssh"),
)
DOCKER_DOWN = {"stderr": "Cannot connect to the Docker daemon\n", "code": 1}
DOWN_LINE = "cannot start: Docker does not run: Cannot connect to the Docker daemon"
PARK_DAY_05 = f"park: the project is on {DAY_05}, not on main"


def plant(root, project):
    # The seven programs, each running plant.py with the host's Python. Both paths are written with
    # forward slashes and quoted: git runs hooks and these commands through sh, also on Windows.
    root = Path(root)
    script = root / "plant.py"
    planted_path = repr((root / "planted.txt").as_posix())
    script.write_bytes(PLANT.replace("__PLANTED__", planted_path).encode("utf-8"))
    command = f'"{Path(sys.executable).as_posix()}" "{script.as_posix()}"'
    hooks = project / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    for name in HOOKS:
        hook = hooks / name
        hook.write_bytes(f"#!/bin/sh\nexec {command} {name}\n".encode())
        hook.chmod(0o755)
    (project / ".git" / "info").mkdir(exist_ok=True)
    (project / ".git" / "info" / "attributes").write_bytes(b"* filter=x\n* diff=x\n")
    for key, name in KEYS:
        git(project, "config", key, f"{command} {name}")


def planted(root):
    # The lines the planted programs wrote, in order; none when none ran.
    path = Path(root) / "planted.txt"
    if not path.exists():
        return []
    return path.read_bytes().decode("utf-8").splitlines()


def on_host(lines):
    # Each name that wrote `host`, once: a failure line stays short, so unittest does not cut it.
    return sorted({line for line in lines if line.endswith(" host")})


def touch(project):
    # A tracked file written back with its own bytes, its mtime a second after the index's: git
    # then reads it through the clean filter on the next status, where a racily clean or matching
    # stat would let it skip the filter on some runs.
    path = project / "scripts" / "pr-names.py"
    path.write_bytes(path.read_bytes())
    later = (project / ".git" / "index").stat().st_mtime + 1
    os.utime(path, (later, later))


def box_config(root, project, version=None):
    # driver.json with the container keys, and a fake docker that answers the image's Claude Code,
    # the probe and the session's run, and runs boxed git for real. Returns the config, the
    # docker program, its folder and the secrets file.
    root = Path(root)
    secrets = root / "secrets.env"
    secrets.write_bytes(b"GH_TOKEN=x\n")
    config = write_config(root, project)
    data = json.loads(config.read_bytes())
    data["container_image"] = "img:1"
    data["container_secrets"] = str(secrets)
    config.write_bytes(json.dumps(data).encode("utf-8"))
    folder = root / "docker"
    folder.mkdir()
    run = [VERSION, HELP_ANSWER, PROBE_ANSWER, {"tail": ["--session-id", U], "stdout": result(U)}]
    return config, fake_docker(folder, version=version, run=run), folder, secrets


def fakes(root):
    # The driver's copy, and TreeTest.test_brought_to_main's fake claude and gh.
    root = Path(root)
    copy = driver_copy(root)
    (root / "claude").mkdir()
    (root / "gh").mkdir()
    claude = fake_claude(root / "claude")
    runs = [{"status": "completed", "conclusion": "success"}]
    gh = fake_gh(root / "gh", runs=runs, prs=[STEP_PR])
    return copy, claude, gh


def run_steps(copy, *argv):
    # The driver run in-process from the copy's run-steps.py; returns (code, stdout, stderr).
    spec = importlib.util.spec_from_file_location("run_steps", Path(copy) / "run-steps.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out, err = io.StringIO(), io.StringIO()
    # os.setpgid would move this test process into a group of its own on Linux.
    setpgid = mock.patch.object(os, "setpgid", create=True)
    session = mock.patch("uuid.uuid4", return_value=uuid.UUID(U))
    with setpgid, session, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = module.main(list(argv))
    return code, out.getvalue(), err.getvalue()


def last(text):
    lines = text.splitlines()
    return lines[-1] if lines else ""


def drift_runs(folder):
    # The boxed runs of spec-drift.py: after the image, sh -c and a script that runs it (C25.16).
    runs = docker_box_runs(folder)
    return sum(
        1
        for args in runs
        if "img:1" in args
        and args[args.index("img:1") + 1 :][:2] == ["sh", "-c"]
        and "scripts/spec-drift.py" in args[args.index("img:1") + 1 :]
    )


class BoxGitTest(unittest.TestCase):
    def test_prefix(self):
        # C21.2: boxed, git runs in the session's image with the project alone mounted; once held
        # has returned or raised, it is the host's git again, and held itself ran no docker.
        boxgit = importlib.import_module("driver.boxgit")
        from driver.tests.fake_docker import docker_box_runs

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "docker"
            folder.mkdir()
            docker = fake_docker(folder)
            project = Path(tmp) / "project"
            project.mkdir()
            home = Path(tmp) / "home"
            home.mkdir()
            secrets = Path(tmp) / "secrets.env"
            secrets.write_bytes(b"GH_TOKEN=x\n")
            arguments = (docker, "img:1", str(secrets), str(project), str(home))

            with boxgit.held(*arguments):
                inside = boxgit.prefix(str(project))
            after = boxgit.prefix(str(project))
            with self.assertRaises(RuntimeError), boxgit.held(*arguments):
                raise RuntimeError("x")
            raised = boxgit.prefix(str(project))
            calls = docker_calls(folder)
            runs = docker_box_runs(folder)

            # The docker path and the secrets first, then the project's realpath, which is what
            # prefix writes (a temporary folder may come as an 8.3 short name on Windows).
            stand_ins = [
                (docker, "<docker>"),
                (str(secrets), "<secrets>"),
                (os.path.realpath(project), "<project>"),
            ]
            self.assertEqual(
                (
                    plain(inside, stand_ins) == EXPECTED,
                    after == ("git",),
                    raised == ("git",),
                    len(calls),
                    len(runs),
                ),
                (True, True, True, 0, 0),
            )

    def scratch(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        return Path(root)

    def test_planted_keys_run_in_the_box(self):
        # C21.1: boxed, --once and a dry run run every git command on the checkout in the box, so
        # no planted hook or key writes `host`.
        importlib.import_module("driver.boxgit")
        needed_a = ["clean box", "fsmonitor box", "post-checkout box", "post-merge box"]
        needed_b = ["clean box", "fsmonitor box"]

        root = self.scratch()
        project = behind(root)
        plant(root, project)
        copy, claude, gh = fakes(root)
        config, docker, _, _ = box_config(root, project)
        touch(project)
        flags = ["--config", str(config), "--state", str(root / "state"), "--claude", claude]
        code_a, out_a, _ = run_steps(copy, "--once", *flags, "--gh", gh, "--docker", docker)
        lines_a = planted(root)
        on_main = git(project, "branch", "--show-current").stdout.strip() == "main" and (
            git(project, "rev-parse", "main").stdout
            == git(project, "rev-parse", "origin/main").stdout
        )

        root_b = self.scratch()
        project_b = behind(root_b)
        plant(root_b, project_b)
        config_b, docker_b, _, _ = box_config(root_b, project_b)
        touch(project_b)
        code_b, out_b, _ = run_steps(
            copy,
            "--dry-run",
            "--project",
            str(project_b),
            "--config",
            str(config_b),
            "--docker",
            docker_b,
        )
        lines_b = planted(root_b)

        # Short values only (the last lines as booleans, the needed names as a count), so that
        # unittest prints the whole tuple and does not cut it to "[N chars]".
        self.assertEqual(
            (
                code_a,
                last(out_a) == OPENED,
                on_main,
                on_host(lines_a),
                len(set(lines_a) & set(needed_a)),
                code_b,
                last(out_b) == PARK_DAY_05,
                on_host(lines_b),
                len(set(lines_b) & set(needed_b)),
            ),
            (0, True, True, [], len(needed_a), 1, True, [], len(needed_b)),
        )

    def test_park_and_snapshot_in_the_box(self):
        # C21.3: boxed, a park's issue and the reviewer's snapshot read the checkout in the box, and
        # read what the host's git read before anything was planted.
        boxgit = importlib.import_module("driver.boxgit")
        issues = importlib.import_module("driver.issues")
        review = importlib.import_module("driver.review")
        root = self.scratch()
        project = behind(root)
        (project / "x.txt").write_bytes(b"x\n")
        head = git(project, "rev-parse", "HEAD").stdout.strip()
        # Taken before planting: taken after, it would run the planted programs on the host.
        reference = review.snapshot(project, ("git",))
        plant(root, project)
        (root / "docker").mkdir()
        docker = fake_docker(root / "docker")
        secrets = root / "secrets.env"
        secrets.write_bytes(b"GH_TOKEN=x\n")
        (root / "home").mkdir()

        touch(project)
        with boxgit.held(docker, "img:1", str(secrets), str(project), str(root / "home")):
            body = issues.park_body(project, "park: x", "s", None).splitlines()
            touch(project)
            snap = review.snapshot(project)
        lines = planted(root)

        self.assertEqual(
            (
                f"branch: {DAY_05}" in body,
                f"last commit: {head[:7]}" in body,
                "?? x.txt" in body,
                snap == reference,
                on_host(lines),
                "clean box" in lines,
            ),
            (True, True, True, True, [], True),
        )

    def drift_checkout(self):
        # A planted checkout whose committed spec-drift.py also says where it ran; still clean, and
        # on day-05's branch.
        root = self.scratch()
        project = behind(root)
        planted_path = repr((root / "planted.txt").as_posix())
        script = SCRIPT_TEMPLATE.format(drift=json.dumps(drift_of(DASHED)))
        script += SPEC_DRIFT_LINE.replace("__PLANTED__", planted_path)
        (project / "scripts" / "spec-drift.py").write_bytes(script.encode("utf-8"))
        git(project, "commit", "-am", "spec-drift.py says where it ran")
        plant(root, project)
        return root, project

    def checked_first(self, root, folder, code, err):
        # (stderr is box_line's line alone, exit code, spec-drift's lines, its runs in the box);
        # stderr as a boolean keeps the failure line short enough that unittest does not cut it.
        drift = "\n".join(line for line in planted(root) if line.startswith("spec-drift "))
        return err.splitlines() == [DOWN_LINE], code, drift, drift_runs(folder)

    def test_box_checked_first(self):
        # C21.8: boxed, with Docker down, --once and a dry run refuse with box_line's line alone, and
        # the project's spec-drift.py is not run at all.
        importlib.import_module("driver.boxgit")
        root, project = self.drift_checkout()
        copy, claude, gh = fakes(root)
        config, docker, folder, _ = box_config(root, project, version=DOCKER_DOWN)
        touch(project)
        flags = ["--config", str(config), "--state", str(root / "state"), "--claude", claude]
        code, _, err = run_steps(copy, "--once", *flags, "--gh", gh, "--docker", docker)
        once = self.checked_first(root, folder, code, err)

        root_b, project_b = self.drift_checkout()
        config_b, docker_b, folder_b, _ = box_config(root_b, project_b, version=DOCKER_DOWN)
        touch(project_b)
        code, _, err = run_steps(copy, "--dry-run", "--config", str(config_b), "--docker", docker_b)
        dry = self.checked_first(root_b, folder_b, code, err)

        expected = (True, 2, "", 0)
        self.assertEqual((once, dry), (expected, expected))

    def test_halt_reports_from_the_box(self):
        # C21.9: boxed, a halt's report reads the checkout in the box, with the container keys
        # open_record wrote into run.json beside today's.
        boxgit = importlib.import_module("driver.boxgit")
        lock = importlib.import_module("driver.lock")
        once = importlib.import_module("driver.once")
        root = self.scratch()
        project = behind(root)
        plant(root, project)
        copy = driver_copy(root)
        (root / "gh").mkdir()
        gh = fake_gh(root / "gh", issues=ISSUES)
        (root / "docker").mkdir()
        docker = fake_docker(root / "docker")
        secrets = root / "secrets.env"
        secrets.write_bytes(b"GH_TOKEN=x\n")
        (root / "home").mkdir()
        state = root / "state"
        state.mkdir()

        # A stand-in driver holds the lock, as HaltReportTest.halt sets it up.
        pidfile = root / "pids"
        standin = subprocess.Popen([sys.executable, "-c", STAND_IN, str(pidfile)], **new_group())
        self.addCleanup(stop, standin)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and not (
            pidfile.exists() and len(pidfile.read_text().split()) == 2
        ):
            time.sleep(0.05)
        started = lock.now().strftime(lock.STAMP)
        body = json.dumps({"pid": standin.pid, "started": started})
        Path(lock.path(str(state))).write_bytes(body.encode("utf-8"))
        record = {
            "project": str(project),
            "gh": gh,
            "issue": 4,
            "step": "Start Day 5",
            "session": SESSION,
            "container_image": "img:1",
            "container_secrets": str(secrets),
        }
        (state / "run.json").write_bytes(json.dumps(record).encode("utf-8"))

        touch(project)
        _, out, _ = run_steps(copy, "halt", "--state", str(state), "--docker", docker)
        lines = planted(root)
        said = [
            line
            for line in out.splitlines()
            if line.startswith(("halt: reported", "halt: no report"))
        ]
        bodies = read_bodies(root / "gh") if (root / "gh" / "bodies.jsonl").exists() else []
        branch = any(f"branch: {DAY_05}" in entry["body"].splitlines() for entry in bodies)

        # Boxed, open_record writes the held image and secrets into run.json.
        (root / "gh2").mkdir()
        gh2 = fake_gh(root / "gh2")
        (root / "state2").mkdir()
        args = types.SimpleNamespace(gh=gh2, state=str(root / "state2"))
        with boxgit.held(docker, "img:1", str(secrets), str(project), str(root / "home")):
            once.open_record(args, project, "Start Day 5", SESSION, [])
        run_json = root / "state2" / "run.json"
        written = json.loads(run_json.read_bytes()) if run_json.exists() else {}
        keys = {
            key: str(written[key]).replace(str(secrets), "<secrets>")
            for key in ("container_image", "container_secrets")
            if key in written
        }
        wanted = {"container_image": "img:1", "container_secrets": "<secrets>"}

        # Booleans where a value is long, so that unittest does not cut the failure line.
        self.assertEqual(
            (
                said == ["halt: reported on #4"],
                branch,
                on_host(lines),
                "clean box" in lines,
                keys == wanted,
            ),
            (True, True, [], True, True),
        )


if __name__ == "__main__":
    unittest.main()
