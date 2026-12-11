"""The driver's git runs with the project's hooks and core.fsmonitor off (Day 20, N47).

A session can write the project's .git, and the host runs git there at every step. Git reads the
GIT_CONFIG_COUNT pairs of its environment above every configuration file, the checkout's
.git/config included, so the two settings below win over a core.hooksPath or core.fsmonitor a
session writes there. run-steps.py's main() holds them in os.environ for as long as it runs, so
every program the driver starts inherits them; a session is started with the environment main()
was started with (session_env)."""

import contextlib
import os
from pathlib import Path

# The driver's own folder, with no hook in it: the container does not mount it, so no session
# writes it.
NO_HOOKS = (Path(__file__).resolve().parent / "nohooks").as_posix()
SETTINGS = (("core.hooksPath", NO_HOOKS), ("core.fsmonitor", "false"))

# The environment main() was started with, while held() is in force; None outside it.
started = None


def count(env):
    # GIT_CONFIG_COUNT as a number: a count that is not ASCII digits only counts as 0 (C20.2).
    value = env.get("GIT_CONFIG_COUNT", "")
    return int(value) if value.isascii() and value.isdigit() else 0


def pairs(env):
    """The GIT_CONFIG_ entries that add the two settings after the pairs env holds, or {} when
    env already ends in them (C20.2)."""
    have = count(env)
    first = have - len(SETTINGS)
    if first >= 0 and all(
        env.get(f"GIT_CONFIG_KEY_{first + i}") == key
        and env.get(f"GIT_CONFIG_VALUE_{first + i}") == value
        for i, (key, value) in enumerate(SETTINGS)
    ):
        return {}
    added = {"GIT_CONFIG_COUNT": str(have + len(SETTINGS))}
    for i, (key, value) in enumerate(SETTINGS):
        added[f"GIT_CONFIG_KEY_{have + i}"] = key
        added[f"GIT_CONFIG_VALUE_{have + i}"] = value
    return added


def put_back(environ, saved):
    # Each key as it was before held(): set again, or taken out where it was not there.
    for key, value in saved.items():
        if value is None:
            environ.pop(key, None)
        else:
            environ[key] = value


@contextlib.contextmanager
def held(environ=None):
    """Puts pairs(environ) into environ, os.environ by default, for the block, and puts each key
    back as it was when the block returns or raises (C20.10)."""
    global started
    environ = os.environ if environ is None else environ
    before, outer = dict(environ), started
    added = pairs(environ)
    saved = {key: environ.get(key) for key in added}
    environ.update(added)
    started = before
    try:
        yield
    finally:
        started = outer
        put_back(environ, saved)


def session_env():
    # The environment a session starts with: main()'s own, without the two settings, or None (the
    # driver's environment as it is) when held() is not in force (C20.3).
    return None if started is None else dict(started)
