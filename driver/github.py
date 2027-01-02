"""The driver reads the project's GitHub state through the gh CLI: the evidence run on
`origin/main`'s head, the open pull requests of a step (H01.5; Phase 1 audit, finding 8), and the
checks and state of a pull request. `protection` reads what main requires of a pull request and its
checks, and `merge` merges one pull request on the head it names. Each read is one gh call, and a
call that fails is a reason to park, never a guess. Plain stdlib."""

import json
import os
import re
import shutil
import subprocess

from driver import boxgit
from driver.decide import _is_branch_of
from driver.steps import classify

# The checks a copy of the kit requires on main, by job name (plan.md, Levels).
KIT_CHECKS = (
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
# A check's link to its GitHub Actions job, and how much of a failed job's log a prompt gets.
_ACTIONS_JOB = re.compile(r"/actions/runs/\d+/job/(\d+)")
# gh's stderr for a pull request with no checks, or none required: exit 1, nothing on stdout.
_NO_CHECKS = re.compile(r"^no (required )?checks reported on the '.*' branch")
_LOG_LINES = 40
_LOG_CHARS = 6000


def _gh(project, gh, args, want=list, stderr=False):
    # Returns (exit code, parsed output or None). A program that cannot be started exits 127, the
    # shell's code for a missing program, so the caller reports it the same way as a failed run.
    # want=str returns the output as it is: a job's log is text, not JSON. stderr=True adds the
    # process's stderr text as a third value, "" when the program could not be started. Boxed, gh
    # runs from the driver's own folder with GH_REPO, never in the checkout (C21.5).
    program = shutil.which(gh) or gh
    place = boxgit.gh_place(project)
    if place is None:
        # Boxed, an origin that names no repository: no gh runs, read as a gh that cannot start.
        return (127, None, "") if stderr else (127, None)
    where, extra = place
    try:
        result = subprocess.run(
            [program, *args],
            cwd=where,
            env={**os.environ, "GH_PROMPT_DISABLED": "1", **extra},
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError:
        return (127, None, "") if stderr else (127, None)
    if want is str:
        parsed = result.stdout
    else:
        try:
            parsed = json.loads(result.stdout)
        except ValueError:
            parsed = None
        else:
            parsed = parsed if isinstance(parsed, want) else None
    if stderr:
        return result.returncode, parsed, result.stderr
    return result.returncode, parsed


def evidence_line(project, gh, sha):
    # The newest evidence run for the commit: the kit's evidence.yml runs on every push to main.
    # gh matches no abbreviated sha, so the caller passes all 40 characters.
    code, runs = _gh(
        project,
        gh,
        [
            "run",
            "list",
            "--workflow",
            "evidence.yml",
            "--commit",
            sha,
            "--limit",
            "1",
            "--json",
            "status,conclusion",
        ],
    )
    if code != 0 or runs is None:
        return f"cannot read the project: gh run list exited {code}"
    if not runs:
        return f"park: no evidence run on `{sha[:7]}` yet"
    status = runs[0].get("status")
    if status != "completed":
        return f"park: the evidence run on `{sha[:7]}` has not finished (`{status}`)"
    conclusion = runs[0].get("conclusion")
    if conclusion != "success":
        return f"park: the evidence run on `{sha[:7]}` ended `{conclusion}`"
    return None


def step_prs(project, gh, step, since=None):
    # The pull requests of the step's own branches, by the same rule the driver uses to find them in
    # decide(): the open ones, and when none is the step's and `since` is given, the ones merged at
    # or after it, as a session that ends after its pull request merged leaves it. Only the author's
    # pull requests are read: another person's branch is not the driver's to resume.
    classified = classify(step)
    reads = (("open", "number,headRefName,url"), ("merged", "number,headRefName,url,mergedAt"))
    for state, fields in reads:
        code, prs = _gh(
            project,
            gh,
            [
                "pr",
                "list",
                "--state",
                state,
                "--author",
                "@me",
                "--limit",
                "100",
                "--json",
                fields,
            ],
        )
        if code != 0 or prs is None:
            return [], f"cannot read the project: gh pr list exited {code}"
        mine = [pr for pr in prs if _is_branch_of(classified, pr["headRefName"])]
        if state == "merged":
            # Both are UTC to the second, as runlog.STAMP writes them, so they compare as text.
            mine = [pr for pr in mine if (pr.get("mergedAt") or "") >= since]
        if mine or since is None:
            break
    return sorted(mine, key=lambda pr: pr["number"]), None


def created(project, gh, number):
    # (branch, when it was created) of an open pull request of this gh login, or None when gh fails or
    # lists no such one. The time is UTC to the second, as runlog.STAMP writes it.
    fields = "number,headRefName,createdAt"
    listed = [
        "pr",
        "list",
        "--state",
        "open",
        "--author",
        "@me",
        "--limit",
        "100",
        "--json",
        fields,
    ]
    code, prs = _gh(project, gh, listed)
    for pr in prs or [] if code == 0 else []:
        if pr["number"] == number:
            return pr["headRefName"], pr.get("createdAt") or ""
    return None


def mine(project, gh):
    # The numbers of the open pull requests this gh login opened: the kit lists the repository
    # owner's, which are not @me's when the login is another account.
    code, prs = _gh(
        project,
        gh,
        ["pr", "list", "--state", "open", "--author", "@me", "--limit", "100", "--json", "number"],
    )
    if code != 0 or prs is None:
        return set(), f"cannot read the project: gh pr list exited {code}"
    return {pr["number"] for pr in prs}, None


def checks(project, gh, number):
    # gh exits 8 while checks are pending, so the state is read from the JSON, not treated as a
    # failed call. gh exits 1 with a "no checks" line on stderr when a pull request has no checks,
    # or none required: that is "none", not a failed read.
    code, rows, err = _gh(
        project,
        gh,
        ["pr", "checks", str(number), "--required", "--json", "name,bucket,link"],
        stderr=True,
    )
    if code == 1 and _NO_CHECKS.match(err):
        return "none", [], None
    if code not in (0, 8) or rows is None:
        return None, [], f"gh pr checks exited {code}"
    # Each failed check keeps its link: failed_lines() needs it to find the job's log.
    failed = [
        {"name": row["name"], "link": row.get("link", "")}
        for row in rows
        if row.get("bucket") in ("fail", "cancel")
    ]
    # Red beats pending: a check that failed is final whatever the others are still doing.
    if failed:
        return "red", failed, None
    if any(row.get("bucket") == "pending" for row in rows):
        return "pending", [], None
    if not rows:
        return "none", [], None
    return "green", [], None


def failed_lines(project, gh, links):
    # The end of each failed job's log, so the session sees why a check went red. A link that is
    # not a job, or a log that cannot be read, is named by its link instead: that tells the session
    # less, and is never taken for a fact about the project.
    lines = []
    for entry in links:
        name, link = entry["name"], entry["link"]
        match = _ACTIONS_JOB.search(link)
        if match:
            code, log = _gh(
                project,
                gh,
                ["run", "view", "--job", match.group(1), "--log-failed"],
                want=str,
            )
            if code == 0 and log is not None:
                lines.extend(log.splitlines()[-_LOG_LINES:])
                continue
        lines.append(f"{name} {link}".strip())
    return "\n".join(lines)[-_LOG_CHARS:]


def pr_state(project, gh, number):
    # The body is read only for an `Oversized:` line and never goes into a prompt.
    code, view = _gh(
        project,
        gh,
        ["pr", "view", str(number), "--json", "state,mergeCommit,files,body,headRefOid"],
        want=dict,
    )
    if code != 0 or view is None:
        return None, None, [], "", f"gh pr view exited {code}", None
    merge = view.get("mergeCommit") or {}
    return (
        view.get("state"),
        merge.get("oid"),
        [f["path"] for f in view.get("files") or []],
        view.get("body") or "",
        None,
        view.get("headRefOid") or None,
    )


# The most files GitHub lists for one pull request: a list this long may not hold them all.
FILES_MOST = 3000


def _file_row(row):
    # A row of the files list: an object with a string filename, and a string previous_filename when it has one.
    if not isinstance(row, dict) or not isinstance(row.get("filename"), str):
        return False
    return "previous_filename" not in row or isinstance(row["previous_filename"], str)


def pr_files(project, gh, number):
    # Every file of the pull request, 100 to a request, and a rename's old path after its new one, for
    # the path check (N48). Returns (paths, reason, capped): reason says why the list could not be
    # read; capped is True when it has FILES_MOST rows or more.
    code, rows = _gh(
        project,
        gh,
        ["api", f"repos/{{owner}}/{{repo}}/pulls/{number}/files?per_page=100", "--paginate"],
    )
    if code != 0:
        return [], f"gh api pulls/{number}/files exited {code}", False
    if rows is None or not all(_file_row(row) for row in rows):
        return [], f"gh api pulls/{number}/files gave no list of files", False
    paths = []
    for row in rows:
        paths.append(row["filename"])
        if "previous_filename" in row:
            paths.append(row["previous_filename"])
    return paths, None, len(rows) >= FILES_MOST


def protection(project, gh, waived=()):
    # Returns None when main requires a pull request and its checks from a source with no
    # bypass, and the reason otherwise. A bypass lets an actor merge past the rule, so a source
    # that allows one does not count. The sources are main's classic protection and each ruleset
    # a rule names. Names count only from a source with no bypass; the kit's checks not required
    # and not waived are the last reason.
    code, classic, err = _gh(
        project,
        gh,
        ["api", "repos/{owner}/{repo}/branches/main/protection"],
        want=dict,
        stderr=True,
    )
    if code == 1 and "(HTTP 404)" in err:
        # Not protected classically: a source that requires nothing, not a failed read.
        classic = {}
    elif code != 0 or classic is None:
        return f"gh api exited {code}"
    code, rules = _gh(project, gh, ["api", "repos/{owner}/{repo}/rules/branches/main"], want=list)
    if code != 0 or rules is None:
        return f"gh api exited {code}"
    # A ruleset named by two rules is read once.
    ids = []
    for rule in rules:
        named = rule.get("type") in ("pull_request", "required_status_checks")
        if named and rule.get("ruleset_id") not in ids:
            ids.append(rule.get("ruleset_id"))
    status = classic.get("required_status_checks") or {}
    classic_names = set(status.get("contexts") or [])
    classic_names |= {check.get("context") for check in status.get("checks") or []}
    sources = [
        {
            "id": None,
            "pr": classic.get("required_pull_request_reviews") is not None,
            "checks": bool(status.get("contexts") or status.get("checks")),
            "state": "free" if (classic.get("enforce_admins") or {}).get("enabled") else "bypass",
            "names": classic_names,
        }
    ]
    for ruleset_id in ids:
        code, body = _gh(
            project,
            gh,
            ["api", f"repos/{{owner}}/{{repo}}/rulesets/{ruleset_id}"],
            want=dict,
        )
        if code != 0 or body is None:
            return f"gh api exited {code}"
        # A body without bypass_actors is one the token cannot read the bypass list of: hidden.
        if "bypass_actors" not in body:
            state = "hidden"
        elif body["bypass_actors"] == []:
            state = "free"
        else:
            state = "bypass"
        types = [rule.get("type") for rule in rules if rule.get("ruleset_id") == ruleset_id]
        names = {
            check.get("context")
            for rule in rules
            if rule.get("ruleset_id") == ruleset_id and rule.get("type") == "required_status_checks"
            for check in (rule.get("parameters") or {}).get("required_status_checks") or []
        }
        sources.append(
            {
                "id": ruleset_id,
                "pr": "pull_request" in types,
                "checks": "required_status_checks" in types,
                "state": state,
                "names": names,
            }
        )
    pulls = [source for source in sources if source["pr"]]
    checks = [source for source in sources if source["checks"]]
    if not pulls:
        return "main does not require a pull request"
    if not checks:
        return "main does not require its checks"
    blocked = [
        required
        for required in (pulls, checks)
        if not any(source["state"] == "free" for source in required)
    ]
    for required in blocked:
        for source in required:
            if source["state"] == "hidden":
                return (
                    f"cannot read main's ruleset {source['id']}: "
                    "bypass_actors not shown (needs admin)"
                )
    if blocked:
        return "main allows a bypass"
    required = {name for source in sources if source["state"] == "free" for name in source["names"]}
    missing = [name for name in KIT_CHECKS if name not in required and name not in waived]
    if missing:
        return "main does not require " + ", ".join(f'"{name}"' for name in missing)
    return None


def merge(project, gh, number, sha):
    # The head is named, so that gh refuses the merge when a push has moved the pull request since
    # the caller read its checks.
    code, _ = _gh(
        project,
        gh,
        ["pr", "merge", str(number), "--merge", "--match-head-commit", sha],
        want=str,
    )
    return None if code == 0 else f"gh pr merge exited {code}"
