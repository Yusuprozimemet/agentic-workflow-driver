"""Tell the agent, after an edit, when the file it edited is over its size limit; never block.

    python tooling/guards/file-size.py     # PostToolUse on Edit, Write and MultiEdit: prints the warning, if one is due

The hook in the project settings (.claude/settings.json) runs it after each edit. The limits and the
list of today's exceptions are those of tooling/gates/code-size.py, loaded from it, so the two cannot
disagree: a file of code holds 400 lines, a test file 800, and a listed file what the list allows
it, if that is more. Over that, it tells the session (`additionalContext`) in the same turn, so the
split is made while the file is open, not after CI has refused the pull request (#374 Z3). It
refuses nothing: CI's "Code size stays within limits" is what blocks.

It keeps no state, and says it again after each edit that leaves the file over. A file outside the
repository, not code, or ignored by git is not its business; nor is an edit made by a shell command,
which it never sees.
"""

import importlib.util
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def gate():
    """tooling/gates/code-size.py, loaded by its path."""
    spec = importlib.util.spec_from_file_location("code_size", os.path.join(ROOT, "tooling", "gates", "code-size.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def relative(file_path, root):
    """The file's path in the repository, with /, or None when it is outside."""
    try:
        path = os.path.relpath(os.path.realpath(file_path), os.path.realpath(root))
    except ValueError:  # another drive, on Windows
        return None
    path = path.replace(os.sep, "/")
    return None if path == ".." or path.startswith("../") else path


def handle(data, root=ROOT):
    """The hook's reply for one edit, or None."""
    file_path = ((data.get("tool_input") or {}).get("file_path") or "") if isinstance(data, dict) else ""
    path = relative(file_path, root) if file_path else None
    if not path:
        return None
    size = gate()
    if not path.endswith(size.CODE) or not os.path.isfile(file_path):
        return None
    with open(file_path, "rb") as f:
        lines = len(f.read().splitlines())
    with open(os.path.join(root, size.LIST), encoding="utf-8") as f:
        allowed = json.load(f)["files"].get(path)
    if lines <= max(size.limit(path), allowed or 0):
        return None
    # Git runs only here, never on an ordinary edit.
    if subprocess.run(["git", "-C", root, "check-ignore", "-q", "--", path], capture_output=True).returncode == 0:
        return None
    refuse = 'CI will refuse it ("Code size stays within limits")'
    if allowed is None:
        text = (f"{path} is now {lines} lines, over its limit of {size.limit(path)}. {refuse}: split it or shorten it "
                "before you go on. A listed file you are moving is allowed: python tooling/gates/code-size.py says.")
    else:
        text = (f"{path} is now {lines} lines, and {size.LIST}, which only shrinks, allows it {allowed}. {refuse}: "
                "shorten it before you go on.")
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}


def main(root=ROOT):
    try:
        out = handle(json.load(sys.stdin), root)
    except Exception:  # noqa: BLE001
        # A warning must never stop an edit (stdin, the list or code-size.py unreadable): CI still checks.
        return 0
    if out:
        print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
