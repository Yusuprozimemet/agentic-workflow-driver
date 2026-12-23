"""After the maintainer says "merged", the session finishes step 5 and stops: new work waits for a new session.

    python tooling/guards/step-guard.py prompt    # UserPromptSubmit: on "merged", set the marker, remind the turn
    python tooling/guards/step-guard.py pre       # PreToolUse: exit 2 with the reason for new work while it is set
    python tooling/guards/step-guard.py start     # SessionStart: a new session, /clear or /compact clears it

CLAUDE.md's step 5 says that after every "merged" the session checks the evidence, reports the
next step, suggests a new session, and stops. In bearing it was read past twice on Day 01: after #7's
"merged" the session went on into the close (D01.23), and after #8's it launched the end-of-phase
plan-auditors in the same context (D01.24). A rule the model can skip was skipped; this one it
cannot. Built in bearing's #9 and copied here.

"merged" is a short prompt (six words at most) holding the word, with no question mark and no
denial ("not", "never", "isn't", "wasn't", "hasn't", ... with or without the apostrophe, typed or
curly): "merged", "Merged #8.", "#8 merged". A longer message that mentions a merge is not one. On
it, the session's own marker `.claude/state/step-guard/<session id>.json` records its id, and the
turn is told the rule. One marker per session, so another session's start or "merged" leaves this
one's alone. While this session's marker is set, these are refused:

- every subagent (Agent, Task): an auditor or implementer starts the next step;
- an Edit, Write or NotebookEdit of a file inside the repository (the scratchpad stays open);
- in Bash or PowerShell: creating a branch (`-c`, `-b`, `--create`, `--force-create`, `--orphan`),
  `git commit`, `git push`, `git merge`, `git rebase`, `git cherry-pick`, `git stash`, with any
  global options before the verb (`-C <dir>`, `-c <name=value>`, `--git-dir`, `--no-pager`, ...),
  `gh pr create|merge|edit|comment|review|close|ready` and `gh issue create`, with `-R`/`--repo`
  before or after `pr`/`issue`, and a `gh api` write (a method other than GET, or a field with
  none) to pulls, merges or git/refs.

Step 5 itself still runs: `git pull`, `git switch main`, `gh run list|view|download`,
`tooling/close/evidence.py`, `dashboard/build/spec-drift.py`, and `gh api` writes elsewhere, such
as ticking an issue. SessionStart clears this session's marker on a new session, `/clear` or
`/compact` (not on resume, which is the same context), and removes any marker older than 30 days;
a new session has another id, so a marker it never cleared does not apply to it either.

Reads that share a word with these pass: `git merge-base`, `git stash list|show`, `git branch --contains`.
It reads the command's text, not what runs: a `gh api graphql` mutation is not read.

The settings' command finds this script through CLAUDE_PROJECT_DIR, read in Python, and exits 0
without it (see auditor-guard.py).
"""
import json
import os
import re
import sys
import time

try:
    from refusal_log import record
except ImportError:  # a copy of this script without refusal_log.py still refuses, unlogged
    def record(*args, **kwargs):
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(os.path.dirname(HERE))
MARKERS = os.path.join(ROOT, ".claude", "state", "step-guard")

REMINDER = (
    'step-guard: the maintainer said "merged". Do step 5 only: for a closing PR, check its '
    "evidence run (gh run list --workflow evidence.yml --commit <sha>, gh run view <id> "
    "--exit-status); on fresh main run python dashboard/build/spec-drift.py and report the next step it "
    "prints. Then tell the maintainer to start a new session (or /compact) for that next step, "
    "with a one-line prompt to start it, and stop. Step 6 (the end-of-phase audit) is a next "
    "step too. Subagents, edits in the repository, branches, commits, pushes and PRs are "
    "refused in this session until then."
)

COMMAND_TOOLS = ("Bash", "PowerShell")
EDIT_TOOLS = ("Edit", "Write", "NotebookEdit", "MultiEdit")
AGENT_TOOLS = ("Agent", "Task")

ARG = r"""(?:"[^"]*"|'[^']*'|[^\s"'])+"""  # one shell word, quotes and all
# git's options that take the next word as their value; any other option is one word. The second
# form must not take these, or `git -C commit-notes log` would read `commit-notes` as the verb.
GIT_VALUED = r"(?:-C|-c|--git-dir|--work-tree|--namespace)"
GIT_OPTIONS = rf"(?:{GIT_VALUED}\s+{ARG}\s+|(?!{GIT_VALUED}(?:\s|$))-{ARG}\s+)*"
GH_REPO = rf"(?:(?:-R|--repo)\s+{ARG}\s+|(?:-R|--repo=){ARG}\s+)*"
NEW_WORK = re.compile(
    rf"\bgit\s+{GIT_OPTIONS}(?:"
    r"(?:switch|checkout)\s+(?:[^\n;|&]*\s)?(?:-[cCbB]\b|--(?:create|force-create|orphan)\b)"
    r"|branch\s+(?!-(?:-list|-show-current|-(?:no-)?contains|-(?:no-)?merged|a|r|v|vv)\b)[\w./-]+"
    r"|commit\b|push\b|merge\b(?!-)|rebase\b|cherry-pick\b|stash\b(?!\s+(?:list|show)\b))"
    rf"|\bgh\s+{GH_REPO}pr\s+{GH_REPO}(?:create|new|merge|edit|comment|review|close|ready)\b"
    rf"|\bgh\s+{GH_REPO}issue\s+{GH_REPO}(?:create|new)\b"
)
GH_API_TARGET = re.compile(
    r"""["']?(?:https://[^/]+/)?/?repos/[^/]+/[^/]+/(?:pulls|merges|git/refs)\b"""
)
GH_API_FIELDS = ("-f", "-F", "--field", "--raw-field", "--input")
DENIALS = {
    "not", "never", "unmerged", "isn't", "isnt", "wasn't", "wasnt", "hasn't", "hasnt", "aren't", "arent",
    "haven't", "havent", "weren't", "werent", "can't", "cant", "cannot", "won't", "wont",
}


def _joined(command):
    """The command with its continued lines (a backslash, or PowerShell's backtick) made one."""
    return re.sub(r"[\\`]\r?\n", " ", command or "")


def gh_api_write(command):
    """The `gh api` call in `command` that opens, edits or merges a pull request or moves a ref, or None."""
    for piece in re.findall(r"""(?:"[^"]*"|'[^']*'|[^\n;|&"'])+""", _joined(command)):
        found = re.search(r"\bgh\s+api\b", piece)
        if not found:
            continue
        words = re.findall(ARG, piece[found.end() :])
        method, fields = None, False
        for i, word in enumerate(words):
            following = words[i + 1] if i + 1 < len(words) else ""
            if word in ("-X", "--method"):
                method = following
            elif word.startswith("--method="):
                method = word.split("=", 1)[1]
            elif word.startswith("-X"):
                method = word[2:]
            elif word.split("=")[0] in GH_API_FIELDS or (
                word[:2] in ("-f", "-F") and not word.startswith("--")
            ):
                fields = True
        writes = method.strip("\"'").upper() != "GET" if method is not None else fields
        if writes and any(GH_API_TARGET.match(word) for word in words):
            return piece[found.start() :].strip()
    return None


def is_merged(prompt):
    """True when the prompt is the maintainer's short "merged", not a message about a merge."""
    text = (prompt or "").strip().lower().replace("\u2019", "'")
    words = [word.strip("'") for word in re.findall(r"[\w#']+", text)]
    return (
        0 < len(words) <= 6 and "merged" in words and "?" not in text and not DENIALS & set(words)
    )


def marker_path(session_id, folder=MARKERS):
    """This session's marker: its id, with what a file name cannot hold turned into `_`."""
    name = re.sub(r"[^\w-]", "_", str(session_id)) if session_id else "none"
    return os.path.join(folder, f"{name}.json")


def marked(session_id, folder=MARKERS):
    try:
        with open(marker_path(session_id, folder), encoding="utf-8") as f:
            return json.load(f).get("session_id") == session_id
    except (OSError, ValueError, AttributeError):
        return False


def inside(path, root=ROOT):
    try:
        full = os.path.normcase(os.path.realpath(path))
        base = os.path.normcase(os.path.realpath(root))
        return os.path.commonpath([full, base]) == base
    except ValueError:
        return False


def refusal(data, folder=MARKERS, root=ROOT):
    """The reason to refuse this tool call, or None to let it run."""
    if not marked(data.get("session_id"), folder):
        return None
    tool = data.get("tool_name")
    args = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    what = None
    if tool in AGENT_TOOLS:
        what = f"a subagent ({args.get('subagent_type') or 'general-purpose'})"
    elif tool in EDIT_TOOLS:
        target = args.get("file_path") or args.get("notebook_path") or ""
        if target and inside(target, root):
            what = f"an edit of {target}"
    elif tool in COMMAND_TOOLS:
        command = args.get("command") or ""
        found = NEW_WORK.search(_joined(command))
        api = gh_api_write(command)
        if found:
            what = f"`{found.group(0).strip()}`"
        elif api:
            what = f"`{api}`"
    if what is None:
        return None
    return (f'step-guard: refused {what}. The maintainer said "merged" in this session, so new '
            "work waits for a new session. Finish step 5 (evidence check, spec-drift.py, report "
            "the next step), tell the maintainer to start a new session (or /compact) with a "
            "one-line prompt for the next step, and stop.")


def set_marker(session_id, folder=MARKERS):
    os.makedirs(folder, exist_ok=True)
    with open(marker_path(session_id, folder), "w", encoding="utf-8") as f:
        json.dump({"session_id": session_id}, f)


def clear_marker(session_id, folder=MARKERS):
    try:
        os.remove(marker_path(session_id, folder))
    except OSError:
        pass


def clear_old(folder=MARKERS, days=30):
    """Remove the markers of sessions that never started again; a guard's start must never fail."""
    try:
        names = os.listdir(folder)
    except OSError:
        return
    limit = time.time() - days * 24 * 3600
    for name in names:
        path = os.path.join(folder, name)
        try:
            if os.path.isfile(path) and os.path.getmtime(path) < limit:
                os.remove(path)
        except OSError:
            pass


def main(argv):
    mode = argv[1] if len(argv) > 1 else ""
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if not isinstance(data, dict):
        return 0
    if mode == "prompt":
        if is_merged(data.get("prompt")):
            set_marker(data.get("session_id"))
            print(REMINDER)
        return 0
    if mode == "start":
        if data.get("source") != "resume":
            clear_marker(data.get("session_id"))
        clear_old()
        return 0
    if mode == "pre":
        reason = refusal(data)
        if reason:
            record("step-guard", data, reason, ROOT)
            print(reason, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
