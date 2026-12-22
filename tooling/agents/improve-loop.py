"""A proposed brief for one agent with known cases, measured before it reaches a pull request.

    python tooling/agents/improve-loop.py defect-rater            # 3 runs per count
    python tooling/agents/improve-loop.py reviewer --runs 1

The brief-improver agent (.claude/agents/brief-improver.md) reads the agent's brief, its cases and
the misses of its last count, and returns a draft and up to 3 passages it would delete. It never
measures its draft: this script does, with tooling/agents/agent-cases.py. "Before" is the recorded count
when it was recorded on today's brief, else a count of today's brief; "after" is the draft's
count; each deletion is the draft with that passage removed, counted alone, and is proposed only
when no axis falls below the draft's. Deletions are not counted together.

Cases marked `"held": true` in the cases file are held out (#374 I4): a draft scored only on the
cases its writer read cannot tell a gain from fitting them. The improver then works in a checkout
of HEAD under the run's folder that has the held cases' entries, their files and `recorded` taken
out, and the other agents' case files (one fault can be a case of two agents), with the brief as it is on disk and the misses of the seen cases only; it gets its own
settings, not the checkout's. Every count is then two, the seen cases and the held-out ones,
reported apart; the recorded count, which is of all the cases, is not used as "before"; the held
count of today's brief runs after the improver replied, so none of this run's replies on a held
case is there to read; and a deletion is proposed only when
neither part falls. It hides which cases there are and their answers, not the pull requests and
specs a case is made from, nor an earlier count's replies under .claude/state/, by full path.

Everything goes to .claude/state/improve-loop/<agent>/: draft.md, proposed.md (the draft less the
proposed deletions), report.md (counts, deletions, the diff) and each count's replies. A rerun
first copies the last run's draft.md, proposed.md, report.md and reply.txt to
.claude/state/improve-loop/<agent>.kept/<its time>/, then clears the folder. Nothing in
the repository changes and nothing is recorded: the maintainer reads report.md, and an approved
draft goes in a `tooling/brief-<agent>` pull request, whose count is run and recorded there.
Exit 1 when the draft cannot be read from the reply or a count reads no run. Costs: up to 5
counts of every case, each `--runs` times.
"""

import argparse
import difflib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
spec = importlib.util.spec_from_file_location("agent_cases", os.path.join(HERE, "agent-cases.py"))
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)

KEPT = ("draft.md", "proposed.md", "report.md", "reply.txt")
DRAFT = re.compile(r"^DRAFT\n(.*?\n)END DRAFT$", re.M | re.S)
PROMPT = (
    "Draft a better brief for the {agent}. Its brief is {brief}; its known cases are in {file}"
    "{folder}. {misses}\nReply as your brief says; change nothing.\n"
)


def parse(reply):
    """(draft, deletions) from the brief-improver's reply; draft None when there is none."""
    reply = reply.replace("\r\n", "\n")
    m = DRAFT.search(reply)
    if not m:
        return None, []
    rest = reply[reply.find("DELETIONS:", m.end()) :]
    try:
        got = json.loads(rest[rest.find("[") : rest.rfind("]") + 1])
    except ValueError:
        got = []
    ok = [d for d in got if isinstance(d, dict) and isinstance(d.get("passage"), str)]
    return m.group(1), ok[:3]


def keep_last(out):
    """Copy the last run's KEPT files to <out>.kept/<its time>/ before the folder is cleared, so a
    rerun never deletes the only copy of a draft (#374 D9). The rest goes: each count's folder
    (clones, replies, before/count.txt) and the deletion-N.md drafts, which are the draft less a
    passage report.md names. The folder is named for the newest file's time. Returns it, or None
    when the last run left none of the KEPT files."""
    found = [n for n in KEPT if os.path.isfile(os.path.join(out, n))]
    if not found:
        return None
    when = max(os.path.getmtime(os.path.join(out, n)) for n in found)
    base = os.path.join(out + ".kept", time.strftime("%Y-%m-%d-%H%M%S", time.localtime(when)))
    dest, n = base, 1
    while os.path.exists(dest):
        dest, n = f"{base}-{n}", n + 1
    os.makedirs(dest)
    for name in found:
        shutil.copy2(os.path.join(out, name), dest)
    return dest


def fell(worst, than):
    # A review count's per-case record is lists, not a count: only the axes are compared.
    skip = ("runs", "cases")
    return [f"{a} {worst[a]} < {than[a]}" for a in than if a not in skip and worst[a] < than[a]]


def hidden(repo, data, agent, brief, out):
    """A checkout of HEAD at `out` with the held cases gone, for the brief-improver to read (#374
    I4): its cases file keeps the other cases and loses `recorded` (whose per-case list names every
    case), the held cases' files in the agent's folder are deleted, as are the other agents' cases (one
    fault can be a case of two agents), the brief is the one on disk,
    and no remote names this repository. Hides what a case is and its answer, not the commits or
    specs a case is made from: every merged pull request and Day stays readable."""
    cases.git(repo, "clone", "--quiet", "--no-checkout", repo, out)
    cases.git(out, "-c", "advice.detachedHead=false", "checkout", "--quiet", "--detach", "HEAD")
    cases.git(out, "remote", "remove", "origin")
    rel = os.path.join("specs", "agent-cases", agent)
    for case in data["cases"]:
        if case.get("held") and case.get("file", "").startswith(rel.replace(os.sep, "/") + "/"):
            path = os.path.join(out, case["file"])
            if os.path.exists(path):  # not there when the case is not committed yet
                os.remove(path)
    folder = os.path.dirname(os.path.join(out, rel))
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if name not in (agent, agent + ".json"):
            shutil.rmtree(path, onerror=cases._writable) if os.path.isdir(path) else os.remove(path)
    seen = {k: v for k, v in data.items() if k != "recorded"}
    seen["cases"] = [c for c in data["cases"] if not c.get("held")]
    with open(os.path.join(out, rel + ".json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(seen, indent=2, ensure_ascii=False) + "\n")
    shutil.copyfile(brief, os.path.join(out, os.path.relpath(brief, repo)))
    return out


def main(argv, repo=ROOT, drafter=None, runner=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("agent")
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args(argv)
    agent, runs = args.agent, args.runs
    with open(os.path.join(repo, "specs", "agent-cases", agent + ".json"), encoding="utf-8") as f:
        data = json.load(f)
    brief = os.path.join(repo, data.get("brief", f".claude/agents/{agent}.md"))
    out = os.path.join(repo, ".claude", "state", "improve-loop", agent)
    if os.path.isdir(out):
        kept = keep_last(out)
        if kept:
            print(f"the last run's draft and report kept in {kept}")
        shutil.rmtree(out, onerror=cases._writable)
    os.makedirs(out)
    held = any(c.get("held") for c in data["cases"])
    parts = (False, True) if held else (None,)
    words = {False: "seen", True: "held out"}

    def counted(name, text, only):
        """(lines, worst) of one count, of the cases `only` picks (all when None)."""
        path = None
        if text is not None:
            path = os.path.join(out, name + ".md")
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        where = os.path.join(out, name, words[only]) if held else os.path.join(out, name)
        kw = {"held": only} if held else {}
        head, lines, worst = cases.count(agent, runs, path, where, repo, runner, **kw)
        return [head, *lines], worst, os.path.join(where, "count.txt")

    sha = cases.git(repo, "hash-object", brief).strip()[:7]
    recorded = data.get("recorded") or {}
    last = os.path.join(repo, ".claude", "state", "agent-cases", agent, "count.txt")
    if recorded.get("brief") == sha and not held:
        was = ", ".join(
            f"{a} {v}" for a, v in recorded.items() if a not in ("brief", "runs", "cases")
        )
        before = [f"recorded on today's brief {sha}: {was} ({recorded.get('runs')} runs)"]
        try:
            with open(last, encoding="utf-8") as f:
                last = last if f.readline().strip().endswith(sha) else None
        except OSError:
            last = None
    else:
        # With cases held out, the held count of today's brief runs after the draft is written,
        # so none of this run's replies on a held case is on disk while the improver reads.
        before, worst, last = counted("before", None, parts[0])
        if worst is None:
            print("\n".join(before))
            return 1
    if held:
        where = hidden(repo, data, agent, brief, os.path.join(out, "improver"))
        if last:
            shutil.copyfile(last, os.path.join(where, "misses.txt"))
            last = os.path.join(where, "misses.txt")
        cwd, base = where, where
        brief_at = os.path.join(where, os.path.relpath(brief, repo))
        if drafter is None:
            # Its own settings, not the checkout's: their session hooks would push counts.
            agents = cases.track_agents(repo, out, "brief-improver")
            drafter = ["claude", "-p", "--setting-sources", "user", "--agents", agents]
            drafter += ["--agent", "brief-improver"]
    else:
        cwd, base, brief_at = repo, repo, brief
    misses = (
        f"The last count of this brief is {last}."
        if last
        else "No count of this brief was kept: work from the cases' known answers."
    )
    folder = os.path.join(base, "specs", "agent-cases", agent)
    prompt = PROMPT.format(
        agent=agent,
        brief=brief_at,
        file=folder + ".json",
        folder=f" and {folder}/" if os.path.isdir(folder) else "",
        misses=misses,
    )
    drafter = drafter or ["claude", "-p", "--agent", "brief-improver"]
    reply = subprocess.run(
        [shutil.which(drafter[0]) or drafter[0], *drafter[1:]],
        input=prompt.encode("utf-8"),
        capture_output=True,
        cwd=cwd,
        timeout=1800,
        check=False,
    ).stdout.decode("utf-8", "replace")
    with open(os.path.join(out, "reply.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(reply)
    if held:
        more, worst, _ = counted("before", None, True)
        before += [*more]
        if worst is None:
            print("\n".join(before))
            return 1
    draft, deletions = parse(reply)
    if draft is None:
        print(f"no draft between DRAFT and END DRAFT in {os.path.join(out, 'reply.txt')}")
        return 1

    def measure(name, text):
        """(lines, worst per part) of the text on each part of the cases; None when a part read
        no run."""
        lines, worst = [], []
        for only in parts:
            got, w, _ = counted(name, text, only)
            lines += got
            worst.append(w)
        return lines, (None if None in worst else worst)

    lines, after = measure("draft", draft)
    if after is None:
        print("\n".join(lines))
        return 1
    title = "## Before" + (": seen cases, then the held-out ones" if held else "")
    report = ["# Improve loop: " + agent, "", title, "", *before, "", "## After, the draft"]
    report += ["", *lines, "", "## Deletions", ""]
    proposed = draft
    for n, d in enumerate(deletions, 1):
        where = f"{n}. {d['passage'].strip().splitlines()[0][:80]!r} ({d.get('why', '')})"
        if draft.count(d["passage"]) != 1:
            report.append(f"{where}: not counted, not exactly once in the draft")
            continue
        _, worst = measure(f"deletion-{n}", draft.replace(d["passage"], "", 1))
        if worst is None:
            lower = ["no run counted"]
        else:
            lower = [
                (f"{words[only]} " if held else "") + fall
                for only, w, a in zip(parts, worst, after)
                for fall in fell(w, a)
            ]
        report.append(f"{where}: " + ("not proposed, " + ", ".join(lower) if lower else "proposed"))
        if not lower:
            proposed = proposed.replace(d["passage"], "", 1)
    if not deletions:
        report.append("none named")
    with open(os.path.join(out, "proposed.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(proposed)
    with open(brief, encoding="utf-8") as f:
        diff = difflib.unified_diff(
            f.read().splitlines(), proposed.splitlines(), "brief", "proposed", lineterm=""
        )
    report += ["", "## Diff, the brief to proposed.md", "", "```diff", *diff, "```", ""]
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(report))
    print("\n".join([*before, *lines]))
    print(f"report: {os.path.join(out, 'report.md')}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
