"""Day 21 Track B: boxed, the project's `spec-drift.py` runs in the box (C21.4), `gh` runs from the
driver's own folder with `GH_REPO` (C21.5), `boxgit.repo` reads a repository's name from an origin
URL and no name runs no `gh` (C21.6)."""

import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_docker import docker_box_runs, fake_docker
from driver.tests.test_box_git import (
    SPEC_DRIFT_LINE,
    box_config,
    fakes,
    last,
    plant,
    planted,
    run_steps,
    touch,
)
from driver.tests.test_dry_run import SCRIPT_TEMPLATE, drift_of, git
from driver.tests.test_github import fake_gh
from driver.tests.test_halt import STAND_IN, new_group, stop
from driver.tests.test_halt_report import ISSUES, SESSION
from driver.tests.test_once import DASHED, OPENED, STEP_PR, driver_copy
from driver.tests.test_tree import behind

# Put at the top of the fake gh's script: each call appends where it ran and its GH_REPO.
WHERE = """import os as _os
import json as _json
from pathlib import Path as _Path

with (_Path(__file__).resolve().parent / "where.jsonl").open("ab") as _where:
    _line = {"cwd": _os.getcwd(), "repo": _os.environ.get("GH_REPO")}
    _where.write(_json.dumps(_line).encode("utf-8") + b"\\n")
"""
# C25.16's read on a copy: the project is mounted read-only, so the script runs on a copy of it.
COMMAND = [
    "sh",
    "-c",
    'cp -a /work /tmp/w && cd /tmp/w && exec python "$@"',
    "sh",
    "scripts/spec-drift.py",
    "--out",
    "/out/spec-drift.json",
    "--cache",
    "/out/cache.json",
]


def where_gh(folder, **kwargs):
    # fake_gh's program, recording each call's cwd and GH_REPO in where.jsonl beside it.
    program = fake_gh(folder, **kwargs)
    script = folder / ("fake.py" if os.name == "nt" else "gh")
    text = script.read_bytes().decode("utf-8")
    shebang = ""
    if text.startswith("#!"):
        shebang, _, text = text.partition("\n")
        shebang += "\n"
    script.write_bytes((shebang + WHERE + text).encode("utf-8"))
    return program


def wheres(folder):
    path = Path(folder) / "where.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_bytes().decode("utf-8").splitlines()]


def same(path):
    # A temporary folder may be read by its 8.3 short name on one side and its long one on the other.
    return os.path.normcase(os.path.realpath(path))


def stand_in(cwd, pairs):
    return next((name for path, name in pairs if same(path) == same(cwd)), "other")


def drift_checkout(root):
    # BoxGitTest.drift_checkout's: a planted checkout whose spec-drift.py also says where it ran.
    project = behind(root)
    planted_path = repr((root / "planted.txt").as_posix())
    script = SCRIPT_TEMPLATE.format(drift=json.dumps(drift_of(DASHED)))
    script += SPEC_DRIFT_LINE.replace("__PLANTED__", planted_path)
    (project / "scripts" / "spec-drift.py").write_bytes(script.encode("utf-8"))
    git(project, "commit", "-am", "spec-drift.py says where it ran")
    plant(root, project)
    return project


def mounts(args):
    # The target and the source of each --mount, in order.
    found = []
    for index, arg in enumerate(args[:-1]):
        if arg == "--mount":
            keys = dict(part.split("=", 1) for part in args[index + 1].split(",") if "=" in part)
            found.append((keys.get("target"), keys.get("source")))
    return found


def secrets_in(root):
    secrets = root / "secrets.env"
    secrets.write_bytes(b"GH_TOKEN=x\n")
    return secrets


class BoxDriftTest(unittest.TestCase):
    def scratch(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        return Path(root)

    def test_spec_drift_in_the_box(self):
        # C21.4, as C25.16 replaces it: boxed, run_drift runs spec-drift.py in the session's image,
        # on a copy of the project mounted read-only at /work, the temporary folder at /out, and
        # keeps today's lines for an exit and for no JSON.
        boxgit = importlib.import_module("driver.boxgit")
        preflight = importlib.import_module("driver.preflight")
        root = self.scratch()
        project = drift_checkout(root)
        secrets = secrets_in(root)
        (root / "docker").mkdir()
        docker = fake_docker(root / "docker")
        (root / "home").mkdir()
        script = project / "scripts" / "spec-drift.py"

        touch(project)
        with boxgit.held(docker, "img:1", str(secrets), str(project), str(root / "home")):
            drift, reason = preflight.run_drift(project)
            # Read before the two later runs, which are boxed sh runs too.
            python = [
                args
                for args in docker_box_runs(root / "docker")
                if "img:1" in args and args[args.index("img:1") + 1 :][:1] == ["sh"]
            ]
            script.write_bytes(b"import sys\nsys.exit(3)\n")
            _, exit_3 = preflight.run_drift(project)
            script.write_bytes(b"pass\n")
            _, no_json = preflight.run_drift(project)
        after, targets, work, readonly = False, [], False, False
        if python:
            after = python[0][python[0].index("img:1") + 1 :]
            targets = [target for target, _ in mounts(python[0])]
            work = any(t == "/work" and same(s) == same(project) for t, s in mounts(python[0]))
            texts = [arg for arg in python[0] if ",target=/work" in arg]
            readonly = len(texts) == 1 and texts[0].endswith(",target=/work,readonly")

        self.assertEqual(
            (
                reason,
                drift == drift_of(DASHED),
                len(python),
                after == COMMAND,
                targets == ["/work", "/out"],
                work,
                readonly,
                [line for line in planted(root) if line.startswith("spec-drift ")],
                exit_3 == "cannot read the project: scripts/spec-drift.py exited 3",
                no_json == "cannot read the project: scripts/spec-drift.py wrote no JSON",
            ),
            (None, True, 1, True, True, True, True, ["spec-drift box"], True, True),
        )

    def halt(self, root):
        # C21.9's halt, as BoxGitTest.test_halt_reports_from_the_box sets it up, with the recorder:
        # returns the copy, the checkout, and whether it said "halt: reported on #4".
        lock = importlib.import_module("driver.lock")
        project = behind(root)
        plant(root, project)
        copy = driver_copy(root)
        (root / "gh").mkdir()
        gh = where_gh(root / "gh", issues=ISSUES)
        (root / "docker").mkdir()
        docker = fake_docker(root / "docker")
        secrets = secrets_in(root)
        state = root / "state"
        state.mkdir()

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
        said = [
            line
            for line in out.splitlines()
            if line.startswith(("halt: reported", "halt: no report"))
        ]
        return copy, project, said == ["halt: reported on #4"]

    def test_gh_runs_from_home(self):
        # C21.5: boxed, every gh call of a step, status, off and a halt's report runs from the
        # driver's own folder with GH_REPO the origin's name, never in the checkout.
        importlib.import_module("driver.boxgit")
        root = self.scratch()
        project = behind(root)
        plant(root, project)
        copy, claude, _ = fakes(root)
        (root / "gh2").mkdir()
        runs = [{"status": "completed", "conclusion": "success"}]
        gh = where_gh(root / "gh2", runs=runs, prs=[STEP_PR])
        config, docker, _, _ = box_config(root, project)
        state = str(root / "state")
        flags = ["--config", str(config), "--state", state, "--gh", gh, "--docker", docker]
        adds = []
        touch(project)
        code_a, out_a, _ = run_steps(copy, "--once", *flags, "--claude", claude)
        adds.append(len(wheres(root / "gh2")))
        for command in ("status", "off"):
            touch(project)
            run_steps(copy, command, *flags)
            adds.append(len(wheres(root / "gh2")) - sum(adds))

        root_b = self.scratch()
        copy_b, project_b, halt_said = self.halt(root_b)
        adds.append(len(wheres(root_b / "gh")))

        cwds, repos = set(), set()
        for part, home, checkout, folder in (
            (root, copy, project, root / "gh2"),
            (root_b, copy_b, project_b, root_b / "gh"),
        ):
            for line in wheres(folder):
                cwds.add(stand_in(line["cwd"], [(home, "<home>"), (checkout, "<project>")]))
                repo = line["repo"]
                repos.add("<root>/remote" if repo == f"{part.name}/remote" else repo)

        self.assertEqual(
            (
                code_a,
                last(out_a) == OPENED and halt_said,
                min(adds) > 0,
                sorted(cwds),
                sorted(repos, key=str),
            ),
            (0, True, True, ["<home>"], ["<root>/remote"]),
        )

    def test_repo_from_origin(self):
        # C21.6: repo gives owner/name from an origin URL, None when it names none; boxed with such
        # an origin, no gh runs and pr_state reports it as a gh that cannot start.
        boxgit = importlib.import_module("driver.boxgit")
        github = importlib.import_module("driver.github")
        urls = (
            "https://github.com/O/R.git",
            "https://github.com/O/R/",
            "git@github.com:O/R.git",
            "ssh://git@github.com/O/R",
            "C:/tmp/x/remote.git",
            r"C:\tmp\x\remote.git",
            "",
            "origin",
            "R.git",
        )
        results = [boxgit.repo(url) for url in urls]
        wanted = ("O/R", "O/R", "O/R", "O/R", "x/remote", "x/remote", None, None, None)

        root = self.scratch()
        git(root, "init", "-q", "p")
        project = root / "p"
        (root / "gh").mkdir()
        gh = fake_gh(root / "gh")
        (root / "docker").mkdir()
        docker = fake_docker(root / "docker")
        secrets = secrets_in(root)
        (root / "home").mkdir()
        with boxgit.held(docker, "img:1", str(secrets), str(project), str(root / "home")):
            reason = github.pr_state(project, gh, 7)[4]

        self.assertEqual(
            (
                [f"{i}:{r}" for i, (r, w) in enumerate(zip(results, wanted)) if r != w],
                reason == "gh pr view exited 127",
                (root / "gh" / "calls.jsonl").exists(),
            ),
            ([], True, False),
        )


if __name__ == "__main__":
    unittest.main()
