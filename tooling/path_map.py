"""Where a moved file now is, so an old record is read at the path the code it runs on holds.

Old records name old paths: a break's file and command in specs/breaks, a test named by its module
under tests, a hold's freeze line. tooling/path-map.json lists each move, `{"from": <old path>,
"to": <new path>, "pr": <n>}`, added by the pull request that makes it; a `from` is a file or a
folder, and a path under a moved folder moves with it, the longest `from` first. A path is read at
its new place only when the commit read lacks the old path and holds the new one: older code keeps
its old paths, so one rule serves a replay at any commit, and the map needs no merge commit.

The functions take `exists`, what the commit read holds, from their callers: a replay asks git at
a merge, a check of the working tree asks the disk.
"""
import json
import os
import posixpath
import re

MAP = "tooling/path-map.json"
DOTTED = re.compile(r"^\w+(?:\.\w+)+$")
SHA = re.compile(r"^[0-9a-f]{7,40}$")


def parse(text):
    """The (from, to) pairs of the map's text; none for no text."""
    if not text:
        return []
    return [(m["from"], m["to"]) for m in json.loads(text)["moves"]]


def load(root="."):
    """The moves the map under root lists; none when it is missing."""
    path = os.path.join(root, *MAP.split("/"))
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        return parse(f.read())


def target(path, moves):
    """Where the longest `from` that is path or a folder above it moved path to; None when none is."""
    found = [(old, new) for old, new in moves if path == old or path.startswith(old + "/")]
    if not found:
        return None
    old, new = max(found, key=lambda move: len(move[0]))
    return new + path[len(old):]


def translate(path, moves, exists):
    """The new path when the commit lacks path and holds where it moved; otherwise path. A path moved
    more than once (scripts/ to tooling/ in #338, then into tooling/'s categories) is followed move by
    move to the first place the commit holds."""
    if exists(path):
        return path
    seen, new = {path}, target(path, moves)
    while new and new not in seen:
        if exists(new):
            return new
        seen.add(new)
        new = target(new, moves)
    return path


def translate_arg(arg, moves, exists):
    """A command's argument read at the commit: a path, or a test's dotted name (tests.test_x.Cls.test_y)
    whose module file moved; anything else as it is."""
    new = translate(arg, moves, exists)
    if new != arg or not DOTTED.match(arg):
        return new
    parts = arg.split(".")
    # The longest prefix that is a moved module file: under a moved folder, the longer ones name no file.
    for n in range(len(parts), 0, -1):
        file = "/".join(parts[:n]) + ".py"
        if target(file, moves) and (moved := translate(file, moves, exists)) != file:
            return ".".join([moved[:-3].replace("/", "."), *parts[n:]])
    return arg


def freeze_paths(command):
    """The paths a freeze command holds (`git ... diff --exit-code <sha> -- <paths>`); None for any other."""
    if not all(word in command for word in ("diff", "--exit-code", "--")) or not any(SHA.match(a) for a in command):
        return None
    return command[command.index("--") + 1 :]


def translate_entry(entry, moves, exists):
    """A recorded break read at the commit: its file and each command argument moved, in a copy with the
    same keys in the same order. A freeze is not moved: its paths name what was frozen, and invariants.py
    holds the freeze on the new paths (moved_freeze)."""
    if freeze_paths(entry.get("command", [])) is not None:
        return entry
    moved = dict(entry)
    if "file" in moved:
        moved["file"] = translate(moved["file"], moves, exists)
    if "command" in moved:
        moved["command"] = [translate_arg(a, moves, exists) for a in moved["command"]]
    return moved


def moved_freeze(entry, moves, exists):
    """"old -> new" for each path of a freeze entry that moved at the commit; none for any other entry."""
    paths = freeze_paths(entry.get("command", []))
    return [f"{p} -> {new}" for p in paths or [] if (new := translate(p, moves, exists)) != p]


def test_dirs(moves):
    """The folders the tests may sit in: tests, then each place a move took tests or a test file to."""
    found = {new for old, new in moves if old == "tests"}
    found |= {posixpath.dirname(new) for old, new in moves if old.startswith("tests/")}
    return ["tests", *sorted(found - {"tests", ""})]
