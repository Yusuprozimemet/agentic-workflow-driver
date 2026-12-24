"""The auditors only read: a hook in the project settings (.claude/settings.json) makes it so.

    python tooling/guards/auditor-guard.py pre     # PreToolUse on Bash: exit 2 blocks a writing command
    python tooling/guards/auditor-guard.py stop    # SubagentStop: exit 2 if the repository changed

The hooks run for every Bash command and every subagent's stop; the guard acts only when the
hook's `agent_type` is one of AUDITORS, the eight agents whose brief says "Read-only" and that have
Bash, and the swarm's verifier, whose brief is not written yet; it lets the main session and every
other agent through. Hooks in an agent's frontmatter were the first wiring: the terminal's Claude
Code 2.1.170 ran them, the VS Code extension's 2.1.312 ignored them. Settings hooks run on both,
inside subagents.

The swarm's finders are started by `tooling/agents/swarm.py` as `claude -p --agent swarm-finder`:
`pre` blocks such a session's commands (seen on 2026-12-24: a finder's `git branch` was refused),
and that script does not lean on the stop: it compares the repository before and after the run
itself.

Each brief said "Read-only", and all but the defect-rater had Bash to break it with; one auditor
ran `git checkout main` in a replay clone. `pre` blocks, wherever it points, a git command that
changes a repository (checkout, commit, stash, a new branch, fetch, ...) and a gh command that is
not a read (anything but list, view, status, diff, checks, and `gh api` GETs). One write passes:
`git -C <absolute path> fetch` into another repository, so the instrument-auditor can bring its
scratch clone up to date (blocked in its audit of 2026-11-15); "another" means a different git
common directory, so a worktree of this repository, which shares its refs, is still blocked.

It reads past what runs the next word: assignments (`FOO=1`) and wrappers (`env`, `timeout`, `nice`,
`xargs`, `sudo`, `stdbuf`, `setsid`, `winpty`, `nohup`, ...) with their options, their values and
their own words (`timeout -s KILL 60`), one after another; and opens a shell's command (`bash -lc`,
`pwsh -command`). It reads each line alone and the whole command at once, so a `--field` behind a
backslash or a quote that spans lines is still seen. It reads the command, not what a program does:
`python -c` with `open(..., "w")` or `subprocess` gets through, and so does a command inside
`"$(...)"` or behind `env -S`.
So `stop` compares the repository with what it was before the auditor's first command: HEAD, the
branch, every ref, the stash, `git status`, and `contents`, a hash of what each file `git status`
names holds (a file modified before the audit and rewritten during it keeps its status line). A
change sends the auditor back to put back what it changed, leave what it did not (another session
may be at work here) and say so; a second stop lets it end, with the change named to the main session.

The settings' command finds this script through CLAUDE_PROJECT_DIR, read in Python so that no
shell has to expand it, and exits 0 without it: VS Code Copilot reads the same settings, runs the
hook for every tool and sets no such variable, and a script path that resolved to
/tooling/guards/auditor-guard.py exited 2 and denied all of its tool calls. Claude Code always sets it.

The repository is CLAUDE_PROJECT_DIR, else the hook's `cwd`. The snapshot is a file per agent in
the system's temp directory, removed at the stop.
"""
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

try:
    from refusal_log import record
except ImportError:  # a copy of this script without refusal_log.py still refuses, unlogged
    def record(*args, **kwargs):
        pass

GIT_WRITES = {
    "add", "am", "apply", "branch", "checkout", "cherry-pick", "clean", "commit", "config",
    "fetch", "filter-branch", "gc", "init", "merge", "mv", "notes", "prune", "pull", "push",
    "rebase", "remote", "repack", "replace", "reset", "restore", "revert", "rm", "sparse-checkout",
    "stash", "submodule", "switch", "tag", "update-ref", "worktree",
}
GIT_READ_FORMS = {  # the subcommand's first argument that makes it a read; "" for none at all
    "notes": {"list", "show"}, "remote": {"", "-v", "show", "get-url"},
    "stash": {"list", "show"}, "submodule": {"", "status"}, "worktree": {"list"},
}
GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
LISTING_WRITE_FLAGS = {  # `git branch` and `git tag` list unless given a name or one of these
    "branch": {"-d", "-D", "-m", "-M", "-c", "-C", "-f", "-u", "--delete", "--move", "--copy",
               "--force", "--set-upstream-to", "--unset-upstream", "--edit-description"},
    "tag": {"-d", "-f", "-a", "-s", "-u", "-m", "-F", "--delete", "--force", "--annotate",
            "--sign", "--local-user", "--message", "--file"},
}
CONFIG_READ_FLAGS = {"--get", "--get-all", "--get-regexp", "--list", "-l"}
GH_READ_VERBS = {"list", "view", "status", "diff", "checks", "ls"}
GH_FIELD_FLAGS = {"-f", "-F", "--field", "--raw-field", "--input"}
WRAPPERS = {  # a word that runs the next: its options that take a separate value, and its own words after them
    "timeout": ({"-s", "--signal", "-k", "--kill-after"}, 1),
    "nice": ({"-n", "--adjustment"}, 0),
    "xargs": ({"-I", "-n", "-P", "-L", "-d", "-a", "-E", "-s", "--max-args", "--max-procs", "--max-lines",
               "--max-chars", "--delimiter", "--arg-file"}, 0),
    "env": ({"-u", "--unset", "-C", "--chdir"}, 0),
    "sudo": ({"-u", "-g", "-p", "-h", "-D", "--user", "--group", "--prompt", "--host", "--chdir"}, 0),
    "stdbuf": ({"-i", "-o", "-e", "--input", "--output", "--error"}, 0),
    "time": ({"-o", "-f", "--output", "--format"}, 0),
    "exec": ({"-a"}, 0),
    **{name: (set(), 0) for name in ("setsid", "winpty", "command", "nohup", "then", "do",
                                     "else", "if", "while", "until", "!", "{", "}")},
}
SHELLS = {"bash", "sh", "zsh", "powershell", "pwsh", "cmd"}
SHELL_COMMAND_FLAG = re.compile(r"^(?:-[a-z]*c[a-z]*|//?[ck])$", re.I)  # -c, -lc, -cx, -Command, cmd's /c
AUDITORS = {"plan-auditor", "spec-auditor", "security-ops-auditor", "agentic-engineering-auditor",
            "architecture-auditor", "instrument-auditor", "track-reviewer", "swarm-finder",
            "swarm-verifier"}
SEPARATORS = {";", "|", "||", "&", "&&", "(", ")", ">", ">>", "<", "<<", "|&", ";;"}


def _tokens(line):
    lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|()<>")
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:  # an unbalanced quote: the words as they stand
        return line.split()


def _uncommented(command):
    """The command without its comments: an unquoted `#` at a word's start, to the line's end."""
    out, quote, i = [], None, 0
    while i < len(command):
        c = command[i]
        if c == "\\" and quote != "'" and i + 1 < len(command):
            out.append(command[i : i + 2])
            i += 2
            continue
        if quote:
            quote = None if c == quote else quote
        elif c in "\"'":
            quote = c
        elif c == "#" and (not out or out[-1][-1] in " \t\r\n;&|()<>"):
            end = command.find("\n", i)
            i = len(command) if end < 0 else end
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _whole(command):
    """The command read at once, the newline an operator: a quote may span lines."""
    operators = ";&|()<>\n"
    joined = re.sub(r"\\\r?\n", "", _uncommented(command))  # a comment does not continue, so it goes first
    lexer = shlex.shlex(joined, posix=True, punctuation_chars=operators)
    lexer.whitespace_split = True
    lexer.whitespace = " \t\r"
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:  # it does not parse as a whole: the lines alone are read
        return
    segment = []
    for token in tokens:
        if token and all(c in operators for c in token):
            if segment:
                yield segment
            segment = []
        else:
            segment.append(token)
    if segment:
        yield segment


def _segments(command):
    """Each simple command, as tokens, split at newlines and shell operators: line by line, then
    the whole command at once. Both: read whole alone, two apostrophes in comments could hide the
    command between them; read by line alone, a quote that spans lines hides what follows it."""
    joined = re.sub(r"\\\r?\n", "", command)
    # the lines as they stand too: a comment that ends in a backslash does not continue
    for line in command.splitlines() + (joined.splitlines() if joined != command else []):
        segment = []
        for token in _tokens(line):
            if token in SEPARATORS:
                if segment:
                    yield segment
                segment = []
            else:
                segment.append(token)
        if segment:
            yield segment
    yield from _whole(command)


def _program(token):
    name = os.path.basename(token.lstrip("`$(").replace("\\", "/")).lower()
    return name[:-4] if name.endswith(".exe") else name


def _native(path):
    """A Git Bash path (/c/Users/...) as Windows names it; any other path as it stands."""
    m = re.match(r"/([a-zA-Z])(/|$)", path) if os.name == "nt" else None
    return f"{m.group(1)}:/{path[3:]}" if m else path


def _common_dir(path):
    out = subprocess.run(["git", "-C", path, "rev-parse", "--path-format=absolute",
                          "--git-common-dir"], capture_output=True, text=True)
    found = out.stdout.strip() if out.returncode == 0 else ""
    return os.path.normcase(os.path.realpath(found)) if found else None


def _another_repository(path, repo):
    """True when `path` is an absolute path into a repository that is not `repo` or its worktree."""
    path = _native(path)
    if not repo or not os.path.isabs(path):
        return False
    theirs = _common_dir(path)
    return theirs is not None and theirs != _common_dir(repo)


def _git(args, repo=None):
    i, where = 0, None
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "-C" and i + 1 < len(args):
            where = args[i + 1]
        i += 2 if args[i] in GIT_OPTIONS_WITH_VALUE else 1
    if i >= len(args) or args[i] not in GIT_WRITES:
        return None
    sub, rest = args[i], args[i + 1:]
    if sub == "fetch" and where and _another_repository(where, repo):
        return None
    if sub in GIT_READ_FORMS and (rest[0] if rest else "") in GIT_READ_FORMS[sub]:
        return None
    if sub in ("branch", "tag"):
        named = rest and not rest[0].startswith("-")
        if not named and not any(a.split("=")[0] in LISTING_WRITE_FLAGS[sub] for a in rest):
            return None
    if sub == "config":
        positional = [a for a in rest if not a.startswith("-")]
        if CONFIG_READ_FLAGS & set(rest) or (len(positional) == 1 and len(rest) == 1):
            return None
    return f"git {sub} changes a repository"


def _gh(args):
    if not args or args[0] in ("--version", "help", "search"):
        return None
    if args[0] == "api":
        method = None
        for i, a in enumerate(args):
            if a in ("-X", "--method") and i + 1 < len(args):
                method = args[i + 1]
            elif a.startswith("--method="):
                method = a.split("=", 1)[1]
            elif a.startswith("-X") and len(a) > 2:
                method = a[2:]
        if method is None:
            fields = any(
                a.split("=")[0] in GH_FIELD_FLAGS
                or (a[:2] in ("-f", "-F") and not a.startswith("--"))
                for a in args
            )  # -fbody=x: the value attached
            method = "POST" if fields else "GET"
        return None if method.upper() == "GET" else f"gh api {method.upper()} writes to GitHub"
    verb = args[1] if len(args) > 1 else ""
    if verb in GH_READ_VERBS or (args[0] == "auth" and verb == "status"):
        return None
    return f"gh {args[0]} {verb} is not a read".replace("  ", " ")


def blocked(command, repo=None):
    """Why `command` writes to a repository or GitHub, or None if it only reads; `repo` is the
    repository the auditor must leave as it found it."""
    for segment in _segments(command):
        i = 0
        while i < len(segment):  # past assignments and wrappers, with their options and own words
            if re.match(r"^\w+=", segment[i]):
                i += 1
                continue
            if _program(segment[i]) not in WRAPPERS:
                break
            valued, own = WRAPPERS[_program(segment[i])]
            i += 1
            while i < len(segment) and segment[i].startswith("-"):
                i += 2 if segment[i] in valued else 1
            i += own
        if i >= len(segment):
            continue
        program, args = _program(segment[i]), segment[i + 1:]
        reason = _git(args, repo) if program == "git" else _gh(args) if program == "gh" else None
        if program in SHELLS or program == "eval":
            for j, arg in enumerate(args):
                if program == "eval":
                    reason = reason or blocked(arg, repo)
                elif SHELL_COMMAND_FLAG.match(
                    arg
                ):  # its command: the words after it and its other flags
                    rest = args[j + 1 :]
                    while rest and rest[0].startswith("-"):
                        rest = rest[1:]
                    reason = reason or blocked(" ".join(rest), repo)
        if reason:
            return reason
    return None


def _git_out(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True).stdout


def state(repo):
    """What an auditor must leave as it found it."""
    return {
        "HEAD": _git_out(repo, "rev-parse", "HEAD").strip(),
        "branch": _git_out(repo, "symbolic-ref", "-q", "--short", "HEAD").strip(),
        "refs": _git_out(repo, "for-each-ref", "--format=%(refname) %(objectname)").splitlines(),
        "stash": _git_out(repo, "stash", "list").splitlines(),
        "status": _git_out(repo, "status", "--porcelain").splitlines(),
        "contents": _contents(repo),
    }


def _contents(repo):
    """What each file `git status` names holds: a file modified before the audit and rewritten
    during it keeps the same status line."""
    # bytes, not _git_out: its ANSI codepage fails on a name in raw UTF-8
    out = subprocess.run(
        ["git", "-C", repo, "status", "--porcelain", "-z", "-uall"], capture_output=True
    ).stdout
    entries, lines, i = out.split(b"\0"), [], 0
    while i < len(entries):
        entry, i = entries[i], i + 1
        if len(entry) < 4:
            continue
        if entry[:1] in b"RC" or entry[1:2] in b"RC":
            i += 1  # a rename's or copy's old name follows: skip it
        path = entry[3:].decode("utf-8", "surrogateescape")
        full = os.path.join(repo, path)
        if os.path.isfile(full):
            try:
                with open(full, "rb") as f:
                    lines.append(f"{path} {hashlib.sha256(f.read()).hexdigest()}")
            except OSError:  # locked by another program: the hook must still take its snapshot
                lines.append(f"{path} (unreadable)")
        elif not os.path.lexists(full):
            lines.append(f"{path} (absent)")
        else:
            lines.append(f"{path} (not a file)")
    return lines


def changes(before, after):
    lines = []
    for key in before:
        if before[key] == after[key]:
            continue
        if isinstance(before[key], str):
            lines.append(f"{key}: {before[key] or '(none)'} -> {after[key] or '(none)'}")
        else:
            gone = [x for x in before[key] if x not in after[key]]
            new = [x for x in after[key] if x not in before[key]]
            lines.append(f"{key}: " + "; ".join([f"+ {x}" for x in new] + [f"- {x}" for x in gone]))
    return lines


def run(mode, data, repo, store):
    """The exit code and the message for one hook call."""
    if data.get("agent_type") not in AUDITORS:
        return 0, ""
    snapshot = os.path.join(store, f"{data.get('agent_id') or 'main'}.json")
    if mode == "pre":
        reason = blocked((data.get("tool_input") or {}).get("command", ""), repo)
        if reason:
            return 2, (f"auditor-guard: blocked, {reason}. Auditors only read; report what you "
                       "would have run instead.")
        if not os.path.exists(snapshot):
            os.makedirs(store, exist_ok=True)
            with open(snapshot, "w", encoding="utf-8") as f:
                json.dump(state(repo), f)
        return 0, ""
    if not os.path.exists(snapshot):
        return 0, ""
    with open(snapshot, encoding="utf-8") as f:
        found = changes(json.load(f), state(repo))
    if not found:
        os.remove(snapshot)
        return 0, ""
    text = f"auditor-guard: {repo} changed during the audit:\n" + "\n".join(found)
    if not data.get("stop_hook_active"):
        return 2, text + (
            "\nPut back what you changed and leave what you did not (another session may be at "
            "work here), then say in your report what you changed."
        )
    os.remove(snapshot)
    return 0, json.dumps({"systemMessage": text})


def main():
    data = json.load(sys.stdin)
    repo = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    code, message = run(sys.argv[1], data, repo, os.path.join(tempfile.gettempdir(), "auditor-guard"))
    if code:
        record("auditor-guard", data, message, repo)
    if message:
        stream = sys.stderr if code else sys.stdout
        if hasattr(
            stream, "reconfigure"
        ):  # a file name outside the console's codepage still prints
            stream.reconfigure(errors="backslashreplace")
        print(message, file=stream)
    sys.exit(code)


if __name__ == "__main__":
    main()
