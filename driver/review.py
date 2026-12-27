"""The reviewer: a session the driver starts once a pull request's checks are green, new and never the
step's, from the brief driver/rules/reviewer.md. agents() writes <state>/agents.json, the file --agents reads,
afresh: one agent, reviewer, whose prompt is the brief. The file goes in <state>, not on the command
line: cmd.exe drops a newline and what follows it.

snapshot() reads HEAD, the refs but COUNTS_REF, the stash's top and git status with read-only git
commands; changed() names the first that moved.

verdict() reads the reviewer's result: its found: lines and blockers, when the REVIEW line agrees
with them; body() is the comment the driver posts on the pull request.

fetched() brings the pull request's head into the project's checkout before the review: the read-only
hook refuses the reviewer's own `git fetch`.

run() starts the reviewer's session for a pull request with green checks, in the container when the
config has one, and writes its end line; it returns the session, a line that parks the run, and the
verdict. In the container the reviewer shares nothing with the step it judges (S-clean-review): it
reads cloned(), a fresh clone of the origin at the head in <state>/reviews/<session>/work, with a
Claude Code folder and a hooks' log of its own beside it, no project settings, and the secrets of
container_review_secrets when driver.json names them. swept() removes the clone after it."""

import json
import os
import shutil
import stat
import subprocess
import uuid

from driver import box, boxgit, containers, livecheck, once, runlog, start, stream
from driver import settings as driver_settings
from driver.preflight import image_claude

DESCRIPTION = (
    "Reviews one pull request the driver's step opened, reads only, and ends with a REVIEW line."
)
TOOLS = ["Read", "Grep", "Glob", "Bash"]
NAMES = (
    ("head", "HEAD"),
    ("refs", "the refs"),
    ("stash_top", "the stash"),
    ("status", "`git status`"),
)
# The branch the kit's session hooks push the counts to. The push moves this ref while a session reads,
# from another session or from the plan-auditor's own SessionStart hook: not a change the session made.
COUNTS_REF = "refs/remotes/origin/dashboard-data"
BLOCKER = "found: blocker — "
ADVICE = "found: advice — "
# What the reviewer's prompt says of the commit; agent-cases.py gives its cases the first.
IN_CHECKOUT = (
    "The commit is in this checkout: `git show {head}:<path>` reads a file at it. "
    "Do not run `git fetch`: it is refused.\n"
)
# The bound on the reviewer's clone; a clone of a large repository takes longer than one git read.
CLONE_SECONDS = 300
NOT_IN_CHECKOUT = (
    "The commit is not in this checkout: read the pull request with `gh pr diff`. "
    "Do not run `git fetch`: it is refused.\n"
)


def agents(state, home, inside=False):
    state = os.path.abspath(state)
    os.makedirs(state, exist_ok=True)
    with open(os.path.join(home, "driver", "rules", "reviewer.md"), "rb") as f:
        prompt = f.read().decode("utf-8")
    body = {"reviewer": {"description": DESCRIPTION, "prompt": prompt, "tools": TOOLS}}
    path = os.path.join(state, "agents.json")
    with open(path, "wb") as f:
        f.write(json.dumps(body, indent=2).encode("utf-8"))
    return "/state/agents.json" if inside else path


def _read(project, git, *args, seconds=None):
    # cwd, not -C: the arguments start with the subcommand. A git that cannot run, or fails, is None.
    # seconds is the bound, the containers' own when not given, read here so a test can patch it.
    try:
        done = boxgit.run(
            git,
            args,
            containers.BOUND_SECONDS if seconds is None else seconds,
            cwd=project,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
    except OSError:
        return None
    if done.returncode != 0:
        return None
    return done.stdout.decode("utf-8", errors="replace")


def snapshot(project, git=None):
    # Read-only git only. The refs and the stash's top come from one listing; the stash's line is
    # split off so that a new stash moves stash_top and not refs. No git given is boxgit's: the
    # session's image when the driver is boxed, the host's git when not.
    if git is None:
        git = boxgit.prefix(project)
    parts = [
        _read(project, git, "rev-parse", "HEAD"),
        _read(project, git, "rev-parse", "--symbolic-full-name", "HEAD"),
    ]
    head = None if None in parts else "\n".join(part.strip() for part in parts)
    listed = _read(project, git, "for-each-ref", "--format=%(refname) %(objectname)")
    if listed is None:
        refs = stash_top = None
    else:
        lines = [line for line in listed.splitlines() if line.split(" ")[0] != COUNTS_REF]
        tops = [line for line in lines if line.startswith("refs/stash ")]
        stash_top = tops[0] if tops else ""
        refs = "\n".join(line for line in lines if not line.startswith("refs/stash "))
    status = _read(project, git, "status", "--porcelain=v1", "--untracked-files=all")
    return {"head": head, "refs": refs, "stash_top": stash_top, "status": status}


def changed(before, after):
    for key, name in NAMES:
        if before[key] != after[key]:
            return name
    return None


def fetched(project, number, head, git=None):
    # Whether the project's checkout holds the pull request's head, fetched when it does not. Called
    # before the first snapshot: a ref the fetch moves is not the reviewer's change. A fetch that
    # fails, or runs past the bound, does not park: the reviewer still has gh.
    if git is None:
        git = boxgit.prefix(project)
    there = ("cat-file", "-e", f"{head}^{{commit}}")
    if _read(project, git, *there) is not None:
        return True
    # boxgit bounds only a boxed git; the host's gets its timeout here. No pipes: a child of a killed
    # git could hold them open.
    bound = {"timeout": containers.BOUND_SECONDS} if boxgit.current is None else {}
    try:
        boxgit.run(
            git,
            ("fetch", "origin", f"pull/{number}/head"),
            containers.BOUND_SECONDS,
            cwd=project,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            **bound,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return _read(project, git, *there) is not None


def cloned(number, head, own, secrets):
    # A fresh clone of the origin in <own>/work, checked out at head: whether it holds head, or None
    # when there is no origin or the clone failed. Its git runs with the reviewer's secrets. The pull
    # ref's fetch may fail: a clone can hold the head already. A head not found leaves the clone on
    # its default branch, and the reviewer is told so as fetched() tells it (S-review-head-fetched.2).
    url = boxgit.origin()
    if url is None:
        return None
    work = os.path.join(own, "work")
    git = boxgit.prefix(work, secrets)
    if _read(work, git, "clone", "--quiet", "--", url, ".", seconds=CLONE_SECONDS) is None:
        return None
    _read(work, git, "fetch", "--quiet", "origin", f"pull/{number}/head")
    return _read(work, git, "switch", "--quiet", "--detach", head) is not None


def swept(folder):
    # The clone removed. git's packs are read-only, and Windows refuses to delete those: each file is
    # made writable first, a link never followed; what still cannot go is left.
    for root, _, files in os.walk(folder):
        for name in files:
            path = os.path.join(root, name)
            if os.path.islink(path):
                continue
            try:
                os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
            except OSError:
                pass
    shutil.rmtree(folder, ignore_errors=True)


def verdict(text):
    # The found lines and the blockers, only when the REVIEW line (the last non-empty one) agrees
    # with them; anything else is None, and the driver does not post it as a verdict.
    lines = text.splitlines()
    found = [line for line in lines if line.startswith((BLOCKER, ADVICE))]
    blockers = [line for line in found if line.startswith(BLOCKER)]
    filled = [line.strip() for line in lines if line.strip()]
    last = filled[-1] if filled else None
    if (last == "REVIEW: blocker" and blockers) or (last == "REVIEW: none" and not blockers):
        return found, blockers
    return None


def body(head, session, found):
    # The comment on the pull request: what was found, then the REVIEW line the blockers decide.
    lines = [f"review of `{head}` (session `{session}`):"]
    lines += found or ["nothing found"]
    blocked = any(line.startswith(BLOCKER) for line in found)
    lines.append("REVIEW: blocker" if blocked else "REVIEW: none")
    return "\n".join(lines)


def prepared(args, config, number, head, session):
    # The boxed reviewer's own folder, <state>/reviews/<session>: its clone, its hooks' log and its
    # Claude Code folder. Returns (own, secrets, here, line): line, when there is one, parks the run
    # and no reviewer starts. Without container_review_secrets the step's file is used, and said.
    own = os.path.join(args.state, "reviews", session)
    for folder in ("work", "refusals", "claude"):
        os.makedirs(os.path.join(own, folder), exist_ok=True)
    secrets = config.get("container_review_secrets")
    if secrets is None:
        why = "driver.json has no container_review_secrets"
        print(f"review: #{number} holds the step's token: {why}", flush=True)
        secrets = config["container_secrets"]
    here = cloned(number, head, own, secrets)
    line = None
    if here is None:
        line = f"park: no clean clone for the review of #{number}"
    elif os.path.exists(os.path.join(args.state, "halt")):
        line = f"halt: the halt file was set before the review of #{number}"
    if line:
        swept(os.path.join(own, "work"))
    return own, secrets, here, line


def run(args, home, project, number, record, config, head, here):
    # The reviewer is a session of its own: a new uuid, the agent from agents(), and the read-only
    # settings. Returns (session, line, code, found): a line parks the run, and found is None when
    # the reply gave no verdict. here is fetched()'s answer, boxed cloned()'s, for the prompt.
    session = str(uuid.uuid4())
    boxed = "container_image" in config
    reviewer = {**record, "session": session}
    if boxed:
        reviewer["container"] = f"driver-{session}"
        own, secrets, here, line = prepared(args, config, number, head, session)
        if line:
            return session, line, 1, None
    agents_path = agents(args.state, home, inside=boxed)
    settings_path = driver_settings.review(args.state, home, inside=boxed)
    if boxed:
        version = livecheck.version(
            *image_claude(args.docker, config["container_image"], args.state)
        )
    else:
        version = livecheck.version(shutil.which(args.claude))
    runlog.start(
        args.state,
        record["step"],
        "review",
        session,
        version,
        issue=record["issue"],
        container=reviewer.get("container"),
        pr=number,
    )
    argv = start.command(
        args,
        home,
        config,
        settings_path,
        session,
        extra=("--agents", agents_path, "--agent", "reviewer"),
    )
    # The reviewer's brief is its agent's prompt; the step's rules file is not sent to it.
    at = argv.index("--append-system-prompt-file")
    del argv[at : at + 2]
    if boxed:
        # No settings, hook or CLAUDE.md of the clone is loaded; before --agents: C12.19 reads the end.
        argv[argv.index("--agents") : argv.index("--agents")] = ["--setting-sources", "user"]
        # The container mounts both; a pull request found at a start skips once.reached, which makes them.
        for folder in ("refusals", "claude"):
            os.makedirs(os.path.join(args.state, folder), exist_ok=True)
        argv[argv.index("--settings") + 1] = "/state/review-container-settings.json"
        argv = box.command(
            args.docker,
            config["container_image"],
            secrets,
            home,
            args.state,
            os.path.join(own, "work"),
            reviewer["container"],
            argv,
            own=own,
        )
    prompt = (
        f"Review pull request #{number} at commit {head}, for the step: {record['step']}.\n"
        "Read it as your brief says, change nothing, and end with the REVIEW line.\n"
    )
    prompt += (IN_CHECKOUT if here else NOT_IN_CHECKOUT).format(head=head)
    try:
        done = once.run_session(argv, prompt, args, project, record["issue"], reviewer)
    finally:
        if boxed:
            swept(os.path.join(own, "work"))
    if done is None:
        return session, "halt: the reviewer's session was stopped", 1, None
    if done is once.PAST:
        return (session, *once.past_bound(args, session), None)
    stopped = once.halted_after(args, session)
    if stopped:
        return session, stopped, 1, None
    return session, None, 0, ended(args, session, number, done)


def ended(args, session, number, done):
    # The reviewer's verdict from its reply, or None, and its end line written.
    out = done[0].decode("utf-8", errors="replace")
    data = stream.result(out)
    found = None
    replied = data is not None and data.get("is_error") is not True
    if replied and isinstance(data.get("result"), str):
        found = verdict(data["result"])
    if found is None:
        outcome = f"park: the reviewer gave no verdict on #{number} (session `{session}`)"
    else:
        outcome = f"review: #{number}, {len(found[1])} blockers"
    once.write_end(args.state, session, outcome, out)
    return found
