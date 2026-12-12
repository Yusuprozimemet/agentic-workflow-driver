"""Where the driver's commands on the project's checkout run (Day 21, N53). While held() is in force
the driver is boxed: each git command on the checkout runs in a container of the session's image
with the project alone mounted, so a hook or a .git/config key a session plants runs a program in
the box, not on the host. Outside it everything is as before Day 21: prefix() is ("git",) and
nothing runs in a container. held() starts no program; it is set once per run as hostgit.held is,
so a git call added later is boxed without being told."""

import contextlib
import os
import subprocess
from collections import namedtuple

Box = namedtuple("Box", "docker image secrets project home")

# The box while held() is in force; None outside it. home is the driver's own folder, where gh
# runs once boxed (Track B).
current = None


@contextlib.contextmanager
def held(docker, image, secrets, project, home):
    """Boxes the driver for the block: prefix() and read() run git in the session's image. The box
    in force before is put back when the block returns or raises (C21.2)."""
    global current
    outer = current
    current = Box(os.fspath(docker), image, os.fspath(secrets), os.fspath(project), os.fspath(home))
    try:
        yield
    finally:
        current = outer


def prefix(project):
    # The command git runs as: the host's git, or, boxed, git in the session's image with the
    # project, resolved as box.command resolves it, mounted at /work and nothing else (C21.2).
    if current is None:
        return ("git",)
    return (
        current.docker,
        "run",
        "--rm",
        "--env-file",
        current.secrets,
        "-e",
        "GIT_TERMINAL_PROMPT=0",
        "--mount",
        f"type=bind,source={os.path.realpath(project)},target=/work",
        "-w",
        "/work",
        current.image,
        "git",
    )


def read(project, *args):
    # git's output as text, or None when it cannot be started or exits non-zero, as home.git reads.
    try:
        result = subprocess.run(
            [*prefix(project), *args], cwd=project, capture_output=True, check=False
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.decode("utf-8", errors="replace")
