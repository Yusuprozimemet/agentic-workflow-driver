"""Run each test a track's `new` criteria name, on the code before the track and on the track, and
print one line per test.

    python tooling/breaks/track-red.py --branch <day-NN/track-x-slug|day-NN/spec-slug|change/slug> [--base main] [--runner unittest]

A `new` criterion must fail on the code before the day (specs/README.md); a pilot of the kit merged
two tracks without the `seen red:` record. CI runs this on every PR ("Track tests seen red") with `--runner` set to the
repository variable TRACK_RED_RUNNER: `unittest`, `pytest`, `maven`, and `npm` select a runner. A value holding
`{test}` is a command of the project's own (`./gradlew test --tests {test}`): split as a POSIX shell would, with no
shell run, and `{test}` replaced by the test's name. It has no summary line to read, so its exit code is the
result: non-zero on the base is red, zero on the head is green, and a base that fails to build or load the test
counts as red too: read its line. Anything else cannot run. Empty, the variable unset, fails a track that owns a `new` criterion (it used to pass as "not
configured", and a green check was read as proof) and passes everything else as before, a spec PR aside, which needs no runner. It runs the tests again;
it cannot show the track's author did. What it checks comes from the spec, never the diff (a PR that adds
tests pinning what holds is not a track):

- A day track reads `specs/day-NN-*.md` from the base. A `change/<slug>` reads
  `specs/changes/<slug>.md` from the checked-out head, and owns all its criteria. A spec PR,
  `day-NN/spec-<slug>`, reads `specs/day-NN-*.md` from the head and runs no test: each criterion,
  `hold` too, must be named in a row of its Tracks table (a project's Day 4 spec change merged with a
  `new` one in no row, seen only on its first track's PR). Other branches pass without a check.
- A one-row Tracks table owns every criterion; otherwise a track owns what its Work cell names
  (`C2.1`, `C2.1–C2.3`), and a `new` criterion no row names fails.
- Only a `new` criterion's `Test:` field is read: the backticked names right after it. All `hold`
  passes; a `new` one with no `Test:`, or a name that matches no test here, fails.
- The spec must be readable, or a `new` criterion passes unseen: no Acceptance criteria section,
  none in it, an item at the margin that is not `- [ ] CN.N **new**` or `**hold**`, or a repeated
  id fails, whichever track the branch is. A short spec's IDs must match its slug.
- Each test runs alone on the base (seen-red.py's `on_base`) and here. There it must report
  "FAILED", by an assertion or by an error the test raised (a name the change adds is missing),
  not because a test module did not load (an import, not the behaviour); here, "OK".

Exit 0 when every test does both, or nothing applies; 1 when any check fails; 2 when it cannot run.
"""
import argparse
import importlib.util
import os
import re
import shlex
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("seen_red", os.path.join(HERE, "seen-red.py"))
seen_red = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seen_red)
git = seen_red.git

TRACK_BRANCH = re.compile(r"^day-(\d{2})/track-([0-9a-z]+)(?=-|$)")  # pr-names.py's BRANCH_TRACK
CHANGE_BRANCH = re.compile(r"^change/([a-z0-9]+(?:-[a-z0-9]+)*)$")
SPEC_BRANCH = re.compile(r"day-(\d{2})/spec-[0-9A-Za-z][0-9A-Za-z-]*")  # criteria-wording.py's exemption too
CRITERION = re.compile(r"^- \[[ xX]\] (C\d+\.\d+|S-[a-z0-9]+(?:-[a-z0-9]+)*\.\d+) \*\*(new|hold)\*\*", re.M)
LIST_ITEM = re.compile(r"^[-*+] .*$", re.M)  # an item at the margin; a criterion's wrap is indented
TEST_FIELD = re.compile(r"Test:\s*((?:`[^`]+`(?:\s*,?\s*(?:and\s+)?(?=`))?)+)")
NAMED = re.compile(r"C(\d+)\.(\d+)(?:\s*[–-]\s*C?\1\.(\d+))?")
ROW = re.compile(r"^\|\s*([0-9A-Za-z]+)\s*\|(.*)\|\s*$", re.M)
RAN = re.compile(r"^Ran (\d+) tests?\b", re.M)
SUMMARY = re.compile(r"^(OK.*|FAILED \((.*)\))$", re.M)
LIST_TESTS = ("import unittest\nwalk = lambda s: [i for t in s for i in (walk(t) if isinstance(t, unittest.TestSuite) "
              "else [t.id()])]\nimport os\nprint('\\n'.join(walk(unittest.TestSuite(unittest.defaultTestLoader.discover("
              "d, top_level_dir='.') for d in ['tests'] * (os.path.isdir('tests') or os.path.isfile('tests.py')) + ['driver/tests'] * os.path.isdir('driver/tests')))))")
NOT_LOADED = re.compile(r"^ERROR: .*\(unittest\.loader\._FailedTest\b", re.M)
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
RUNNERS = {
    "unittest": lambda name: [sys.executable, "-m", "unittest", name],
    "pytest": lambda name: [sys.executable, "-m", "pytest", name],
    "maven": lambda name: ["mvn", "clean", "test", f"-Dtest={name}"],
    "npm": lambda name: ["npm", "test", "--", name],
}


TEMPLATE = "{test}"  # in TRACK_RED_RUNNER, a command of the project's own
SUPPORTED = f"{', '.join(RUNNERS)}, or a command holding {TEMPLATE}"


def is_command(runner):
    return TEMPLATE in runner


def runner_command(runner, name):
    if is_command(runner):
        return [part.replace(TEMPLATE, name) for part in shlex.split(runner)]
    return RUNNERS[runner](name)


def runner_result(runner, run):
    if runner == "unittest":
        return result(run)
    output = run.stdout + run.stderr
    if is_command(runner):  # no summary to read: the exit code is the result, the last line the report
        last = [line.strip() for line in output.splitlines() if line.strip()][-1:] or ["no output"]
        return 1, f"{last[0]} (exit {run.returncode})", int(run.returncode != 0), 0
    if runner == "maven":
        matches = re.findall(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)[^\n]*", output)
        if not matches:
            return 0, "no summary line", 0, 0
        total, failures, errors, skipped = map(int, matches[-1])
        return total - skipped, matches[-1], failures, errors
    if runner == "pytest":
        summaries = re.findall(r"^=+\s*(.*?)\s*=+\s*$", output, re.M)
        line = summaries[-1] if summaries else "no summary line"
        failures = re.search(r"\b(\d+) failed\b", line)
        errors = re.search(r"\b(\d+) errors?\b", line)
        passed = re.search(r"\b(\d+) passed\b", line)
        return sum(int(m.group(1)) for m in (failures, errors, passed) if m), line, int(failures.group(1)) if failures else 0, int(errors.group(1)) if errors else 0
    lines = re.findall(r"^\s*Tests(?::|\s+)\s*(.*)$", output, re.M)
    line = lines[-1] if lines else "no summary line"
    failures = re.search(r"\b(\d+) failed\b", line)
    passed = re.search(r"\b(\d+) passed\b", line)
    return sum(int(m.group(1)) for m in (failures, passed) if m), line, int(failures.group(1)) if failures else 0, 0


def section(text, title):
    m = re.search(rf"^## {title}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


def criteria(spec):
    """{id: (tag, the names in its Test: field)}, in the spec's order."""
    body = section(spec, "Acceptance criteria")
    starts = list(CRITERION.finditer(body))
    found = {}
    for m, nxt in zip(starts, starts[1:] + [None]):
        block = body[m.start():nxt.start() if nxt else len(body)]
        block = re.split(r"^- ", block[2:], maxsplit=1, flags=re.M)[0]  # up to any other list item
        field = TEST_FIELD.search(block)
        found[m.group(1)] = (m.group(2), re.findall(r"`([^`]+)`", field.group(1)) if field else [])
    return found


def unread(spec):
    """What in the Acceptance criteria the check cannot read. Each would pass unseen: a `new` line
    the pattern misses is no criterion, and a repeated id keeps only its last tag."""
    if not re.search(r"^## Acceptance criteria\s*$", spec, re.M):
        return ["the spec has no `## Acceptance criteria` section"]
    body = section(spec, "Acceptance criteria")
    problems = [f'cannot read "{line[:40].rstrip()}" as `- [ ] CN.N **new**` or `**hold**`'
                for line in LIST_ITEM.findall(body) if not CRITERION.match(line)]
    ids = [m.group(1) for m in CRITERION.finditer(body)]
    if not ids and not problems:
        problems.append("the Acceptance criteria section lists no criterion")
    return problems + [f"{c} is listed {ids.count(c)} times" for c in dict.fromkeys(ids) if ids.count(c) > 1]


def tracks(spec):
    """{track, lower case: the ids its Work cell names}."""
    rows = {}
    for m in ROW.finditer(section(spec, "Tracks")):
        if m.group(1).lower() == "track":
            continue
        ids = []
        for n in NAMED.finditer(m.group(2)):
            last = int(n.group(3) or n.group(2))
            ids += [f"C{n.group(1)}.{i}" for i in range(int(n.group(2)), last + 1)]
        rows[m.group(1).lower()] = ids
    return rows


def owned(spec, track):
    """The criteria the track owns, {id: (tag, names)}, and the problems in how the spec assigns them."""
    rows, all_ = tracks(spec), criteria(spec)
    if track not in rows:
        return {}, [f"track {track.upper()} is not a row of the spec's Tracks table"]
    if len(rows) == 1:
        return all_, []
    return {c: v for c, v in all_.items() if c in rows[track]}, unnamed(spec, ("new",))


def unnamed(spec, tags=("new", "hold")):
    """The criteria of those tags that no row of the Tracks table names; a one-row table owns them all."""
    rows = tracks(spec)
    if len(rows) == 1:
        return []
    named = {i for ids in rows.values() for i in ids}
    return [f"{c} is {tag} and no row of the Tracks table names it" for c, (tag, _) in criteria(spec).items()
            if tag in tags and c not in named]


def unread_rows(spec):
    """What in the Tracks table `tracks` drops: a line it cannot read, or an earlier row of a repeated
    track. With one row left of two, that row would own every criterion."""
    lines = [line for line in section(spec, "Tracks").splitlines()
             if line.lstrip().startswith("|") and not re.fullmatch(r"[\s|:-]+", line)]
    problems = [f'cannot read the Tracks row "{line[:40].rstrip()}" as `| A | owner | work |`'
                for line in lines if not ROW.match(line)]
    names = [m.group(1).upper() for m in map(ROW.match, lines) if m]
    return problems + [f"track {n} has {names.count(n)} rows in the Tracks table"
                       for n in dict.fromkeys(names) if names.count(n) > 1]


def spec_pr(branch):
    """A day-NN/spec-<slug> branch: every criterion of the head's spec, hold too, is named in a row of
    its Tracks table. No test runs. Any other branch that is not a track passes without a check."""
    spec_branch = SPEC_BRANCH.fullmatch(branch)
    if not spec_branch:
        print(f"not applicable: `{branch}` is not a track branch (day-NN/track-<x>-<slug>)")
        return 0
    day = spec_branch.group(1)
    paths = [f for f in os.listdir("specs") if re.fullmatch(rf"day-{day}-.*\.md", f)] if os.path.isdir("specs") else []
    if len(paths) != 1:
        print(f"FAIL: {len(paths)} specs match specs/day-{day}-*.md on the head; the check needs one")
        return 1
    with open(os.path.join("specs", paths[0]), encoding="utf-8") as f:
        text = f.read()
    problems = unread(text) + unread_rows(text) + (unnamed(text) if tracks(text) else ["the spec's Tracks table has no row"])
    for problem in problems:
        print(f"FAIL: {problem}")
    if not problems:
        print(f"Day {day} spec: each of its {len(criteria(text))} criteria has a Tracks row.")
    return 1 if problems else 0


def test_ids():
    return subprocess.run([sys.executable, "-c", LIST_TESTS], capture_output=True, text=True, encoding="utf-8",
                          env=ENV).stdout.split()


def result(run):
    """(tests run, the summary line, failures, errors) of one unittest run. An error a test raised
    counts as a failure: a name the change adds is missing on the base (AttributeError). Only a
    test module that did not load is an error."""
    output = run.stdout + run.stderr
    ran, summary = RAN.findall(output), SUMMARY.findall(output)
    line, counts = summary[-1] if summary else ("no summary line", "")
    count = lambda kind: int((re.search(rf"\b{kind}=(\d+)", counts) or [0, 0])[1])
    not_loaded = len(NOT_LOADED.findall(output))
    return int(ran[-1]) if ran else 0, line, count("failures") + count("errors") - not_loaded, not_loaded


def main(args=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--branch", required=True)
    p.add_argument("--base", default="main")
    p.add_argument("--runner", default="unittest")
    a = p.parse_args(args)
    sys.stdout.reconfigure(encoding="utf-8")  # the arrow; a Windows console's default is cp1252
    if a.runner and a.runner not in RUNNERS and not is_command(a.runner):
        print(f"track-red.py: TRACK_RED_RUNNER `{a.runner}` is not supported; supported runners: {SUPPORTED}",
              file=sys.stderr)
        return 2
    os.chdir(git("rev-parse", "--show-toplevel").strip())

    m, change = TRACK_BRANCH.match(a.branch), CHANGE_BRANCH.fullmatch(a.branch)
    if a.branch.startswith("change/") and not change:
        print("FAIL: change branch slug must contain lowercase letters, numbers and single hyphens")
        return 1
    if not m and not change:
        return spec_pr(a.branch)
    day, track = m.groups() if m else (None, None)
    try:
        base = git("rev-parse", "--short", f"{a.base}^{{commit}}").strip()
        paths = ([f for f in git("ls-tree", "--name-only", base, "specs/").split()
                  if re.fullmatch(rf"specs/day-{day}-.*\.md", f)] if m else [])
    except subprocess.CalledProcessError as e:
        print(f"track-red.py: cannot read {a.base}: {e.stderr.strip()}", file=sys.stderr)
        return 2
    if change:
        slug = change.group(1)
        path = f"specs/changes/{slug}.md"
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError:
            print(f"FAIL: short spec {path} is missing on the head")
            return 1
        ours, problems = criteria(text), unread(text)
        problems += [f"{c} does not belong to short spec {slug}" for c in ours
                     if not re.fullmatch(rf"S-{re.escape(slug)}\.\d+", c)]
        label = f"Short spec {slug}"
    elif len(paths) != 1:
        print(f"FAIL: {len(paths)} specs match specs/day-{day}-*.md on {base}; the check needs one")
        return 1
    else:
        text = git("show", f"{base}:{paths[0]}")
        ours, problems = owned(text, track)
        problems = unread(text) + problems
        label = f"Day {day} track {track.upper()}"
    new = {c: names for c, (tag, names) in ours.items() if tag == "new"}
    if change and not new:
        problems.append(f"short spec {slug} has no new criterion; a behaviour change needs one")
    problems += [f"{c} is new and has no Test: field naming a test in backticks"
                 for c, names in new.items() if not names]
    if not new and not problems:
        subject = f"track {track.upper()} of Day {day}" if m else f"short spec {slug}"
        print(f"not applicable: {subject} owns no new criterion "
              f"(hold: {', '.join(ours) or 'none'})")
        return 0
    if not a.runner:
        if new:
            print(f"FAIL: TRACK_RED_RUNNER is not set, so the {sum(map(len, new.values()))} tests {label}'s "
                  f"new criteria ({', '.join(new)}) name cannot be seen red; "
                  f"set it to the project's runner: {SUPPORTED}")
        for problem in problems:
            print(f"FAIL: {problem}")
        return 1

    ids, runs = test_ids() if a.runner == "unittest" else [], []
    for c, names in new.items():
        for name in names:
            hits = [i for i in ids if i == name or i.endswith("." + name)] if a.runner == "unittest" else [name]
            if len(hits) != 1:
                problems.append(f"{c}: `{name}` matches {len(hits)} tests on the head, not one")
            else:
                runs.append((c, hits[0]))
    if is_command(a.runner) and runs:
        try:
            program = shlex.split(a.runner)[0]
        except ValueError as e:
            print(f"track-red.py: TRACK_RED_RUNNER `{a.runner}` cannot be split: {e}", file=sys.stderr)
            return 2
        if not (os.path.isfile(program) if "/" in program or os.sep in program else shutil.which(program)):
            print(f"track-red.py: TRACK_RED_RUNNER `{a.runner}` runs `{program}`, which is not found here",
                  file=sys.stderr)
            return 2
    commands = [runner_command(a.runner, t) for _, t in runs]
    if os.name == "nt" and a.runner == "npm":
        commands = [["npm.cmd", *command[1:]] for command in commands]
    on_base = seen_red.on_base(base, commands, seen_red.changed_tests(base)) if runs else []
    red = 0
    for (c, t), before, command in zip(runs, on_base, commands):
        here = subprocess.run(seen_red.break_.argv_for(command, os.getcwd()), capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV)
        ran, line, failures, errors = runner_result(a.runner, before)
        ran_here, line_here, failures_here, errors_here = runner_result(a.runner, here)
        if ran < 1:
            problems.append(f"{c}: {t} ran no test on {base}: {line}")
        elif before.returncode == 0 or errors or not failures:
            why = ("it does not see the change" if line.startswith("OK") or is_command(a.runner) else
                   "a test module did not load" if a.runner == "unittest" else "an error, not an assertion")
            problems.append(f"{c}: {t} reports {line} on {base}: {why}")
        elif ran_here < 1 or here.returncode != 0 or failures_here or errors_here:
            problems.append(f"{c}: {t} does not pass on the head: {line_here}")
        else:
            red += 1
            print(f"seen red: {t} ({c}) on {base} → {line}; on the head → OK")
    for problem in problems:
        print(f"FAIL: {problem}")
    print(f"{label}: {red} of {sum(map(len, new.values()))} tests the new criteria "
          f"name fail on {base}, their modules loaded, and pass on the head.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
