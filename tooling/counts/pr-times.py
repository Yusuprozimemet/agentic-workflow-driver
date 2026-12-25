"""Time each merged pull request end to end, on this machine and on GitHub, into one row a pull request.

    python tooling/counts/pr-times.py [--out docs/dashboard/pr-times.json] [--transcripts ~/.claude/projects] [--repo <this repository>] [--first 435]

A row's time runs from the start of the main sessions that made the pull request to its merge, and
every moment of it goes to one step (`steps`, which adds up to `total` to the rounding): CI from the
opening, a subagent, a command the session ran, the maintainer's turn, or the session's own work. `own` gives
each step's own seconds, which overlap. CI's part is read from GitHub (`gh`), the rest from the main
sessions' transcripts through tooling/token-usage.py's reader; a subagent's time is the main
session's call to it. The file is public: step names, seconds, moments, the number and title.

Claude Code deletes transcripts after some weeks, so a row counted with its sessions is kept as it
is; one counted where none was found is counted again. dashboard/build/publish-counts.py runs this
and pushes the file to the dashboard-data branch.
"""
import argparse
import bisect
import collections
import datetime
import importlib.util
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, os.pardir, os.pardir))
OUT = os.path.join(ROOT, "docs", "dashboard", "pr-times.json")
FIRST = 435  # the first pull request whose sessions were timed this way
DAY = 86400
GAP = 300  # two lines further apart than this are not the session's own work
SLACK = 5  # seconds: a job that completed this long after the merge still counts, and a wait shorter is none
AGENTS = ("spec-auditor", "implementer", "track-reviewer")
COMMANDS = (("pre-push.py", re.compile(r"python[^\n|;&]*gates/pre-push\.py")),
            ("breaks and seen-red", re.compile(r"python[^\n|;&]*tooling/breaks/(?:break|seen-red)\.py")),
            ("agent cases", re.compile(r"python[^\n|;&]*agent-cases\.py")),
            ("related tests", re.compile(r"python[^\n|;&]*(?:unittest|test-parallel\.py|/test_\w+\.py)")))
CI, GREEN, NO_CI = "CI, open to green", "green to merged", "open to merged, no CI seen"
BETWEEN, WAITING, BRIEF = "between sessions", "waiting for the maintainer", "brief"
OTHER, OWN_WORK, NONE = "other command", "session's own work", "not accounted for"
# A moment goes to the first of these with a span over it: the order of a row's steps too.
ORDER = (CI, GREEN, NO_CI, *AGENTS, "other agent", "breaks and seen-red", "pre-push.py", "agent cases",
         "related tests", BETWEEN, WAITING, BRIEF, OTHER, OWN_WORK, NONE)
KEYS = ("number", "title", "kind", "lines", "pushes", "opened", "merged", "green", "ci", "rerun", "jobs",
        "sessions", "start", "total", "to_open", "steps", "own", "pre_push", "lost")
CI_KEYS = ("green", "ci", "rerun", "jobs", "pushes")
# pre-push.py's line of a check that ran, also as a Read printed it, with its line number.
CHECK = re.compile(r"^(?:\s*\d+\t)?(ok|FAIL) +(.+?) \[(\d+(?:\.\d+)?)s\]", re.M)
NOT_A_PROMPT = ("<task", "<system", "<command", "<local", "[Request")
BACKGROUND = ("running in background", "Async agent launched")
OWNING = ("gh pr create", "git commit", "git push")


def moment(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def stamp(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def kind(pr):
    """spec, close, light or code, from the head branch, the title and the body's Size of change: line."""
    head, title = pr.get("headRefName") or "", (pr.get("title") or "").lower()
    if head.startswith(("specs/", "plan/")) or re.match(r"day-\d+/spec-", head) or "spec change" in title:
        return "spec"
    if "close" in head:
        return "close"
    size = re.search(r"(?mi)^[ \t]*Size of change:.*$", pr.get("body") or "")
    if size and re.search(r"(?i)\blight\b", size.group(0)) and not re.search(r"(?i)not (?:a )?light", size.group(0)):
        return "light"
    return "code"


def ci(pr, runs, jobs_of_run):
    """The CI part of a row, from the head branch's runs: the jobs of the head commit, each name's first green."""
    opened, merged = moment(pr["createdAt"]), moment(pr["mergedAt"])
    # A branch name can be used twice: only the runs of this pull request's time count.
    mine = [r for r in runs if opened - 60 <= moment(r["createdAt"]) <= merged]
    counted = []
    for run in mine:
        if run["headSha"] != pr["headRefOid"]:
            continue
        for job in jobs_of_run(run["databaseId"]):
            if not (job.get("started_at") and job.get("completed_at")) or job.get("conclusion") in ("skipped", "cancelled"):
                continue
            if moment(job["completed_at"]) <= merged + SLACK:
                counted.append((moment(run["createdAt"]), job))
    # Editing the text starts the checks again on the same commit: CI stops at each name's first green.
    kept = {}
    for created, job in sorted(counted, key=lambda c: c[0]):
        first = kept.get(job["name"])
        if first is None or (first.get("conclusion") != "success" and job.get("conclusion") == "success"):
            kept[job["name"]] = job
    part = dict(green=None, ci=None, rerun=0, jobs={}, pushes=len({r["headSha"] for r in mine}))
    if not kept:
        return part
    green = max(moment(j["completed_at"]) for j in kept.values())
    last = max(moment(j["completed_at"]) for _, j in counted)
    part.update(green=stamp(green), ci=round(green - min(c for c, _ in counted)),
                rerun=round(last - green) if last - green > SLACK else 0,
                jobs={n: round(moment(j["completed_at"]) - moment(j["started_at"])) for n, j in sorted(kept.items())})
    return part


def result_text(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def step_of(name, given, command):
    """The step a tool call is timed under, or None for a tool that is not timed."""
    if name == "Agent":
        return given.get("subagent_type") if given.get("subagent_type") in AGENTS else "other agent"
    if name in ("Bash", "PowerShell"):
        return next((step for step, pattern in COMMANDS if pattern.search(command)), OTHER)
    return None


def take(entry, t, s, calls, results, notices):
    """One transcript line into the session s, its calls, their results and the background notices."""
    message = entry.get("message") if isinstance(entry.get("message"), dict) else {}
    content = message.get("content")
    notice = entry.get("content") if entry.get("type") == "queue-operation" else content
    if isinstance(notice, str) and "<task-notification>" in notice:
        for id in re.findall(r"<tool-use-id>([^<]+)</tool-use-id>", notice):
            notices.setdefault(id, t)
    if entry.get("type") == "user" and not entry.get("isMeta") and not entry.get("isCompactSummary"):
        said = result_text(content)
        if said.strip() and not said.lstrip().startswith(NOT_A_PROMPT):
            s["prompts"].append(t)
    for block in content if isinstance(content, list) else ():
        if not isinstance(block, dict):
            continue
        if block.get("type") == "tool_use":
            given = block.get("input") if isinstance(block.get("input"), dict) else {}
            command = str(given.get("command") or "")
            calls[block.get("id")] = (t, step_of(block.get("name"), given, command), command,
                                      bool(given.get("run_in_background")))
            if any(word in command for word in OWNING) and entry.get("gitBranch"):
                s["own"].add(entry["gitBranch"])
            s["own"].update(re.findall(r"git (?:switch -c|checkout -b) ([\w./-]+)", command))
            if "brief-check.py" in command and s["brief"] is None:
                s["brief"] = t
        elif block.get("type") == "tool_result":
            said = result_text(block.get("content"))
            s["checks"] += [(t, name.strip('"'), float(secs)) for _, name, secs in CHECK.findall(said)]
            call = calls.get(block.get("tool_use_id"))
            if call is not None:
                results.setdefault(block.get("tool_use_id"), (t, said))
                if "gh pr create" in call[2]:
                    s["prs"].update(int(n) for n in re.findall(r"/pull/(\d+)", said))


def read(path):
    """One main transcript: its moments, its calls' spans and what a row needs of it; None with no moment."""
    s = dict(events=[], spans=[], prs=set(), own=set(), prompts=[], brief=None, checks=[], lost=0)
    calls, results, notices = {}, {}, {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                entry = json.loads(line)
                t = moment(entry["timestamp"])
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
            s["events"].append(t)
            take(entry, t, s, calls, results, notices)
    if not s["events"]:
        return None
    for id, (t, step, _, background) in calls.items():
        if step is None:
            continue
        done = results.get(id)
        # A call sent to the background returns at once: it ends at its notice.
        if background or (done and any(word in done[1][:300] for word in BACKGROUND)):
            if id in notices:
                s["spans"].append((t, notices[id], step))
            else:
                s["lost"] += 1
        elif done:
            s["spans"].append((t, done[0], step))
    s["events"].sort()
    s["prompts"].sort()
    s["start"], s["end"] = s["events"][0], s["events"][-1]
    return s


def union(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        elif b > a:
            out.append([a, b])
    return out


def started(pr, mine, by_number):
    """The work's start: its sessions' first, or a pull request one of them made earlier, from its merge."""
    opened = moment(pr["createdAt"])
    start = min(s["start"] for s in mine)
    for s in mine:
        for n in s["prs"]:
            other = by_number.get(n)
            if n != pr["number"] and other and other.get("mergedAt") and moment(other["createdAt"]) < opened:
                start = max(start, min(moment(other["mergedAt"]), opened))
    return start


def spans_of(pr, mine, start, green):
    """{step: [(from, to)]}, every span cut to start..merge."""
    opened, merged = moment(pr["createdAt"]), moment(pr["mergedAt"])
    spans = collections.defaultdict(list)

    def add(step, a, b):
        a, b = max(a, start), min(b, merged)
        if b > a:
            spans[step].append((a, b))
    for s in mine:
        for a, b, step in s["spans"]:
            add(step, a, b)
        for q in s["prompts"]:
            i = bisect.bisect_left(s["events"], q - 0.5)
            if i and q - s["events"][i - 1] > SLACK:
                add(WAITING, s["events"][i - 1], q)
        agents = [a for a, _, step in s["spans"] if step in ("implementer", "track-reviewer")]
        if s["brief"] is not None and agents and s["brief"] <= min(agents) + SLACK:
            add(BRIEF, s["start"], min(agents))
        for a, b in zip(s["events"], s["events"][1:]):
            if b - a <= GAP:
                add(OWN_WORK, a, b)
    covered = union([(s["start"], s["end"]) for s in mine])
    for (_, end), (begin, _) in zip(covered, covered[1:]):
        add(BETWEEN, end, begin)
    if green is not None:
        add(CI, opened, green)
        add(GREEN, green, merged)
    else:
        add(NO_CI, opened, merged)
    return spans


def split(spans, start, end):
    """Every moment from start to end to the first step in ORDER with a span over it, by the midpoint of each
    piece between the spans' ends."""
    joined = {step: union(v) for step, v in spans.items()}
    cuts = sorted({start, end} | {t for v in joined.values() for ab in v for t in ab})
    firsts = {step: [a for a, _ in v] for step, v in joined.items()}
    totals = collections.defaultdict(float)
    for a, b in zip(cuts, cuts[1:]):
        mid = (a + b) / 2
        for step in ORDER[:-1]:
            i = bisect.bisect_right(firsts.get(step, []), mid) - 1
            if i >= 0 and joined[step][i][1] >= mid:
                break
        else:
            step = NONE
        totals[step] += b - a
    return {step: round(totals[step]) for step in ORDER if round(totals.get(step, 0))}


def local(pr, sessions, by_number, green, names):
    """The part of a row read from the transcripts: its sessions are the ones that made it, before it opened.
    Only a check pre-push.py names is kept: any output may hold a line that looks like one."""
    opened, merged = moment(pr["createdAt"]), moment(pr["mergedAt"])
    # One that only had the branch checked out (a question asked in the same folder) is not one of them.
    mine = [s for s in sessions if (pr["number"] in s["prs"] or pr["headRefName"] in s["own"]) and s["start"] < opened]
    if not mine:
        return dict(sessions=0, start=None, total=None, to_open=None, steps=None, own=None, pre_push={}, lost=0)
    start = started(pr, mine, by_number)
    spans = spans_of(pr, mine, start, green)
    # The last run of a check wins: it is the one on the code that was pushed.
    pre_push = {}
    # By moment alone: two runs in one result keep the order they were printed in.
    seen = [c for s in mine for c in s["checks"] if start <= c[0] <= merged and c[1] in names]
    for _, name, seconds in sorted(seen, key=lambda c: c[0]):
        pre_push[name] = seconds
    return dict(sessions=len(mine), start=stamp(start), total=round(merged - start), to_open=round(opened - start),
                steps=split(spans, start, merged),
                own={step: round(sum(b - a for a, b in union(v))) for step, v in sorted(spans.items())},
                pre_push=dict(sorted(pre_push.items())), lost=sum(s["lost"] for s in mine))


def count(prs, read_sessions, ci_of, kept, first, names):
    """The rows, by number: a kept row with sessions stands, and a pull request from `first` on is counted.
    names are pre-push.py's check names (check_names())."""
    by_number = {pr["number"]: pr for pr in prs}
    rows = {n: row for n, row in kept.items() if (row.get("sessions") or 0) >= 1 or n not in by_number or n < first}
    todo = [pr for n, pr in sorted(by_number.items()) if n >= first and n not in rows]
    sessions = read_sessions(min(moment(pr["createdAt"]) for pr in todo)) if todo else []
    for pr in todo:
        old = kept.get(pr["number"])
        part = {key: old.get(key) for key in CI_KEYS} if old else ci_of(pr)
        green = moment(part["green"]) if part["green"] else None
        fields = dict(number=pr["number"], title=pr["title"], kind=kind(pr), lines=pr["additions"] + pr["deletions"],
                      opened=stamp(moment(pr["createdAt"])), merged=stamp(moment(pr["mergedAt"])), **part,
                      **local(pr, sessions, by_number, green, names))
        rows[pr["number"]] = {key: fields[key] for key in KEYS}
    return [rows[n] for n in sorted(rows)]


def gh(repo, *args):
    done = subprocess.run(["gh", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(done.stdout)


def merged(repo):
    return gh(repo, "pr", "list", "--state", "merged", "--limit", "50", "--json",
              "number,title,body,headRefName,headRefOid,createdAt,mergedAt,additions,deletions")


def runs_of(repo, branch):
    return gh(repo, "run", "list", "--branch", branch, "--event", "pull_request", "--limit", "200", "--json",
              "databaseId,headSha,createdAt")


def jobs_of(repo, run_id):
    return gh(repo, "api", f"repos/{{owner}}/{{repo}}/actions/runs/{run_id}/jobs?per_page=100")["jobs"]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def token_usage():
    """tooling/token-usage.py, whose transcripts() and agent() find the main sessions' transcripts."""
    return load("token_usage", os.path.join(HERE, os.pardir, "token-usage.py"))


def check_names():
    """The names of pre-push.py's checks, without their quotes, as its own test reads them."""
    module = load("pre_push", os.path.join(HERE, os.pardir, "gates", "pre-push.py"))
    given = argparse.Namespace(body=None, title=None, skip_tests=True)
    return {name.strip('"') for name, _ in module.checks(given, "HEAD", "", [])}


def readable(reader, path, since):
    """A main transcript last written no earlier than two days before since; one that cannot be read is skipped."""
    try:
        return reader.agent(path) == "main" and os.path.getmtime(path) >= since - 2 * DAY
    except OSError:
        return False


def read_or_skip(path):
    try:
        return read(path)
    except OSError:
        return None


def write(out, rows):
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("[\n" + ",\n".join(json.dumps(row, separators=(",", ":"), ensure_ascii=False) for row in rows) + "\n]\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--transcripts", default=os.path.join(os.path.expanduser("~"), ".claude", "projects"))
    ap.add_argument("--repo", default=ROOT)
    ap.add_argument("--first", type=int, default=FIRST)
    a = ap.parse_args(argv)
    kept = {}
    if os.path.exists(a.out):
        with open(a.out, encoding="utf-8") as f:
            kept = {row["number"]: row for row in json.load(f)}
    reader = token_usage()

    def read_sessions(since):
        # Every main transcript here is over a thousand files: only those written since two days before.
        paths = [p for p in reader.transcripts(a.transcripts, a.repo) if readable(reader, p, since)]
        return [s for s in map(read_or_skip, paths) if s is not None]

    def ci_of(pr):
        return ci(pr, runs_of(a.repo, pr["headRefName"]), lambda run_id: jobs_of(a.repo, run_id))
    try:
        prs = [pr for pr in merged(a.repo) if pr.get("mergedAt")]
        rows = count(prs, read_sessions, ci_of, kept, a.first, check_names())
    except (subprocess.CalledProcessError, OSError, json.JSONDecodeError) as e:
        why = (getattr(e, "stderr", None) or str(e)).strip()
        print(f"pr-times.py: a gh call failed: {why}", file=sys.stderr)
        return 1
    if rows:
        write(a.out, rows)
    print(f"{a.out}: {len(rows)} pull requests timed, {sum(row['number'] not in kept for row in rows)} new")
    return 0


if __name__ == "__main__":
    sys.exit(main())
