"""Whether each in-force criterion still holds at each merge on main: its breaks re-run on that merge's code.

    python tooling/counts/replay-history.py [--out docs/dashboard/replay-history.json] [--since <sha>] [--ref main]
                                     [--jobs N]

evidence.py replays a day at its own close commit; this replays the criteria on later code. For each
merge on --ref's first-parent line from --since on (read from --out after the first run) that has no
row for this platform yet, at a scratch worktree of that merge:

- a closing merge samples every in-force criterion (behaviour-index.py) of the days closed by then;
- a `day-NN/...` merge samples Day NN's criteria, once Day NN has closed (till then it waits);
- any other merge samples the criteria of the last day closed before it;
- and a merge that changes a closed day's specs/breaks/day-NN.json samples that day's criteria too.

A merge with rows for this platform is sampled again only for the days it lacks, never for a
closing merge's: a break re-recorded after the closing re-check is re-checked once.

Each `broken:` line under a sampled criterion re-runs through break.py from specs/breaks/day-NN.json,
which runs the check clean first; a criterion with no `broken:` line runs its named tests clean. The
specs and breaks files are read as they stand now, so a corrected manifest corrects the history.
Each check gets one state:

- holds: the check passes clean and fails with the break in (a near miss: passes with it in);
- holds, never broken: the tests pass clean and no `broken:` line was ever recorded, so nothing shows
  they can fail;
- code broken: the check fails clean: the code no longer does what was promised;
- test weakened: the check passes with the break in, or its named test was removed;
- break no longer applies: the file is gone, or the find text no longer occurs exactly once;
- not applicable on this platform: a "posix_only" break, on Windows;
- not runnable: no recorded arguments, `broken: none`, nothing to run, or break.py refused to run;
- live only: `broken: none` under a criterion that names DRIVER_LIVE_CLI, a check on the installed
  Claude Code that has no replay;
- not yet in force: a merge before the day's close, where the named test or the edited code is not there yet.

A check is keyed by a hash of what it reads at the merge: the trees of tests/, driver/ (which holds the
driver's hooks/, rules/ and tests/ since #336), hooks/ and rules/ (where an older merge holds them), run-steps.py, the file a break edits and the files the named test modules name under scripts/
or the root, the entry, break.py, the platform and Python. A key already measured is copied, with
`reused_from`, not run again. Rows are written in a fixed order, one a line, with no times.

A merge's checks run --jobs at a time (default: the machine's processors less two), each worker in a
scratch worktree and under a break.py lock of its own, since a break edits the tree it runs in. A
check that did not hold beside the others is measured again alone, and that result is the one kept:
two checks can share a port or a file. --out is written after every merge, so a run that is stopped
keeps what it measured and the next run goes on from there.
"""
import argparse
import functools
import hashlib
import importlib.util
import json
import os
import platform
import queue
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, os.pardir, file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ev = load("evidence", "close/evidence.py")
bi = load("behaviour_index", "start/behaviour-index.py")
break_ = load("break_", "breaks/break.py")
pm = ev.path_map
git = ev.git

OUT = "docs/dashboard/replay-history.json"
STATES = ["holds", "holds, never broken", "code broken", "test weakened", "break no longer applies",
          "not applicable on this platform", "not runnable", "live only", "not yet in force"]
NEVER_BROKEN = "holds, never broken"


def upgrade(row):
    """A row an older run wrote as "holds" with no break to check its teeth, as the state it now gets."""
    if row.get("state") == "holds" and (row.get("detail") or "").startswith("teeth unchecked"):
        return dict(row, state=NEVER_BROKEN)
    return row
READS = ["tests", "dashboard", "driver", "hooks", "rules", "run-steps.py", ".gitignore", "pyproject.toml", "requirements.txt"]
DAY_BRANCH = re.compile(r"^Merge pull request #\d+ from \S+?/day-(\d{2})/|^Day (\d{2}) ")
PR = re.compile(r"#(\d+)")
# A test's dotted name, under tests/ or a folder tooling/path-map.json moved tests to (driver.tests...).
DOTTED = re.compile(r"^((?:\w+\.)*tests)\.(\w+)\.(\w+)\.(test_\w+)$")
# A path a test module builds or names: ROOT / "scripts" / "spec-drift.py", tooling/gates/pr-names.py, or
# ROOT / "dashboard/build/spec-drift.py" since the dashboard moved (#335).
NAMED = re.compile(r'"(scripts|tooling|hooks|rules|docs|specs)"\s*/\s*"([\w.-]+)"|\b((?:scripts|tooling|specs|docs|dashboard)/[\w./-]+\.\w+)')
PLATFORM = "windows" if os.name == "nt" else "linux" if sys.platform.startswith("linux") else sys.platform


def merges(ref, since):
    """(position, sha, subject) for each first-parent commit of ref from since on, oldest first."""
    out = git("log", "--first-parent", "--reverse", "--format=%H%x00%s", f"{since}^..{ref}").splitlines()
    first = int(git("rev-list", "--first-parent", "--count", since).strip())
    return [(first + i, *line.split("\0", 1)) for i, line in enumerate(out)]


def closes(ref):
    """{day: first-parent position of its close} for each closed day on ref."""
    out = {}
    for path in ev.closed_specs(ref):
        day = re.match(r"specs/day-(\d{2})-", path).group(1)
        out[day] = int(git("rev-list", "--first-parent", "--count", ev.close_commit(day, ref)).strip())
    return out


def manifest_days(sha):
    """The days whose specs/breaks/day-NN.json the merge sha changed, against its first parent."""
    out = git("diff", "--name-only", f"{sha}^1", sha, "--", "specs/breaks").split()
    return {m.group(1) for p in out if (m := re.match(r"specs/breaks/day-(\d{2})\.json$", p))}


def sampled_days(n, subject, closed, changed=()):
    """The days whose criteria a merge at position n samples, and "all" or "day"; None to wait.
    changed: the days whose breaks manifest the merge changed; a closed one is sampled too."""
    done = sorted(d for d, at in closed.items() if at <= n)
    if any(at == n for at in closed.values()):
        return done, "all"
    m = DAY_BRANCH.match(subject)
    if m:
        day = m.group(1) or m.group(2)
        if day not in closed:
            return None
        days = {day}
    else:
        days = set([d for d in done if closed[d] < n][-1:])
    return sorted(days | {d for d in changed if d in closed and closed[d] < n}), "day"


def still_to_sample(days, mode, measured):
    """The days a merge still needs, given the days it has rows for on this platform: a closing
    merge ("all") with any row is done; any other gets the days it lacks."""
    if mode == "all" and measured:
        return []
    return [d for d in days if d not in measured]


def checks(specs, days):
    """(day, criterion, check name, entry or None, tests, report, live) for each sampled in-force
    criterion, in order; live when the criterion names DRIVER_LIVE_CLI."""
    in_force = {r["id"] for r in bi.collect(specs)[0] if r["state"] == "in force"}
    out = []
    for day in days:
        path = [p for p in os.listdir(specs) if p.startswith(f"day-{day}-") and p.endswith(".md")][0]
        with open(os.path.join(specs, path), encoding="utf-8") as f:
            text = f.read()
        breaks = os.path.join(specs, "breaks", f"day-{day}.json")
        recorded = {}
        if os.path.isfile(breaks):
            with open(breaks, encoding="utf-8") as f:
                recorded = {e["what"]: e for e in json.load(f)}
        for cid, lines in ev.criteria(text).items():
            if not lines[0].startswith("- [x]") or cid not in in_force:
                continue
            tests = sorted(set(ev.TEST.findall("\n".join(lines))))
            found = [m.groups() for line in ev.joined(lines) if (m := ev.BROKEN.match(line))]
            live = "DRIVER_LIVE_CLI" in "\n".join(lines)
            for what, report in found:
                out.append((day, cid, what, recorded.get(what), tests, report, live))
            if not found:
                out.append((day, cid, "tests", None, tests, None, live))
    return out


def order(cid):
    return tuple(int(x) for x in re.findall(r"\d+", cid))


def key(sha, entry, tests, pre, moves=()):
    """What a check reads at the merge, hashed; moves: the path map's, whose new places it reads too."""
    h = hashlib.sha256(json.dumps([entry, tests, pre, PLATFORM, platform.python_version()]).encode())
    paths = list(READS) + [t for p in READS if (t := pm.target(p, moves))]
    if entry:
        paths.append(entry["file"])
        paths += [f"{m.group(1).replace('.', '/')}/{m.group(2)}.py" for a in entry["command"]
                  if (m := DOTTED.match(a))]
    paths += [f"{mod.replace('.', '/')}.py" for cls, _ in tests if (mod := test_module(sha, cls))]
    dirs = pm.test_dirs(moves)
    for path in list(paths):
        if any(path.startswith(d + "/") for d in dirs) and path.endswith(".py"):
            paths += named(sha, path)
    for path in sorted(set(paths)):
        h.update(f"\0{path}\0{object_at(sha, path)}".encode())
    with open(ev.BREAK, "rb") as f:
        h.update(f.read())
    return h.hexdigest()[:16]


# What a commit holds does not change, and a merge's checks ask for the same paths: each is asked once.
@functools.lru_cache(maxsize=None)
def named(sha, path):
    source = git("show", f"{sha}:{path}", check=False)
    return ["/".join(p for p in m.groups()[:2]) if m.group(1) else m.group(3) for m in NAMED.finditer(source)]


@functools.lru_cache(maxsize=None)
def object_at(sha, path):
    return git("rev-parse", "-q", "--verify", f"{sha}:{path}", check=False).strip()


@functools.lru_cache(maxsize=None)
def test_module(sha, cls):
    hit = git("grep", "-l", "-E", rf"^class {cls}\b", sha, "--", *pm.test_dirs(pm.load()), check=False).split()
    return hit[0].split(":", 1)[1][:-3].replace("/", ".") if hit else None


@functools.lru_cache(maxsize=None)
def text_at(sha, path):
    return git("show", f"{sha}:{path}", check=False)


def pinned_away(sha, entry):
    """Whether a recorded break is pinned to a commit (`at`) and its line is gone at sha: the close's
    replay runs it at its pin (evidence.py), and no later code can say more of it (C10.29, #201)."""
    return "at" in entry and text_at(sha, entry["file"]).count(entry["find"]) != 1


def pinned(specs):
    """(day, what) of each recorded break pinned to a commit."""
    folder, out = os.path.join(specs, "breaks"), set()
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if m := re.fullmatch(r"day-(\d{2})\.json", name):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                out |= {(m.group(1), e["what"]) for e in json.load(f) if "at" in e}
    return out


def classify(entry, tests, report, worktree, sha, pre, env):
    """(state, detail) of one check at the worktree of sha; pre: the merge comes before the day's close.
    A check that holds has a detail only when it reported other than the spec's `broken:` line."""
    missing = lambda why: ("not yet in force", why) if pre else ("test weakened", why)
    if entry is None and not tests:
        return "not runnable", "no test or break to replay"
    if entry is None:
        for cls, name in tests:
            if not ev.test_exists(sha, cls, name):
                return missing(f"{cls}.{name} not defined")
        names = [f"{test_module(sha, cls)}.{cls}.{name}" for cls, name in tests]
        run = subprocess.run([sys.executable, "-m", "unittest", *names], cwd=worktree, env=env,
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        if run.returncode == 0:
            return NEVER_BROKEN, "teeth unchecked: no broken: line"
        return "code broken", ev.normal(run.stderr.strip().splitlines()[-1] if run.stderr.strip() else "failed")
    for arg in entry["command"]:
        m = DOTTED.match(arg)
        if m and not ev.test_exists(sha, m.group(3), m.group(4)):
            return missing(f"{m.group(3)}.{m.group(4)} not defined")
    path = os.path.join(worktree, entry["file"])
    if not os.path.isfile(path):
        return ("not yet in force" if pre else "break no longer applies"), f"{entry['file']} is gone"
    with open(path, "rb") as f:
        count = break_.occurrences(entry["find"], f.read())  # in the file's own line endings, as break.py runs it
    if count != 1:
        return ("not yet in force" if pre else "break no longer applies"), f"the find text occurs {count} times"
    if entry.get("posix_only") and os.name == "nt":
        return "not applicable on this platform", "a POSIX-only break"
    command = [ev.bash(), *entry["command"][1:]] if entry["command"][0] == "bash" else entry["command"]
    expect = ["--expect-stdout", entry["expect_stdout"]] if "expect_stdout" in entry else []
    run = subprocess.run([sys.executable, ev.BREAK, "--replay", "--file", path, "--find", entry["find"], "--replace",
                          entry["replace"], "--what", entry["what"], "--cwd", worktree, *expect, "--", *command],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    lines = (run.stdout + run.stderr).strip().splitlines() or [f"break.py exited {run.returncode}"]
    said = ev.normal(lines[-1].split(" → ", 1)[-1] if run.returncode == 0 else lines[0])
    if run.returncode == 1 and lines[0].startswith(ev.PASSED):
        return ("holds", None) if entry.get("passes") else ("test weakened", said)
    if run.returncode == 0:
        if entry.get("passes"):
            return "code broken", "the near miss now fails"
        return "holds", None if report is None or said == ev.normal(report) else f"reported {said}"
    if "the check fails without the break" in lines[0]:
        return "code broken", said
    return "not runnable", said


def measure(todo, sha, env, jobs):
    """(state, detail) of each (entry, tests, report, pre) at sha, in todo's order, up to `jobs` at a time."""
    if not todo:
        return []
    root, slots, trees = tempfile.mkdtemp(prefix="replay-"), queue.Queue(), []

    def one(check, slot=None):
        entry, tests, report, pre = check
        tree, own = slot or slots.get()
        try:
            return classify(entry, tests, report, tree, sha, pre, own)
        finally:
            if slot is None:
                slots.put((tree, own))

    try:
        for i in range(max(1, min(jobs, len(todo)))):
            trees.append(os.path.join(root, str(i)))
            git("worktree", "add", "--detach", trees[-1], sha)
            slots.put((trees[-1], dict(env, BREAK_LOCK=os.path.join(root, f"{i}.break-active"))))
        with ThreadPoolExecutor(len(trees)) as pool:
            got = list(pool.map(one, todo))
        if len(trees) > 1:  # what did not hold beside the others is measured again alone, and that is kept
            alone = slots.get()
            got = [g if g == ("holds", None) or g[0] == NEVER_BROKEN else one(check, alone)
                   for g, check in zip(got, todo)]
        return got
    finally:
        for tree in trees:
            git("worktree", "remove", "--force", tree, check=False)
        shutil.rmtree(root, ignore_errors=True)


def sample(n, sha, subject, mode, items, known, pre_of, jobs=1, moves=None, splits=None):
    """The rows of one merge: each check classified, or copied from a row with the same key. moves and
    splits: the path map's, read from the current folder when not given."""
    rows, todo, env = [], {}, dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    moves, splits = pm.load() if moves is None else moves, pm.load_splits() if splits is None else splits
    exists = lambda p: bool(object_at(sha, p))  # noqa: E731
    for day, cid, what, entry, tests, report, live in items:
        pre = n < pre_of[day]
        # A break is read where this merge holds its old paths, its find where a split took it; a moved freeze is
        # invariants.py's on the new paths, not run here; a pinned one, unfollowed, the close's at its pin: pinned_away decides.
        moved = pm.moved_freeze(entry, moves, exists) if entry and "at" not in entry else []
        if entry and not moved:
            entry = pm.translate_entry(entry, moves, exists)
            entry = entry if "at" in entry else pm.follow_split(entry, splits, lambda p, f: text_at(sha, p).count(f))
        if entry and not moved and not pre and pinned_away(sha, entry):
            continue
        row = {"n": n, "merge": sha[:12], "pr": int(m.group(1)) if (m := PR.search(subject)) else None,
               "sample": mode, "day": day, "criterion": cid, "check": what, "platform": PLATFORM}
        rows.append(row)
        if moved:
            row.update(state="break no longer applies", detail="its paths moved: " + ", ".join(moved))
        elif entry is None and what == "none" and live:
            row.update(state="live only", detail="broken: none; the criterion names DRIVER_LIVE_CLI")
        elif entry is None and what != "tests":
            row.update(state="not runnable", detail="broken: none" if what == "none" else "no recorded arguments")
        else:
            row["key"] = key(sha, entry, tests, pre, moves)
            if row["key"] not in known:
                todo.setdefault(row["key"], (row, (entry, tests, report, pre)))
    measured = measure([check for _, check in todo.values()], sha, env, jobs)
    for (row, _), (state, detail) in zip(todo.values(), measured):
        row.update(state=state, detail=detail)
        known[row["key"]] = row
    for row in rows:
        if "state" not in row:
            old = known[row["key"]]
            row.update(state=old["state"], detail=old.get("detail"), reused_from=old["merge"])
    return [{k: v for k, v in r.items() if v is not None} for r in rows]


def write(path, since, rows):
    """The history, in a fixed order: one row a line, keys sorted."""
    rows = sorted(rows, key=lambda r: (r["n"], r["platform"], r["day"], order(r["criterion"]), r["check"]))
    body = ",\n".join("  " + json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows)
    text = (f'{{"schema": 1, "since": {json.dumps(since)}, "states": {json.dumps(STATES)}, "rows": [\n'
            f"{body}\n]}}\n" if rows else f'{{"schema": 1, "since": {json.dumps(since)}, "states": '
            f'{json.dumps(STATES)}, "rows": []}}\n')
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--out", default=OUT)
    p.add_argument("--since", help="the first merge to sample; read from --out once it exists")
    p.add_argument("--ref", default="main")
    p.add_argument("--specs", default="specs")
    p.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 1) - 2),
                   help="checks of one merge run at a time, each in a worktree of its own")
    a = p.parse_args(argv)
    old = {"rows": []}
    if os.path.isfile(a.out):
        with open(a.out, encoding="utf-8") as f:
            old = json.load(f)
    since = a.since or old.get("since")
    if not since:
        p.error("--since is needed until --out exists")
    since = git("rev-parse", since).strip()[:12]
    pins = pinned(a.specs)  # a row an older run wrote of a pinned break's missing line goes: it was no failure
    rows = [upgrade(r) for r in old["rows"]
            if not (r.get("state") == "break no longer applies" and (r["day"], r["check"]) in pins)]
    known = {r["key"]: r for r in rows if "key" in r and "reused_from" not in r}
    done = {}
    for r in rows:
        done.setdefault((r["n"], r["platform"]), set()).add(r["day"])
    closed = closes(a.ref)
    moves, splits = pm.load(), pm.load_splits()
    for n, sha, subject in merges(a.ref, since):
        days = sampled_days(n, subject, closed, manifest_days(sha))
        todo = days and still_to_sample(days[0], days[1], done.get((n, PLATFORM), set()))
        if not todo:
            continue
        new = sample(n, sha, subject, days[1], checks(a.specs, todo), known, closed, a.jobs, moves, splits)
        print(f"{sha[:7]} {days[1]} {len(new)} checks: " + ", ".join(
            f"{s} {c}" for s in STATES if (c := sum(r["state"] == s for r in new))), flush=True)
        rows += new
        write(a.out, since, rows)
    write(a.out, since, rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
