"""The driver's own git runs with the project's hooks and core.fsmonitor off (C20.1): programs a
session plants in the project's .git do not run for --once or --dry-run. hostgit.pairs adds the two
settings after the pairs the environment already holds (C20.2); a session is started with the
environment the driver was started with (C20.3); and main() holds the settings for as long as it
runs and puts the environment back when it returns or raises (C20.10). Each driver run gets an
environment the test builds, with only the GIT_CONFIG_ keys the test names."""

import importlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.test_dry_run import git
from driver.tests.test_github import fake_gh
from driver.tests.test_once import OPENED, STEP_PR, driver_copy, fake_claude, write_config
from driver.tests.test_tree import behind

NAMES = ("hooks/post-checkout", "hooks/post-merge", "hooks/reference-transaction", "fsmonitor")
# The fake claude's `do`: it records the GIT_CONFIG_ keys of the session's environment.
DO = (
    '(folder / "env.json").write_bytes(json.dumps({k: v for k, v in os.environ.items() '
    'if k.startswith("GIT_CONFIG_")}).encode("utf-8"))'
)
NICKNAME = {
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "user.nickname",
    "GIT_CONFIG_VALUE_0": "maintainer",
}


def masked(d):
    # The driver's nohooks folder is an absolute path that differs between machines.
    return {k: "<nohooks>" if v.endswith("/nohooks") else v for k, v in d.items()}


def known(d, named):
    # The name of the value d equals in named, or "other" and its count: a failure prints a short
    # fixed line, where a whole dict would be cut by unittest.
    for name, value in named.items():
        if d == value:
            return name
    return f"other, count {d.get('GIT_CONFIG_COUNT')}"


def built_env(extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_CONFIG_")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.update(extra or {})
    return env


def run(script, *args, extra=None):
    done = subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        check=False,
        env=built_env(extra),
    )
    return done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8")


def last(out):
    lines = out.splitlines()
    return lines[-1] if lines else None


def plant(project, ran):
    # Each program appends its name to ran; the hooks end 0, since a reference-transaction that
    # fails aborts the git command, and fsmonitor ends 1, so git falls back to its own scan.
    for name in NAMES:
        code = 1 if name == "fsmonitor" else 0
        body = f"#!/bin/sh\necho {Path(name).name} >> '{ran.as_posix()}'\nexit {code}\n"
        path = project / ".git" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        # Bytes with LF endings: a carriage return breaks an sh script.
        path.write_bytes(body.encode("utf-8"))
        path.chmod(0o755)
    git(project, "config", "core.fsmonitor", (project / ".git" / "fsmonitor").as_posix())


def names(ran):
    if not ran.exists():
        return []
    return sorted(set(ran.read_bytes().decode("utf-8").splitlines()))


class HostGitTest(unittest.TestCase):
    def scratch(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        return Path(root)

    def once_on(self, root, project, do="", extra=None):
        copy = driver_copy(root)
        claude_dir, gh_dir = root / "claude", root / "gh"
        claude_dir.mkdir()
        gh_dir.mkdir()
        claude = fake_claude(claude_dir, do=do)
        gh = fake_gh(gh_dir, runs=[{"status": "completed", "conclusion": "success"}], prs=[STEP_PR])
        config = write_config(root, project)
        flags = ["--config", str(config), "--state", str(root / "state"), "--claude", claude]
        return run(copy / "run-steps.py", "--once", *flags, "--gh", gh, extra=extra)

    def test_planted_programs_do_not_run(self):
        # (a) --once brings the project to main with its own git: no planted program runs.
        root = self.scratch()
        project = behind(root)
        plant(project, root / "ran.txt")
        code_a, out_a, _ = self.once_on(root, project)
        ran_a = names(root / "ran.txt")
        branch_a = git(project, "branch", "--show-current").stdout.strip()
        on_origin_a = (
            git(project, "rev-parse", "main").stdout
            == git(project, "rev-parse", "origin/main").stdout
        )

        # (b) --dry-run reads the project's state with its own git: no planted program runs.
        root2 = self.scratch()
        project = behind(root2)
        plant(project, root2 / "ran.txt")
        copy = driver_copy(root2)
        code_b, out_b, _ = run(copy / "run-steps.py", "--dry-run", "--project", str(project))
        ran_b = names(root2 / "ran.txt")

        # The run's other facts are one bool, so the line a failure prints stays under unittest's
        # 80 characters and holds the names that ran, unshortened.
        rest = (code_a, last(out_a), branch_a, on_origin_a, code_b, last(out_b)) == (
            0,
            OPENED,
            "main",
            True,
            1,
            "park: the project is on day-05/close-the-day, not on main",
        )
        self.assertEqual((rest, " ".join(ran_a), " ".join(ran_b)), (True, "", ""))

    def test_session_keeps_its_environment(self):
        seen = []
        for extra in (None, NICKNAME):
            root = self.scratch()
            project = behind(root)
            self.once_on(root, project, do=DO, extra=extra)
            path = root / "claude" / "env.json"
            env = masked(json.loads(path.read_bytes())) if path.exists() else None
            seen.append(
                "no file" if env is None else known(env, {"none": {}, "nickname": NICKNAME})
            )
        self.assertEqual(tuple(seen), ("none", "nickname"))

    def test_main_sets_and_puts_back(self):
        spec = importlib.util.spec_from_file_location("run_steps", ROOT / "run-steps.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        three = {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "user.nickname",
            "GIT_CONFIG_VALUE_0": "m",
        }

        def keys():
            return masked({k: v for k, v in os.environ.items() if k.startswith("GIT_CONFIG_")})

        state = self.scratch()
        seen = {}

        def stores(*args, **kwargs):
            seen.update(keys())
            return 0

        def raises(*args, **kwargs):
            raise RuntimeError("halt")

        with mock.patch.dict(os.environ, three):
            for key in [k for k in os.environ if k.startswith("GIT_CONFIG_") and k not in three]:
                del os.environ[key]
            with mock.patch.object(module.switches, "halt", stores):
                code = module.main(["halt", "--state", str(state)])
            after_a = keys()
            raised = None
            with mock.patch.object(module.switches, "halt", raises):
                try:
                    module.main(["halt", "--state", str(state)])
                except RuntimeError as error:
                    raised = type(error).__name__
            after_b = keys()

        seven = {
            **three,
            "GIT_CONFIG_COUNT": "3",
            "GIT_CONFIG_KEY_1": "core.hooksPath",
            "GIT_CONFIG_VALUE_1": "<nohooks>",
            "GIT_CONFIG_KEY_2": "core.fsmonitor",
            "GIT_CONFIG_VALUE_2": "false",
        }
        named = {"count 1": three, "count 3": seven}
        got = (known(seen, named), code, known(after_a, named), raised, known(after_b, named))
        self.assertEqual(got, ("count 3", 0, "count 1", "RuntimeError", "count 1"))


class HostGitPairsTest(unittest.TestCase):
    def test_pairs_after_the_environments_own(self):
        # Imported here, not at the top: on main it fails this test alone (ModuleNotFoundError).
        hostgit = importlib.import_module("driver.hostgit")

        def shape(d):
            # pairs' result as "<count>:<i>,<j>", the count and the numbers of the two settings, ""
            # for {}, "other" for anything else: a failure prints a short fixed line.
            d = {k: "<nohooks>" if v == hostgit.NO_HOOKS else v for k, v in d.items()}
            if not d:
                return ""
            found = [
                k for k, v in d.items() if k.startswith("GIT_CONFIG_KEY_") and v == "core.hooksPath"
            ]
            try:
                i = int(found[0].removeprefix("GIT_CONFIG_KEY_")) if len(found) == 1 else None
            except ValueError:
                i = None
            if i is None:
                return "other"
            count = d.get("GIT_CONFIG_COUNT")
            rebuilt = {
                "GIT_CONFIG_COUNT": count,
                f"GIT_CONFIG_KEY_{i}": "core.hooksPath",
                f"GIT_CONFIG_VALUE_{i}": "<nohooks>",
                f"GIT_CONFIG_KEY_{i + 1}": "core.fsmonitor",
                f"GIT_CONFIG_VALUE_{i + 1}": "false",
            }
            return f"{count}:{i},{i + 1}" if d == rebuilt else "other"

        held = {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "user.nickname",
            "GIT_CONFIG_VALUE_0": "m",
        }
        ending = {
            **held,
            "GIT_CONFIG_COUNT": "3",
            "GIT_CONFIG_KEY_1": "core.hooksPath",
            "GIT_CONFIG_VALUE_1": hostgit.NO_HOOKS,
            "GIT_CONFIG_KEY_2": "core.fsmonitor",
            "GIT_CONFIG_VALUE_2": "false",
        }
        path = Path(hostgit.NO_HOOKS)
        # The folder: absolute, no backslash, nohooks beside hostgit.py, and only its README.md.
        folder = (
            path.is_absolute(),
            "\\" in hostgit.NO_HOOKS,
            path.name,
            path.parent == Path(hostgit.__file__).resolve().parent,
            sorted(os.listdir(path)),
        ) == (True, False, "nohooks", True, ["README.md"])
        got = (
            shape(hostgit.pairs({})),
            shape(hostgit.pairs(held)),
            shape(hostgit.pairs(ending)),
            [shape(hostgit.pairs({"GIT_CONFIG_COUNT": c})) for c in ("", "x", "-1", "1.5")],
            folder,
        )
        self.assertEqual(got, ("2:0,1", "3:1,2", "", ["2:0,1", "2:0,1", "2:0,1", "2:0,1"], True))


if __name__ == "__main__":
    unittest.main()
