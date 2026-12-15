"""to_main brings a clean project to main before --once decides: when the project is on another
branch, or its main is not origin/main, it fetches, switches to main and fast-forwards main to
origin/main. A checkout on a branch of the step moves only when that branch holds a commit of its
own and origin/main holds it, merged on GitHub. It runs no other git command that changes the
project. Standard library only."""

import os

from driver import boxgit, containers
from driver.decide import _is_branch_of


def _run(git, project, args):
    # One git command, its prompts off; returns its exit code.
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    seconds = containers.BOUND_SECONDS
    done = boxgit.run(git, args, seconds, cwd=project, capture_output=True, env=env)
    return done.returncode


def to_main(project, facts, step, git=None):
    # Returns (moved, line): moved is True when it ran git commands, so the caller reads the facts
    # again; line is a park line, or None. A dirty tree and a detached HEAD are left to decide(),
    # which parks on them: a reset, stash or clean would lose work (rule 7 and "Recovery" in
    # plan.md). A branch of the step is left to decide() too, unless it is the branch checked out,
    # holds a commit of its own, and origin/main holds that commit: the step's pull request was
    # merged, and the step's own branch has nothing more to take. No git given is boxgit's: the
    # session's image when the driver is boxed, the host's git when not.
    if git is None:
        git = boxgit.prefix(project)
    if facts.dirty or facts.branch is None or facts.origin_main is None:
        return False, None
    names = (*facts.branches, *facts.remote_branches)
    own = False
    if step.kind == "step" and any(_is_branch_of(step, name) for name in names):
        if not _is_branch_of(step, facts.branch):
            return False, None
        # A branch with no commit of its own (main's head, or behind it) was merged by nobody.
        if _run(git, project, ["merge-base", "--is-ancestor", "HEAD", "main"]) == 0:
            return False, None
        own = True
    if facts.branch == "main" and facts.main == facts.origin_main:
        return False, None
    commands = [["fetch", "origin"]]
    if own:
        # Read after the fetch: the merge on GitHub may be newer than the checkout's origin/main.
        commands.append(["merge-base", "--is-ancestor", "HEAD", "origin/main"])
    if facts.branch != "main":
        commands.append(["switch", "main"])
    commands.append(["merge", "--ff-only", "origin/main"])
    for args in commands:
        code = _run(git, project, args)
        if args[0] == "merge-base":
            # Not merged, or a squash or rebase merge: the tree stays, and decide() parks on it.
            merged = code == 0
            if not merged:
                return True, None
            continue
        if code != 0:
            line = f"park: cannot bring the project to main: git {args[0]} exited {code}"
            return True, line
    return True, None
