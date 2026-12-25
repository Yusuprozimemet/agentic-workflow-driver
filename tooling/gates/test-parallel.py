"""Run driver/tests/ one file per process, in parallel; print failures and the counts.

The same tests as `python -m unittest discover -s driver/tests -t .`, each file run by
exactly that command restricted to it (`-p <file>`), so imports and paths do
not change. Most of the suite's time is spent starting processes (the driver,
git, the fake gh), which parallelises well. Each file's time is kept in
.claude/state/test-times.json (gitignored) and the slowest start first.
Finer splits were slower: test_once.py's setUpClass then runs once per test,
and test_once_halt.py, which misses its 5-second stop under load, runs alone.
CI runs the same runner as `-j 1 --shard I/4` in four jobs at once: each job runs a quarter of
the time, split by the seconds in SECONDS, one file at a time, so no test meets the load of the others.

A failing file's whole output is kept in .claude/state/test-failures/ (gitignored), and its
path printed: two flaky failures (D07.27, D08.81) were seen once, not kept, and their cause is
still unknown. --repeat N runs each file N times and says how often each failed, and how often
each failing test in it did: a file's first failure is printed in full, and a second test failing
behind it (C09.4 behind C09.3, #212 S23) is named only in that count. With --of, only the files
named run N times and the others once, as the load: a test that failed in a full run passed 25 of
25 alone (D12.34). pre-push.py without --skip-tests runs a branch's changed test files this way; no pull
request takes that run (CLAUDE.md, "Before pushing").

    python tooling/gates/test-parallel.py            # all tests, one worker per CPU
    python tooling/gates/test-parallel.py -j 4 test_once_*.py
    python tooling/gates/test-parallel.py --repeat 10 test_once_halt.py
    python tooling/gates/test-parallel.py --repeat 5 --of test_heartbeat.py test_issues.py
    python tooling/gates/test-parallel.py -j 1 --shard 2/4
"""

import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
# The driver's tests sit in driver/tests/ since the repository layout (#336); tests/ emptied into tooling/tests/ (#338).
TESTS = {"driver/tests": ROOT / "driver" / "tests"}
TIMES = ROOT / ".claude" / "state" / "test-times.json"
FAILURES = ROOT / ".claude" / "state" / "test-failures"
# Timing-sensitive: the driver must stop within 5 seconds of a halt, which a
# loaded machine misses. Run alone, after the others.
SOLO = {"test_once_halt.py"}
# What the slowest files take in CI, in seconds: the medians of nine runs up to 2026-12-25, every file of
# 10 s or more. Any other file counts as OTHER. Read them again from the lines a shard prints when one
# shard grows past the others.
SECONDS = {
    "test_escape.py": 52,
    "test_phone.py": 37,
    "test_usage_limit.py": 29,
    "test_phase_chain.py": 26,
    "test_verdict_asked.py": 23,
    "test_box_helpers.py": 18,
    "test_notify.py": 17,
    "test_telegram_buttons.py": 14,
    "test_review_loop.py": 13,
    "test_notify_still.py": 12,
    "test_level_2_start.py": 11,
}
OTHER = 3


def folder_of(name):
    """The discover arguments of the folder that holds the file: driver/tests/ imports as driver.tests."""
    return ["-s", "driver/tests", "-t", "."] if (TESTS["driver/tests"] / name).exists() else ["-s", "tests"]


def run(name):
    start = time.monotonic()
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", *folder_of(name), "-p", name],
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out = proc.stdout + proc.stderr
    ran = re.search(r"^Ran (\d+) tests?", out, re.MULTILINE)
    skipped = re.search(r"skipped=(\d+)", out)
    return {
        "name": name,
        "code": proc.returncode,
        "ran": int(ran.group(1)) if ran else 0,
        "skipped": int(skipped.group(1)) if skipped else 0,
        "seconds": time.monotonic() - start,
        "output": out,
    }


FAILED_TEST = re.compile(r"^(?:FAIL|ERROR): (\w+) \(([\w.]+)\)", re.MULTILINE)


def failing_tests(output):
    """The tests one run's unittest output says failed or errored, as "Class.test", in order, once each.
    Python 3.11 on writes "test (module.Class.test)", earlier ones "test (module.Class)"."""
    found = []
    for test, where in FAILED_TEST.findall(output):
        parts = where.split(".")
        found.append(f"{parts[-2] if parts[-1] == test and len(parts) > 1 else parts[-1]}.{test}")
    return list(dict.fromkeys(found))


def keep(result, stamp):
    """Write a failing run's whole output to FAILURES; its path, or None when it cannot be written."""
    path = FAILURES / f"{stamp}-{result['name'].removesuffix('.py')}-{result['round']}.txt"
    try:
        FAILURES.mkdir(parents=True, exist_ok=True)
        path.write_text(result["output"], encoding="utf-8")
    except OSError:
        return None
    return path


def load_times():
    try:
        return json.loads(TIMES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_times(times, results):
    times.update({r["name"]: round(r["seconds"], 2) for r in results})
    try:
        TIMES.parent.mkdir(parents=True, exist_ok=True)
        TIMES.write_text(json.dumps(times, indent=1, sort_keys=True), encoding="utf-8")
    except OSError:
        pass


def shard(names, i, n):
    """The files of shard i of n: the heaviest first (ties by name), each to the shard with the
    fewest seconds so far (ties to the lowest). With equal weights, every n-th of the names sorted."""
    held = [[] for _ in range(n)]
    seconds = [0] * n
    for name in sorted(names, key=lambda name: (-SECONDS.get(name, OTHER), name)):
        least = seconds.index(min(seconds))
        held[least].append(name)
        seconds[least] += SECONDS.get(name, OTHER)
    return sorted(held[i - 1])


def read_shard(value):
    """The I and N of --shard I/N, or None, said on stderr: shard(names, 0, 4) would be the last file."""
    found = re.fullmatch(r"([0-9]+)/([0-9]+)", value)
    if found and 1 <= int(found[1]) <= int(found[2]):
        return int(found[1]), int(found[2])
    print(f"--shard wants I/N with I from 1 to N, not {value}", file=sys.stderr)
    return None


def timed(name):
    """run, and the file's name and seconds printed as it ends: a shard stopped by its time limit says how far it got."""
    result = run(name)
    print(f"{name} {result['seconds']:.1f}s", flush=True)
    return result


def parse(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pattern", nargs="?", default="test*.py")
    parser.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 4)
    parser.add_argument("--repeat", type=int, default=1, metavar="N", help="run each file N times")
    parser.add_argument("--of", nargs="+", default=[], metavar="FILE",
                        help="with --repeat, the files to run N times; the others run once, as the load")
    parser.add_argument("--shard", metavar="I/N", help="run only shard I of N, the files split by the seconds they take")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse(argv)
    picked = read_shard(args.shard) if args.shard is not None else (1, 1)
    if not picked:
        return 2

    jobs = sorted(p.name for folder in TESTS.values() for p in folder.glob(args.pattern))
    every = len(jobs)
    jobs = shard(jobs, *picked)
    if not jobs:
        print("no test files match", file=sys.stderr)
        return 2
    if missing := sorted(set(args.of) - set(jobs)):
        print(f"--of names what the run does not hold: {', '.join(missing)}", file=sys.stderr)
        return 2
    count = {name: max(args.repeat, 1) if not args.of or name in args.of else 1 for name in jobs}
    times = load_times()
    # Slowest first, so a long file does not start last and leave workers idle.
    jobs.sort(key=lambda name: -times.get(name, 1.0))

    start, runner = time.monotonic(), timed if args.shard else run
    rounds = range(max(args.repeat, 1))
    shared = [(name, n) for n in rounds for name in jobs if name not in SOLO and n < count[name]]
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda job: dict(runner(job[0]), round=job[1]), shared))
    results += [dict(runner(name), round=n) for n in rounds for name in jobs if name in SOLO and n < count[name]]
    elapsed = time.monotonic() - start
    save_times(times, results)

    failed = [r for r in results if r["code"] != 0 or r["ran"] == 0]
    stamp, shown = time.strftime("%Y%m%dT%H%M%S"), set()
    for r in failed:
        if r["name"] not in shown:  # with --repeat, each file's first failure in full
            shown.add(r["name"])
            print(f"===== {r['name']} (exit {r['code']}) =====")
            print(r["output"].rstrip())
        path = keep(r, stamp)
        print(f"kept: {path}" if path else f"kept: nothing, {FAILURES} cannot be written")
    ran = sum(r["ran"] for r in results)
    skipped = sum(r["skipped"] for r in results)
    slowest = max(results, key=lambda r: r["seconds"])
    if args.shard:
        print(f"shard {picked[0]}/{picked[1]}: {len(jobs)} of {every} files")
    print(
        f"Ran {ran} tests in {elapsed:.1f}s "
        f"({args.jobs} workers; slowest {slowest['name']} {slowest['seconds']:.1f}s)"
    )
    for name in sorted({r["name"] for r in failed}) if args.repeat > 1 else ():
        print(f"{name} failed {sum(r['name'] == name for r in failed)} of {count[name]}")
        runs = [failing_tests(r["output"]) for r in failed if r["name"] == name]
        for test in dict.fromkeys(t for tests in runs for t in tests):
            print(f"  {test} failed {sum(test in tests for tests in runs)} of {count[name]}")
    if failed:
        print(f"FAILED ({len(failed)}: {', '.join(sorted({r['name'] for r in failed}))})")
        return 1
    print(f"OK (skipped={skipped})" if skipped else "OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
