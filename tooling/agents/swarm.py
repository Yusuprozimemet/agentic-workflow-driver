"""Start the audit swarm: read-only finders, one per slice of the criteria in force.

    python tooling/agents/swarm.py past [--max N]          # prints the slices, starts nothing
    python tooling/agents/swarm.py past --run [--max N] [--out DIR] [--timeout S]

Direction `past` asks of each criterion still in force (tooling/start/behaviour-index.py) whether
what was called done is still true on the code checked out here (the finders read this working
tree, whatever its branch): a ticked criterion now false, a test that would pass with the
behaviour broken. The criteria are ordered by the test file that checks them,
so one finder reads one file's criteria together, and cut into slices of about 40. This script,
never the model, sets how many finders start: one `claude -p --agent swarm-finder` per slice, 10
at most (`--max` lowers it), and the criteria past the cap are named on stderr, not dropped
silently.

It is started by hand only: the maintainer types `/swarm past` (.claude/skills/swarm/), which runs
this without `--run` first and asks before starting anything. The finders' findings are leads,
not verdicts: they are saved outside the repository (~/.claude/swarm/ by default) and only once
every finder has ended, so that none meets another's in the tree it reads (an earlier run's folder
is kept from a finder by its brief alone), and nothing is opened from them. The finders are read-only by their brief
and by tooling/guards/auditor-guard.py; this script does not lean on that: it compares the
repository before and after the run and exits 1 if it changed.
"""

import argparse
import datetime
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PER_SLICE = 40
CAP = 10
WAIT_AFTER_KILL = 30  # seconds
SEVERITIES = ("high", "medium", "low")
TEST_FILE = re.compile(r"^test_.*\.py$")
CLASS = re.compile(r"^class (\w+)\(", re.M)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def criteria(repo):
    """The rows of the behaviour index in force, in its order."""
    index = _load("behaviour_index", os.path.join(ROOT, "tooling", "start", "behaviour-index.py"))
    rows, _problems = index.collect(os.path.join(repo, "specs"))
    return [row for row in rows if row["state"] == "in force"]


def homes(repo):
    """A test class's name -> the tracked file that defines it; the first in sorted order wins."""
    listed = subprocess.run(["git", "-C", repo, "ls-files"], capture_output=True, text=True).stdout
    found = {}
    # Tracked files only: .claude/state/ holds old checkouts with copies of the tests.
    for path in sorted(p for p in listed.splitlines() if TEST_FILE.match(p.rsplit("/", 1)[-1])):
        try:
            with open(os.path.join(repo, path), encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        for name in CLASS.findall(text):
            found.setdefault(name, path)
    return found


def home(row, homes):
    for test in row["tests"]:
        cls = test.split(".", 1)[0]
        if cls in homes:
            return homes[cls]
    return "specs/" + row["spec"]


def slices(rows, homes, cap=CAP, per=PER_SLICE):
    """(slices, the ids left out by the cap): about `per` criteria a slice, one file's together."""
    ordered = sorted(rows, key=lambda row: home(row, homes))
    n = math.ceil(len(ordered) / per)
    if n <= cap:
        sizes = [len(ordered) // n + (1 if i < len(ordered) % n else 0) for i in range(n)]
        left_out = []
    else:
        sizes = [per] * cap
        left_out = [row["id"] for row in ordered[cap * per:]]
    pieces, start = [], 0
    for k, size in enumerate(sizes, 1):
        part = ordered[start:start + size]
        start += size
        pieces.append({"slice": k, "direction": "past", "criteria": [row["id"] for row in part],
                       "files": sorted({home(row, homes) for row in part})})
    return pieces, left_out


def prompt(piece, rows, homes, total):
    by_id = {row["id"]: row for row in rows}
    lines = [f"Direction: past. Slice {piece['slice']} of {total}.",
             "The criteria of your slice, each ticked in its spec and in force:"]
    for cid in piece["criteria"]:
        row = by_id[cid]
        tests = ", ".join(row["tests"]) or "none"
        lines.append(f"- {cid} ({row['tag']}) specs/{row['spec']} \u00b7 tests: {tests} \u00b7 in {home(row, homes)}")
    lines.append("Reply with the JSON array your brief describes and nothing else.")
    return "\n".join(lines) + "\n"


def findings(reply):
    """The reply as a list of findings, or None when it cannot be read."""
    lines = reply.strip().split("\n")
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].startswith("```"):
        lines = lines[:-1]
    text = "\n".join(lines)
    try:
        data = json.loads(text)
    except ValueError:
        start, end = text.find("["), text.rfind("]")
        if start < 0 or end <= start:
            return None
        try:
            data = json.loads(text[start:end + 1])
        except ValueError:
            return None
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        return None
    return data


def _finder(runner, text, repo, timeout):
    """(stdout, stderr, exit code, timed out) of one finder."""
    cmd = [shutil.which(runner[0]) or runner[0], *runner[1:]]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, cwd=repo)
    try:
        out, err = proc.communicate(text.encode("utf-8"), timeout=timeout)
        return out, err, proc.returncode, False
    except subprocess.TimeoutExpired:
        # On Windows the whole tree: a .cmd shim's child would otherwise hold the pipe open past
        # the time. Elsewhere the one process. The second wait is bounded too: a kill that failed,
        # or a child outside the tree holding the pipe, must not keep the run from ending.
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        else:
            proc.kill()
        try:
            proc.communicate(timeout=WAIT_AFTER_KILL)
        except subprocess.TimeoutExpired:
            pass
        return b"", b"", proc.returncode, True


def _state(repo):
    # Every finder session's hooks publish the dashboard's counts, which moves
    # refs/remotes/origin/dashboard-data; a finder cannot fetch.
    guard = _load("auditor_guard", os.path.join(ROOT, "tooling", "guards", "auditor-guard.py"))
    now = guard.state(repo)
    now["refs"] = [ref for ref in now["refs"] if not ref.startswith("refs/remotes/")]
    return guard, now


def _save(out, k, result):
    """Save one finder's reply; return its findings, or "unreadable" or "timed out"."""
    stdout, stderr, code, timed_out = result
    if timed_out:
        return "timed out"
    # A finder that failed is not read, whatever it printed: "Error [{}]" would parse as a finding.
    found = None if code else findings(stdout.decode("utf-8", "replace"))
    if found is None:
        with open(os.path.join(out, f"slice-{k}.reply.txt"), "wb") as f:
            f.write(stdout + (stderr if code else b""))
        return "unreadable"
    for i, item in enumerate(found, 1):
        item.update({"id": f"P{k}.{i}", "direction": "past", "slice": k})
    with open(os.path.join(out, f"slice-{k}.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(found, indent=1, ensure_ascii=False) + "\n")
    return found


def _counts(saved):
    found = [item for result in saved if isinstance(result, list) for item in result]
    counts = {name: sum(item.get("severity") == name for item in found) for name in SEVERITIES}
    shown = ", ".join(f"{name} {counts[name]}" for name in SEVERITIES)
    unrated = len(found) - sum(counts.values())
    if unrated:
        shown += f", unrated {unrated}"
    return f"swarm past: {len(saved)} finders, {len(found)} findings ({shown})"


def run(rows, homes, cap, out, runner, repo, timeout):
    pieces, _left_out = slices(rows, homes, cap)
    if not pieces:
        print("swarm past: 0 finders, nothing to read")
        return 0
    guard, before = _state(repo)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "slices.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(pieces, indent=1) + "\n")
    texts = [prompt(piece, rows, homes, len(pieces)) for piece in pieces]
    with ThreadPoolExecutor(max_workers=len(pieces)) as pool:
        results = list(pool.map(lambda text: _finder(runner, text, repo, timeout), texts))
    saved = [_save(out, piece["slice"], result) for piece, result in zip(pieces, results)]
    print(_counts(saved))
    for piece, result in zip(pieces, saved):
        k = piece["slice"]
        if result == "unreadable":
            print(f"unreadable: slice {k}, reply kept in slice-{k}.reply.txt")
        elif result == "timed out":
            print(f"timed out: slice {k}")
    print("saved: " + out.replace("\\", "/"))
    _guard, after = _state(repo)
    changed = guard.changes(before, after)
    if changed:
        print("the repository changed during the run (a finder, or another session at work here):")
        print("\n".join(changed))
        return 1
    return 0


def _inside(path, repo):
    path, repo = (os.path.normcase(os.path.realpath(p)) for p in (path, repo))
    try:
        return os.path.commonpath([path, repo]) == repo
    except ValueError:  # another drive
        return False


def _printed(piece):
    ids = piece["criteria"]
    return json.dumps({"slice": piece["slice"], "count": len(ids), "first": ids[0], "last": ids[-1],
                       "files": piece["files"]})


def main(argv=None, repo=None, runner=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("direction", choices=["past"])
    ap.add_argument("--max", type=int, default=CAP, help="at most this many finders (1 to 10)")
    ap.add_argument("--run", action="store_true", help="start the finders")
    ap.add_argument("--out", help="the findings' folder, outside the repository (default ~/.claude/swarm/...)")
    ap.add_argument("--timeout", type=int, default=3600, help="seconds a finder may take")
    args = ap.parse_args(argv)
    if not 1 <= args.max <= CAP:
        ap.error("--max is 1 to 10: the swarm never starts more than 10 finders")
    repo = repo or ROOT
    runner = runner or ["claude", "-p", "--agent", "swarm-finder"]
    out = args.out
    if args.run:
        if out is None:
            stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
            name = os.path.basename(os.path.realpath(repo))
            out = os.path.expanduser(os.path.join("~", ".claude", "swarm", name, f"{stamp}-past"))
        if _inside(out, repo):
            print("swarm: --out must be outside the repository, so that no finder reads another's "
                  "findings", file=sys.stderr)
            return 2
        if shutil.which(runner[0]) is None and not os.path.isfile(runner[0]):
            print(f"swarm: cannot find the runner {runner[0]}", file=sys.stderr)
            return 2
    rows = criteria(repo)
    known = homes(repo)
    pieces, left_out = slices(rows, known, args.max)
    if left_out:
        print(f"left out: {len(left_out)} criteria: {' '.join(left_out)}", file=sys.stderr)
    if args.run:
        return run(rows, known, args.max, out, runner, repo, args.timeout)
    print("[\n" + ",\n".join(_printed(piece) for piece in pieces) + "\n]" if pieces else "[]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
