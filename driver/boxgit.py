"""Where the driver's commands on the project's checkout run (Day 21, N53). While held() is in force
the driver is boxed: each git command on the checkout runs in a container of the session's image
with the project alone mounted, so a hook or a .git/config key a session plants runs a program in
the box, not on the host. Outside it everything is as before Day 21: prefix() is ("git",) and
nothing runs in a container. held() starts no program; it is set once per run as hostgit.held is,
so a git call added later is boxed without being told. Boxed, gh runs from home, the driver's own
folder, with GH_REPO the origin's name, never in the checkout (Track B). Each boxed git command runs
as a container of its own name, recorded and bounded by driver.containers (Day 22)."""

import contextlib
import os
import re
import subprocess
from collections import namedtuple

from driver import containers

Box = namedtuple("Box", "docker image secrets project home state")

# The box while held() is in force; None outside it. home is the driver's own folder, where gh
# runs once boxed (Track B); state the folder that records its helper containers, or None.
current = None
# The origin's owner/name, read at the first gh call of a box and kept until held() returns.
_UNREAD = object()
_named = _UNREAD
# The origin's URL, read once a box: gh is given the one the reviewer's clone is made from.
_url = _UNREAD


@contextlib.contextmanager
def held(docker, image, secrets, project, home, state=None):
    """Boxes the driver for the block: prefix() and read() run git in the session's image. The box
    in force before is put back when the block returns or raises (C21.2)."""
    global current, _named, _url
    outer = current
    outer_named = _named
    outer_url = _url
    current = Box(
        os.fspath(docker),
        image,
        os.fspath(secrets),
        os.fspath(project),
        os.fspath(home),
        os.fspath(state) if state is not None else None,
    )
    _named = _UNREAD
    _url = _UNREAD
    try:
        yield
    finally:
        current = outer
        _named = outer_named
        _url = outer_url


def prefix(project, secrets=None):
    # The command git runs as: the host's git, or, boxed, git in the session's image with the
    # project, resolved as box.command resolves it, mounted at /work and nothing else (C21.2).
    # secrets, when given, is the --env-file in place of the box's: the reviewer's clone has its own.
    if current is None:
        return ("git",)
    return (
        current.docker,
        "run",
        "--rm",
        "--env-file",
        current.secrets if secrets is None else os.fspath(secrets),
        "-e",
        "GIT_TERMINAL_PROMPT=0",
        "--mount",
        f"type=bind,source={os.path.realpath(project)},target=/work",
        "-w",
        "/work",
        current.image,
        "git",
    )


def run(git, args, seconds, **kwargs):
    # git with its arguments, as subprocess.run gives it. Boxed, it runs as a container of its own
    # name, recorded in the box's state and killed past seconds (code None); else as before.
    if list(git[1:3]) == ["run", "--rm"]:
        command = containers.named([*git, *args], containers.name("git"))
        state = current.state if current is not None else None
        return containers.run(command, seconds, state=state, **kwargs)
    return subprocess.run([*git, *args], check=False, **kwargs)


def read(project, *args):
    # git's output as text, or None when it cannot be started or exits non-zero, as home.git reads.
    try:
        result = run(
            prefix(project), args, containers.BOUND_SECONDS, cwd=project, capture_output=True
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout.decode("utf-8", errors="replace")


def repo(url):
    # owner/name from an origin URL as `git ls-remote --get-url origin` prints it: a trailing /
    # and then a trailing .git taken off, split at every /, \ and :, its last two non-empty parts
    # joined by /. Fewer than two parts give None, and then no gh runs (C21.6).
    url = url.removesuffix("/")
    url = url.removesuffix(".git")
    parts = [part for part in re.split(r"[/\\:]", url) if part]
    if len(parts) < 2:
        return None
    return "/".join(parts[-2:])


def origin():
    # The project's origin URL, stripped; None outside a box or when git fails. Read once a box.
    global _url
    if current is None:
        return None
    if _url is _UNREAD:
        url = read(current.project, "ls-remote", "--get-url", "origin")
        _url = url.strip() if url is not None else None
    return _url


def gh_place(project):
    # Where gh runs and what it adds to its environment: the checkout and nothing, or, boxed, the
    # driver's own folder and GH_REPO, so gh reads no .git a session can write (C21.5). None when
    # the origin names no repository: then no gh runs.
    global _named
    if current is not None:
        if _named is _UNREAD:
            url = origin()
            _named = repo(url) if url is not None else None
        if _named is None:
            return None
        return current.home, {"GH_REPO": _named}
    return project, {}
