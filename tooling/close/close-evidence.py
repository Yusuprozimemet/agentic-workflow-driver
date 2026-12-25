"""Replay the day closed, or the short spec landed, by a push, or an explicitly requested day on main;
with --all, every closed day on main, into the report the dashboard reads; with --rehearse, a closing
branch before it merges.

    python tooling/close/close-evidence.py --rehearse day-NN/close-the-day [--base main] [--head <rev>]

A rehearsal replays the branch as its merge would: the merge of --head (the branch) into --base, made
as a commit on no branch whose subject is a closing merge's, checked out in a scratch worktree, and
evidence.py run there. It moves no ref and touches no file but its report, evidence-rehearsal.json. Unlike the replay
after the merge, it also fails a ticked `new` criterion with no break to replay (#212, S21): five
of Day 12's were left "holds, never broken" by a close that passed.
A branch that closes no day and lands no short spec has nothing to rehearse, and passes. It reads
what is committed: commit the close first. It is not the replay after the merge: `main` can move in
between, and a squash merge is found by its title, which a rehearsal never sees.

    python tooling/close/close-evidence.py --rehearse day-NN/close-the-day [--base main] [--head <rev>] --text-only

With --text-only it reads the closing spec's broken: lines against its break manifest at the same
merge, and replays nothing: no worktree, no Verify line, no break, no report. It reads four
rules of the replay and no other: a ticked hold with no broken: line, a ticked new one with no
break to run, a break with no entry in the manifest, and a break recorded more than once. What
else the replay fails without a run is left to it: a close with nothing ticked, an unticked
criterion with no Not proven: line, a criterion proved by nothing, a named test that is not
defined, no Verify block. On #448
seven lines that were a fault of the text were reported after 267.6 s of replay. It is stricter
than the replay in one place: a break recorded twice fails here on every machine, where the replay
on Windows answers a posix_only entry "not replayed" before it counts (no break is recorded twice in any manifest today).
"""
import argparse
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from evidence import BROKEN, close_commit, closed_specs, closing_spec, criteria, joined

EVIDENCE = str(Path(__file__).with_name("evidence.py"))
REHEARSAL = "evidence-rehearsal.json"
# The rehearsal commit's author: a CI runner has no identity, and commit-tree refuses without one.
IDENTITY = {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER")
            for what, value in (("NAME", "rehearsal"), ("EMAIL", "rehearsal@localhost"))}


def run(*args, **more):
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", **more)


def break_text(commit, spec):
    """The ticked criteria's broken: lines at `commit`, read against the break manifest as evidence.py's
    break loop reads them, worded as it words them; 1 on a fault. Nothing is run."""
    sys.stdout.reconfigure(encoding="utf-8")  # the lines hold "→", and a Windows pipe is cp1252
    name, folder = posixpath.basename(spec), posixpath.dirname(spec)
    day = re.match(r"day-(\d{2})-", name)
    manifest = (posixpath.join(folder, "breaks", f"day-{day.group(1)}.json") if day else
                posixpath.join(posixpath.dirname(folder), "breaks", f"{name[:-3]}.json"))
    shown = run("show", f"{commit}:{manifest}")
    times = {}
    for entry in json.loads(shown.stdout) if not shown.returncode else []:
        times[entry["what"]] = times.get(entry["what"], 0) + 1
    ticked = {cid: lines for cid, lines in criteria(run("show", f"{commit}:{spec}").stdout).items()
              if lines[0].startswith("- [x]")}
    faults = []

    def fail(cid, what, why):
        faults.append(cid)
        print(f"FAIL  {cid} broken:{' ' + what if what else ''} → {why}")

    for cid, lines in ticked.items():
        found = [m.groups() for line in joined(lines) if (m := BROKEN.match(line))]
        if not found and "**hold**" in lines[0]:
            fail(cid, "", "a hold criterion with no broken: line")
        elif "**new**" in lines[0] and all(what == "none" for what, _ in found):
            fail(cid, "", "a new criterion with no break the replay can run: it would stay 'holds, never broken'")
        for what, _ in found:
            if what == "none":
                continue
            if what not in times:
                fail(cid, what, f"no arguments in {manifest}")
            elif times[what] > 1:
                fail(cid, what, f"recorded {times[what]} times in {manifest}: give each break a name of its own")
    if faults:
        ids = list(dict.fromkeys(faults))
        print(f"text only: {len(faults)} break line fault(s): {', '.join(ids)}")
        return 1
    print(f"text only: {len(ticked)} ticked criterion(s) read, no break line fault; nothing was replayed")
    return 0


def rehearse(branch, base, head, text_only=False):
    """Replay `branch` as merged into `base`; evidence.py's exit status, or 1 when there is no merge to replay.
    With text_only, read its break lines alone (break_text): no worktree, no report."""
    sides = []
    for rev in (base, head):
        sha = run("rev-parse", "--verify", "-q", f"{rev}^{{commit}}").stdout.strip()
        if not sha:
            print(f"FAIL  {rev}: no such commit")
            return 1
        sides.append(sha)
    merged = run("merge-tree", "--write-tree", "--no-messages", *sides)
    if merged.returncode:
        print(f"FAIL  {head} does not merge into {base}: " +
              ("conflicts" if merged.returncode == 1 else merged.stderr.strip()))
        return 1
    commit = run("commit-tree", merged.stdout.split()[0], "-p", sides[0], "-p", sides[1], "-m",
                 f"Merge pull request #0 from rehearsal/{branch}", env=dict(os.environ, **IDENTITY)).stdout.strip()
    try:
        spec = closing_spec(commit)
    except ValueError as error:
        print(f"FAIL  {error}")
        return 1
    if spec is None:
        print("not a closing branch: nothing to rehearse")
        return 0
    if text_only:
        return break_text(commit, spec)
    report, worktree = os.path.abspath(REHEARSAL), tempfile.mkdtemp(prefix="rehearsal-")
    added = run("worktree", "add", "--detach", worktree, commit)
    if added.returncode:
        shutil.rmtree(worktree, ignore_errors=True)
        print(f"FAIL  no worktree at {commit[:7]}: {added.stderr.strip()}")
        return 1
    try:
        print(f"rehearsal: {branch} merged into {sides[0][:7]} as {commit[:7]}, a commit on no branch", flush=True)
        return subprocess.call([sys.executable, EVIDENCE, spec, "--ref", commit, "--json", report,
                                "--new-needs-break"], cwd=worktree)
    finally:
        run("worktree", "remove", "--force", worktree)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--day", default="", help="optional day number to replay on main")
    parser.add_argument("--all", metavar="PATH", help="replay every closed day on main into this report")
    parser.add_argument("--cache", metavar="PATH", help="with --all: evidence.py's --cache, so a day replays "
                        "again only when something it reads has changed")
    parser.add_argument("--rehearse", metavar="BRANCH", help="replay this closing branch as its merge into "
                        f"--base would, before it merges, into {REHEARSAL}")
    parser.add_argument("--base", default="main", help="with --rehearse: what the branch merges into")
    parser.add_argument("--head", help="with --rehearse: the branch's commit, when it is not the branch by name")
    parser.add_argument("--text-only", action="store_true", help="with --rehearse: read the closing spec's broken: "
                        "lines against the break manifest, and replay nothing")
    args = parser.parse_args()
    if args.text_only and not args.rehearse:
        parser.error("--text-only goes with --rehearse")  # never the replay of --commit
    if args.rehearse:
        return rehearse(args.rehearse, args.base, args.head or args.rehearse, args.text_only)
    if args.all:
        specs = closed_specs("main")
        if not specs:
            print("no closed day on main")
            return 0
        # The page reads every break from replay-history.json alone: two replays disagreed (#211, N4).
        cache = ["--cache", args.cache] if args.cache else []
        return subprocess.call([sys.executable, EVIDENCE, *specs, "--ref", "main", "--json", args.all, *cache,
                                "--no-breaks"])
    try:
        commit = args.commit
        if args.day:
            if not args.day.isascii() or not args.day.isdecimal() or not 0 <= int(args.day) <= 99:
                raise ValueError("day must be a number from 0 to 99")
            day = f"{int(args.day):02d}"
            commit = close_commit(day, "main")
            if not commit:
                raise ValueError(f"day-{day}: no closing commit on main")
        spec = closing_spec(commit)
    except ValueError as error:
        print(f"FAIL  {error}")
        return 1
    if spec is None:
        print("not a closing commit")
        return 0
    return subprocess.call([sys.executable, EVIDENCE, spec, "--ref", "main", "--json", "evidence.json"])


if __name__ == "__main__":
    sys.exit(main())
