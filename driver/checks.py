"""What is checked before a step starts: that the project is not the driver's own repository, and
whether the next step may start, waits or parks."""

import os
import re
import subprocess
from collections import namedtuple
from pathlib import Path

from driver import boxgit, github, issues, lock, runlog, tree
from driver.decide import _is_branch_of, decide
from driver.phone import write_halt
from driver.preflight import kit_lines
from driver.steps import classify

# kind is "start", "running" (a live session), "wait", "park" or "end"; ready() says which, and why.
# drift is the one ready() decided from when it read the kit again after the tree moved, else None.
Ready = namedtuple("Ready", "kind line code sentence open_list drift branch", defaults=(None, None))


def halted_line(halt):
    return f"cannot start: halted: `{halt}` exists; run-steps.py clear removes it"


def remote_url(folder):
    # The origin's URL, or None. With no origin, git ls-remote --get-url prints the word "origin"
    # back, so that word is no URL: two folders with no origin are not one repository.
    try:
        done = subprocess.run(
            ["git", "ls-remote", "--get-url", "origin"],
            cwd=folder,
            capture_output=True,
            check=False,
        )
    except OSError:
        return None
    if done.returncode != 0:
        return None
    return url_of(done.stdout.decode("utf-8", errors="replace"))


# scheme://[user@]host[:port]/path, any scheme but file; and, with no ://, the scp form
# [user@]host:path, its host two characters or more with no /, so a drive path C:/x stays a path.
SCHEME_URL_RE = re.compile(
    r"(?!file://)[A-Za-z][\w+.-]*://(?:[^@/]*@)?(?P<host>[^/:@]+)(?::\d*)?(?P<path>/.*)"
)
SCP_URL_RE = re.compile(r"(?![A-Za-z][\w+.-]*://)(?:[^@/:]+@)?(?P<host>[^/:@]{2,}):(?P<path>.+)")


def url_of(text):
    # The URL git printed, or None: a read that failed, nothing, or the word "origin" is no URL.
    # A remote URL is host/path: scheme, user and port dropped, .git and / trimmed, case folded.
    text = (text or "").strip()
    if text in ("", "origin"):
        return None
    # The scheme form first: the scp form would read "https" as the host of an https URL.
    match = SCHEME_URL_RE.fullmatch(text) or SCP_URL_RE.fullmatch(text)
    if match is None:
        return text
    host = match["host"].lower()
    rest = match["path"].removesuffix("/").removesuffix(".git").removesuffix("/").removeprefix("/")
    if host == "github.com":
        rest = rest.lower()
    return f"{host}/{rest}"


def own_repository(home, project):
    # True when the project is the driver's own folder, or when both folders share an origin URL.
    # The project's origin is read where its git runs, in the box when the driver is boxed; the
    # driver's own folder is no session's, so its origin is read on the host.
    if os.path.normcase(str(Path(project).resolve())) == os.path.normcase(
        str(Path(home).resolve())
    ):
        return True
    url = url_of(boxgit.read(project, "ls-remote", "--get-url", "origin"))
    return url is not None and url == remote_url(home)


def container_running(docker, name):
    # True when docker says the container runs. A docker that cannot run says it does not, so the
    # rows below decide as they do without a container.
    try:
        done = subprocess.run(
            [docker, "inspect", "--format", "{{.State.Running}}", name],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return False
    return done.stdout.strip() == "true"


def lone_branch(project, line, step, facts):
    # The branch a stop left (N61), when decide parked on it: a branch of the step, local only, with
    # no commit of its own. None in any other case. The tree is clean here: decide parks on a dirty
    # tree first. The read runs only when the line names such a branch.
    for head in ("park: the project is on ", "park: a branch of this step exists: "):
        if line.startswith(head):
            name = line[len(head) :].removesuffix(", not on main")
            break
    else:
        return None
    if step.kind != "step" or not _is_branch_of(step, name):
        return None
    if name not in facts.branches or name in facts.remote_branches:
        return None
    if (
        tree._run(boxgit.prefix(project), project, ["merge-base", "--is-ancestor", name, "main"])
        != 0
    ):
        return None
    return name


def ready(args, project, read_facts, drift, boxed=False):
    # The step --once would reach, as a Ready. Nothing is printed and no park issue is opened here:
    # stopped() and finish() do both, so that `on` ends its run through the same lines.
    halt = os.path.join(args.state, "halt")
    if os.path.exists(halt):
        return Ready("end", halted_line(halt), 2, None, [])
    open_list, reason = issues.open_issues(project, args.gh)
    if reason:
        return Ready("end", f"cannot read the project: {reason}", 2, None, [])
    # The lowest-numbered STOP issue; only the maintainer's own, as open_issues reads them.
    stops = [issue for issue in open_list if issue["title"].startswith("STOP")]
    if stops:
        number = stops[0]["number"]
        write_halt(args.state, f"STOP issue #{number}")
        text = f"cannot start: halted: the STOP issue #{number} is open;"
        return Ready("end", f"{text} close it, then run-steps.py clear", 2, None, open_list)
    # A live session is waited on, and the rows below are not read until it ends.
    live, pid, reason = runlog.live_session(args.state)
    if live:
        line = f"wait: session `{live}` is still running (pid {pid})"
        return Ready("running", line, 0, None, open_list)
    # A session in a container may outlive its docker client, so a gone pid does not end the wait
    # while docker says the container runs.
    if boxed:
        session, name = runlog.live_container(args.state)
        if name and container_running(args.docker, name):
            line = f"wait: session `{session}` is still running (container `{name}`)"
            return Ready("running", line, 0, None, open_list)
    # A start that took over a lock with no log has nothing to say what the last driver left.
    old = lock.took_over(args.state)
    if old is not None and not os.path.exists(runlog.path(args.state)):
        line = f"park: the run log is missing, and a lock shows a driver ran (pid {old})"
        return Ready("park", line, 1, drift["now"]["next_step"], open_list)
    # A torn log parks here, unless its own park is open: that one waits at row 3, with no comment.
    parks = [issue for issue in open_list if "parked" in issue["labels"]]
    if reason and f"park: {reason}" not in [issue["title"] for issue in parks]:
        return Ready("park", f"park: {reason}", 1, drift["now"]["next_step"], open_list)
    parked = [f"#{issue['number']}" for issue in parks]
    if parked:
        return Ready("end", f"wait: parked {', '.join(parked)}", 0, None, open_list)
    facts = read_facts(project)
    # Read before decide, so that every park below can name the step it parked on.
    sentence = drift["now"]["next_step"]

    # The drift read again after the tree moved, which every Ready below carries; None with no read.
    fresh = None

    def parked_on(line):
        return Ready("park", line, 1, sentence, open_list, fresh)

    def own(drift):
        # Row 4: only the maintainer's own pull requests hold the step, and while one is open the
        # tree is not touched. No open pull request, no read. Returns (drift, None), or (None, a
        # Ready that ends the run).
        if drift["now"]["open_prs"]:
            numbers, line = github.mine(project, args.gh)
            if line:
                return None, Ready("end", line, 2, sentence, open_list)
            kept = [pr for pr in drift["now"]["open_prs"] if pr["number"] in numbers]
            drift = {**drift, "now": {**drift["now"], "open_prs": kept}}
        return drift, None

    drift, ended = own(drift)
    if ended:
        return ended
    if not drift["now"]["open_prs"]:
        moved, line = tree.to_main(project, facts, classify(sentence))
        if line:
            return parked_on(line)
        if moved:
            # The facts first, as before: the kit's read takes minutes in the box, and a merge that
            # lands meanwhile must not make decide() park on facts read after it.
            before, facts = facts, read_facts(project)
            # to_main also says moved when it only fetched, on a step's branch not merged: then
            # nothing moved, decide() parks, and the kit is not read again.
            if (facts.branch, facts.main) != (before.branch, before.main):
                # The step is main's, as it stands after the move: its spec is read again.
                lines, drift = kit_lines(project)
                if lines:
                    return Ready("end", "\n".join(lines), 2, sentence, open_list)
                sentence = drift["now"]["next_step"]
                drift, ended = own(drift)
                if ended:
                    return ended
                fresh = drift
    action = decide(drift, facts)
    # A phase's end is answered by a closed parked issue of its exact title (decide's `answered`), or
    # by a chain record of level 3: a phase end chained once runs no second audit.
    answered = None
    if action.kind == "park" and action.line.startswith("park: the end of Phase "):
        answered, reason = issues.closed_parks(project, args.gh)
        if reason:
            return Ready("end", f"cannot read the project: {reason}", 2, sentence, open_list)
        answered = answered | runlog.chained(args.state)
        action = decide(drift, facts, answered)
    if action.kind != "start":
        if action.kind == "park":
            branch = lone_branch(project, action.line, classify(sentence), facts)
            return Ready("park", action.line, 1, sentence, open_list, fresh, branch)
        return Ready("wait", action.line, 0, sentence, open_list, fresh)
    line = github.evidence_line(project, args.gh, facts.origin_main)
    if line:
        if line.startswith("park:"):
            return parked_on(line)
        return Ready("end", line, 2, sentence, open_list)
    prefix = classify(sentence).prefix
    session, reason = runlog.open_session(args.state, prefix)
    if reason:
        return parked_on(f"park: {reason}")
    failed, reason = runlog.failures(args.state, prefix)
    if reason:
        return parked_on(f"park: {reason}")
    # A crash's session and a step that failed twice park until a closed park of the same title.
    lines = []
    if session:
        lines.append(f"park: the run log names session `{session}` for this step, with no end")
    if len(failed) >= 2:
        lines.append(f"park: the step failed twice: sessions `{failed[-2]}` and `{failed[-1]}`")
    if lines and answered is None:
        answered, reason = issues.closed_parks(project, args.gh)
        if reason:
            return Ready("end", f"cannot read the project: {reason}", 2, sentence, open_list)
    for line in lines:
        if line not in answered:
            return parked_on(line)
    return Ready("start", None, 0, sentence, open_list, fresh)
