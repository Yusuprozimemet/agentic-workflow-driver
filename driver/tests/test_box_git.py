"""Day 21's boxed git, C21.2 for now (Track A2 adds C21.1, C21.3, C21.8 and C21.9 to this file):
`boxgit.prefix` names the session's image and mounts the project alone, and `held` starts no
program."""

import importlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_docker import docker_calls, fake_docker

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


if __name__ == "__main__":
    unittest.main()
