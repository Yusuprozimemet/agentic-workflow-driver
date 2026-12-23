"""Is a copied kit set up? One line per item, from GitHub's settings and the files.

    python tooling/start/setup-check.py [--repo owner/name]    # default: the repository gh sees here
    python tooling/start/setup-check.py --kit                  # the kit itself: its placeholders stay

The items are the README's "Starting a project from it": on `main`, no one allowed to bypass
the rules (no review is asked for: one maintainer cannot approve their own pull request), and each check in REQUIRED required by name (classic
branch protection or a ruleset, either counts), and one more required check, the project's own tests; the repository variable
TRACK_RED_RUNNER set to a runner track-red.py knows, or a command holding `{test}`; GitHub Pages built by GitHub Actions; and no
`<!-- PROJECT` placeholder left in a tracked Markdown file outside kit/ (in backticks, a placeholder
is named, not left). The `PROJECT:` comments in code are notes that stay, and are not counted.
The kit's own repository keeps every placeholder on purpose, for the copy to fill: `--kit` reads
the other items as for a copy and reports the placeholders as kept, one `ok` line, so that the
kit's exit code says what its settings lack, not that it is a kit.

Each line starts `ok` or `FAIL`. A setting gh cannot read (not logged in, no admin rights: the
branch protection and variable reads need them) is a FAIL that says so: a check that could not
look is not a pass. Exits 1 if any line failed. It reads only: it never changes a setting.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# The kit's checks a copy requires on `main`, by job name (docs/kit.md). driver/github.py's
# KIT_CHECKS holds the same (C15.5).
REQUIRED = (
    "Description uses the template",
    "Diff stays reviewable",
    "Branch, title, commits and Jira keys agree",
    "Frozen files stay unedited",
    "Dashboard metric tests gate",
    "Criteria keep their wording",
    "A closed day's evidence replays",
    "Track tests seen red",
    "A track's breaks replay",
)
# This repository's own required checks, which a copy of the kit leaves out (G1 of #374): checked
# only when the repository read is this checkout's origin, so a copy read with --repo is not held to them.
OWN = (
    "Plan links quote the plan's words",
    "A changed brief shows its case count",
    "Replaces: lines name real earlier criteria",
    "Style check",
    "Links in the Markdown touched",
    "Code size stays within limits",
)
CHECKED = REQUIRED + OWN
# Kit checks that are not required, so not the project's tests either.
OPTIONAL = ("Every service is wired into compose and Prometheus",)
RUNNERS = ("unittest", "pytest", "maven", "npm")  # track-red.py's RUNNERS
TEMPLATE = "{test}"  # track-red.py's TEMPLATE: a value holding it is the project's own command
SUPPORTED = f"{', '.join(RUNNERS)}, or a command holding {TEMPLATE}"
PLACEHOLDER = "<!-- PROJECT"
CODE_SPAN = re.compile(r"`[^`]*`")
HTTP_STATUS = re.compile(r"\(HTTP (\d{3})\)")


def gh_api(path):
    """(status, parsed body) of `gh api <path>`; status 0 when gh could not be run."""
    try:
        run = subprocess.run(["gh", "api", path], capture_output=True, text=True, encoding="utf-8")
    except FileNotFoundError:
        return 0, "gh is not installed"
    if run.returncode == 0:
        return 200, json.loads(run.stdout or "null")
    status = HTTP_STATUS.search(run.stderr)
    return (int(status.group(1)) if status else 0), run.stderr.strip().splitlines()[-1:] or ["no output"]


def unreadable(what, status, body):
    reason = {401: "gh is not logged in", 403: "no permission (needs admin)"}.get(status)
    if reason is None:
        reason = f"HTTP {status}" if status else (body if isinstance(body, str) else " ".join(body))
    return [("FAIL", f"{what}: cannot read: {reason}")]


def bypass_line(repo, gh, classic, rules):
    """One line: no one may bypass the rules on `main`. Classic enforce_admins says so; so does a
    ruleset whose bypass_actors is empty. The rulesets are read only when classic protection does
    not say so already."""
    ok = ("ok", "main: no one may bypass the rules")
    if (classic.get("enforce_admins") or {}).get("enabled"):
        return ok
    unreadable_lines, hidden_lines = [], []
    for rule in rules or []:
        ruleset_id = rule.get("ruleset_id")
        if rule.get("type") != "pull_request" or ruleset_id is None:
            continue
        status, body = gh(f"repos/{repo}/rulesets/{ruleset_id}")
        if status != 200:
            unreadable_lines.append(unreadable(f"main's ruleset {ruleset_id}", status, body)[0])
        elif "bypass_actors" not in body:
            hidden_lines.append(("FAIL", f"main's ruleset {ruleset_id}: cannot read: bypass_actors not shown (needs admin)"))
        elif not body["bypass_actors"]:
            return ok
    if unreadable_lines:
        return unreadable_lines[0]
    if hidden_lines:
        return hidden_lines[0]
    return ("FAIL", 'main: administrators may bypass the rules; turn on "Do not allow bypassing the above settings"')


def protection_lines(repo, gh, own=OWN):
    """No bypass and the required checks on `main`, from both kinds of rule. No review is asked
    for: one maintainer cannot approve their own pull request, so the required checks and the
    auditors are the merge gate (CLAUDE.md)."""
    what = "branch protection on main"
    status, classic = gh(f"repos/{repo}/branches/main/protection")
    if status == 404:  # "Branch not protected": rulesets may still protect it
        classic = {}
    elif status != 200:
        return unreadable(what, status, classic)
    status, rules = gh(f"repos/{repo}/rules/branches/main")
    if status != 200:
        return unreadable(what + " (rulesets)", status, rules)
    checks = (classic.get("required_status_checks") or {})
    required = set(checks.get("contexts") or []) | {c["context"] for c in checks.get("checks") or []}
    for rule in rules or []:
        if rule.get("type") == "required_status_checks":
            required |= {c["context"] for c in rule["parameters"]["required_status_checks"]}
    lines = [bypass_line(repo, gh, classic, rules)]
    for name in REQUIRED + own:
        lines.append(("ok", f'main requires "{name}"') if name in required
                     else ("FAIL", f'main requires "{name}": not required'))
    others = sorted(required - set(REQUIRED) - set(OPTIONAL))
    others = [o for o in others if o not in own]
    lines.append(("ok", "main requires the project's tests: " + ", ".join(f'"{o}"' for o in others)) if others
                 else ("FAIL", "main requires the project's tests: no required check beyond the kit's"))
    return lines


def runner_line(repo, gh):
    what = "TRACK_RED_RUNNER"
    status, body = gh(f"repos/{repo}/actions/variables/{what}")
    if status == 404:  # an organization variable shared with the repository counts too
        status, shared = gh(f"repos/{repo}/actions/organization-variables")
        found = [v for v in (shared or {}).get("variables", []) if v["name"] == what] if status == 200 else []
        if not found:
            return [("FAIL", f"{what}: not set; set it to one of {SUPPORTED}")]
        body, status = found[0], 200
    if status != 200:
        return unreadable(what, status, body)
    value = body.get("value", "")
    if value not in RUNNERS and TEMPLATE not in value:
        return [("FAIL", f"{what}: `{value}` is not one of {SUPPORTED}")]
    return [("ok", f"{what}: `{value}`")]


def pages_line(repo, gh):
    status, body = gh(f"repos/{repo}/pages")
    if status == 404:
        return [("FAIL", 'GitHub Pages: not enabled; enable it with source "GitHub Actions"')]
    if status != 200:
        return unreadable("GitHub Pages", status, body)
    if body.get("build_type") != "workflow":
        return [("FAIL", f'GitHub Pages: built from a branch ({body.get("build_type")}); set source "GitHub Actions"')]
    return [("ok", f"GitHub Pages: built by GitHub Actions, {body.get('html_url')}")]


def tracked_markdown(root=ROOT):
    out = subprocess.run(["git", "ls-files", "-z", "--", "*.md"], cwd=root, capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p and not p.startswith("kit/")]


def placeholder_lines(root=ROOT, files=None, kit=False):
    """One FAIL per file with a placeholder left, naming its lines; one ok when none is. With kit,
    one ok that counts the files keeping theirs."""
    lines = []
    for name in files if files is not None else tracked_markdown(root):
        text = (Path(root) / name).read_text(encoding="utf-8", errors="replace")
        hits = [n for n, line in enumerate(text.splitlines(), 1) if PLACEHOLDER in CODE_SPAN.sub("", line)]
        if hits:
            lines.append(("FAIL", f"{PLACEHOLDER} left in {name}, line{'s' if len(hits) > 1 else ''} "
                          + ", ".join(map(str, hits))))
    if kit:
        return [("ok", f"--kit: {len(lines)} Markdown files keep their {PLACEHOLDER} placeholders, as the kit's should")]
    return lines or [("ok", f"no {PLACEHOLDER} placeholder left in the Markdown files")]


def report(repo, gh=gh_api, root=ROOT, files=None, kit=False, own=OWN):
    return (protection_lines(repo, gh, own) + runner_line(repo, gh) + pages_line(repo, gh)
            + placeholder_lines(root, files, kit))


def repo_of(url):
    """owner/name of a GitHub remote URL (https or ssh, with or without .git); None for another host."""
    found = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?/?$", url.strip())
    return found.group(1) if found else None


def origin_repo():
    """owner/name of this checkout's origin on GitHub, from git alone; None when there is none."""
    run = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, text=True)
    return repo_of(run.stdout) if run.returncode == 0 else None


def current_repo():
    run = subprocess.run(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"],
                         cwd=ROOT, capture_output=True, text=True)
    return run.stdout.strip() if run.returncode == 0 else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", help="owner/name; default: the repository gh sees here")
    parser.add_argument("--kit", action="store_true", help="the kit itself: its placeholders stay")
    args = parser.parse_args(argv)
    repo = args.repo or current_repo()
    if not repo:
        print("setup-check.py: no repository: pass --repo owner/name, or log gh in", file=sys.stderr)
        return 2
    own = OWN if repo.lower() == (origin_repo() or "").lower() else ()
    lines = report(repo, gh_api, kit=args.kit, own=own)
    for state, text in lines:
        print(f"{state:<4} {text}")
    failed = sum(state == "FAIL" for state, _ in lines)
    print(f"{failed} of {len(lines)} items need setup" if failed else f"all {len(lines)} items set up")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
