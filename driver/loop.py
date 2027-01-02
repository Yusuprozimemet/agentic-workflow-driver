"""The wait on a pull request's required checks. A pull request a session opened, or one found open
at a start, is polled every --poll seconds: first the halt file, then the project's open issues,
then the checks. Red checks on a pull request the run's session opened resume that session to fix
them, at most twice; red checks on a pull request with no session, or no checks at all for longer
than --wait-minutes, end the wait with a park line. A STOP issue halts the run, and the run's issue
closed ends it with no new step. Once the checks are green, the path check parks a pull request that
touches plan.md or a human-only path or carries an Oversized: line, unless a merge setting of
driver.json covers it at level 2 or 3, the merge wait holds until the maintainer merges it, pulls
main, and waits for the evidence run on the new head. `on` runs these steps one after another, until
steps_per_night sessions have started or a park, a refusal or a halt ends the night. With `review`
on in driver.json, wait_reviewed runs the reviewer once the checks are green, before the merge
wait.
The waits are here; the night's steps are in night.py, what each poll reads first in switchread.py, a
fix in fixes.py, level 2's start and merge in level2.py, and the escapes in escapes.py. The names
marked F401 below are imported for the tests that reach them as `loop.<name>`."""

import re
from time import monotonic, sleep

from driver import github, issues, notify, restarted, review, runlog, tree
from driver.escapes import LOWERS_FROM, lower, read_escapes  # noqa: F401
from driver.fixes import FIXES, fix, resume
from driver.level2 import level_2_merge
from driver.steps import Step
from driver.switchread import read_switches


# Absent is off, so the tests' own driver.json files keep their call lists.
def reviewing(config):
    return config is not None and config.get("review") is True


def wait_found(args, project, line, record, home=None, config=None):
    # `line` is decide()'s "wait: #3, #5" for a pull request found at a start. That pull request has
    # no session of this run, so a red check parks it, unless resume_after_restart finds its session.
    numbers = re.findall(r"#(\d+)", line)
    if len(numbers) > 1:
        return "park: more than one open pull request: " + ", ".join(f"#{n}" for n in numbers), 1
    command = restarted.found(args, home, project, int(numbers[0]), record, config)
    if reviewing(config):
        return wait_reviewed(args, home, project, int(numbers[0]), record, command, config)
    return wait_pr(args, project, int(numbers[0]), record, command)


def wait_pr(args, project, number, record, command=None):
    # `command` is the session's claude command, or None for a pull request with no session of this
    # run. Returns (line, code); (None, 0) means the checks are green.
    runlog.wait(args.state, number)
    blind_since = None  # since when nothing could be read, or no check exists
    while True:
        line, code, reason = read_switches(args, project, record)
        if line:
            return line, code
        notify.still(args)
        # A failed read is skipped, as once.run_session skips one: one failed gh call in a night's
        # polling must not end the run, and nothing is acted on while blind. The wait is bounded by
        # --wait-minutes, so a gh that stays broken does not wait for ever.
        state, failed, reason = (
            (None, [], reason) if reason else github.checks(project, args.gh, number)
        )
        if state in (None, "none"):
            blind_since = blind_since if blind_since is not None else monotonic()
            if monotonic() - blind_since > args.wait_minutes * 60:
                if reason:
                    return f"cannot read the project: {reason}", 2
                return (
                    f"park: no required checks on #{number} after {args.wait_minutes:g} minutes",
                    1,
                )
        else:
            blind_since = None
        if state == "green":
            return None, 0
        if state == "red":
            names = ", ".join(entry["name"] for entry in failed)
            if not restarted.safe(project, record):
                command = None
            if command is None:
                return f"park: the checks on #{number} are red: {names}", 1
            used = runlog.fixes(args.state, record["session"])
            if used >= 2:
                return f"park: the checks on #{number} are still red after two fixes: {names}", 1
            line, code = resume(
                args, project, number, record, command, failed, used, told=f"checks red: #{number}"
            )
            if code != 0:
                return line, code
            print(line, flush=True)
            number = int(re.match(r"opened: #(\d+)", line).group(1))
            record["pr"] = number
            runlog.wait(args.state, number)
            # Merged during the fix: gh pr checks may say pending on it for ever.
            if record.get("merged") == number:
                return None, 0
        sleep(args.poll)


def review_pass(args, home, project, number, record, command, config):
    # One pass of the reviewer: returns (line, code, blockers). (None, 0, []) means the merge wait goes
    # on with no blocker. The reviewer reads the head the pull request had when its checks went green; a
    # change to the project during its session parks.
    line, code = wait_pr(args, project, number, record, command)
    if line:
        return line, code, []
    number = record["pr"]  # a fix may have moved the pull request
    heads = []

    def read():
        state, _, _, _, failed, head = github.pr_state(project, args.gh, number)
        if failed:
            return None, failed
        if state in ("MERGED", "CLOSED"):
            return (None, 0), None
        if head is None:
            return None, f"gh pr view gave #{number} no head"
        heads.append(head)
        return (None, 0), None

    line, code = poll(args, project, record, read)
    if line:
        return line, code, []
    if not heads:
        return None, 0, []
    head = heads[0]
    here = review.fetched(project, number, head)
    before = review.snapshot(project)
    if None in before.values():
        return f"cannot read the project: git failed before the review of #{number}", 2, []
    session, line, code, found = review.run(args, home, project, number, record, config, head, here)
    if line:
        return line, code, []
    where = f"#{number} (session `{session}`)"
    after = review.snapshot(project)
    if None in after.values():
        return f"cannot read the project: git failed after the review of #{number}", 2, []
    what = review.changed(before, after)
    if what:
        return f"park: the reviewer changed {what} in the project on {where}", 1, []
    if found is None:
        return f"park: the reviewer gave no verdict on {where}", 1, []
    lines, blockers = found
    print(f"review: #{number}, {len(blockers)} blockers", flush=True)
    failed = issues.pr_comment(project, args.gh, number, review.body(head, session, lines))
    if failed:
        print(f"review: no comment on #{number}: {failed}", flush=True)
    runlog.review(args.state, number, session, head, len(blockers))
    return None, 0, blockers


def wait_reviewed(args, home, project, number, record, command, config):
    # Returns (line, code); (None, 0) means the merge wait goes on. A blocker resumes the step's session
    # to fix it, and the reviewer reads the fixed pull request again, FIXES fixes at most.
    while True:
        line, code, blockers = review_pass(args, home, project, number, record, command, config)
        if line or not blockers:
            return line, code
        number = record["pr"]
        first = blockers[0].removeprefix(review.BLOCKER)
        if not restarted.safe(project, record):
            command = None
        if not command:
            return f"park: the reviewer has a blocker on #{number}: {first}", 1
        used = runlog.fixes(args.state, record["session"])
        if used >= FIXES:
            return f"park: the reviewer still has a blocker on #{number} after two fixes", 1
        prompt = (
            f"The reviewer found a blocker on #{number}:\n"
            + "\n".join(blockers)
            + "\nFix this step's pull request, push, and stop.\n"
        )
        told = f"review: #{number}, blockers {len(blockers)}"
        line, code = fix(args, project, number, record, command, prompt, used, told=told)
        if code != 0:
            return line, code
        print(line, flush=True)
        record["pr"] = int(re.match(r"opened: #(\d+)", line).group(1))
        number = record["pr"]
        # Merged during the fix: nothing is left to review, and its checks may stay pending.
        if record.get("merged") == number:
            return None, 0


# to_main keeps off a project with a branch of the step it is given. The step that just merged still
# has its branch, and the project is usually on it; nothing is left there to protect.
MERGED = Step("merged")


def gated(paths, body, human_only, number):
    # The first that applies, or None. The number is only for the line.
    if "plan.md" in paths:
        return f"park: #{number} touches plan.md"
    for path in paths:
        for entry in human_only:
            if path == entry or (entry.endswith("/") and path.startswith(entry)):
                return f"park: #{number} touches a human-only path: `{path}`"
    # As CI's size check reads the line: in any case, after spaces (S-oversized-any-case).
    body = re.sub(r"(?mi)^[^\S\n]*oversized:", "Oversized:", body)
    if any(line.startswith("Oversized:") for line in body.splitlines()):
        return f"park: #{number} carries Oversized:"
    return None


def under_settings(line, args, level2, paths, body, human_only, number):
    # The park line that is left once driver.json's two merge settings have lifted what they
    # cover, and the settings that were needed for it: what the merge the driver asks stands on.
    # They act only at a level in force of 2 or 3, when level2 is given. gated judges what is
    # left, so a setting covers one kind of park and no other.
    if line is None or level2 is None:
        return line, {}
    listed = getattr(args, "merge_protected", [])
    lifted = [p for p in dict.fromkeys(paths) if p in listed and gated([p], "", human_only, number)]
    oversized = getattr(args, "merge_oversized", False) and gated([], body, [], number) is not None
    stood = {"merge_oversized": True} if oversized else {}
    if lifted:
        stood["merge_protected"] = lifted
    left = [p for p in paths if p not in lifted]
    return gated(left, "" if oversized else body, human_only, number), stood


def poll(args, project, record, read):
    # Every --poll seconds, as wait_pr: the switches first, then read(), which returns (result,
    # reason): result is the (line, code) that ends the wait, or None to go on; reason says a read
    # failed. A failed read is skipped, and nothing is read while the issues cannot be, up to
    # --wait-minutes.
    blind_since = None
    while True:
        line, code, reason = read_switches(args, project, record)
        if line:
            return line, code
        # The merge's and the evidence run's waits send `still running` too.
        notify.still(args)
        result, reason = (None, reason) if reason else read()
        if result:
            return result
        if reason is None:
            blind_since = None
        else:
            blind_since = monotonic() if blind_since is None else blind_since
            if monotonic() - blind_since > args.wait_minutes * 60:
                return f"cannot read the project: {reason}", 2
        sleep(args.poll)


def wait_evidence(args, project, record, sha):
    # Day 4's line for the commit: a run that ended badly parks at once; one not finished, or not
    # there yet, is waited out up to --wait-minutes.
    started = monotonic()

    def read():
        line = github.evidence_line(project, args.gh, sha)
        if line is None:
            return (None, 0), None
        if line.startswith("cannot read the project: "):
            return None, line.removeprefix("cannot read the project: ")
        if " ended `" in line:
            return (line, 1), None
        if monotonic() - started > args.wait_minutes * 60:
            return (f"{line} after {args.wait_minutes:g} minutes", 1), None
        return None, None

    return poll(args, project, record, read)


def wait_merge(
    args, project, number, record, human_only, read_facts, git=None, level2=None, in_force=None
):
    # After wait_pr's green: the path check, the maintainer's merge (unbounded), main pulled, and
    # the evidence run on the new origin/main head. Returns (line, code, keys); (None, 0, {}) means
    # the next step can start. keys is a gated park's pr and head, for once.finish, or {}. level2 is
    # (home, started) at level 2: the driver asks the merge once, at the first OPEN read whose path
    # check passes (level_2_merge); a moved head parks there, and a failed merge is read once more.
    # An evidence run that ended badly lowers the level in force by one, from one in LOWERS_FROM.
    heads, keys, asked, stood = [], {}, [], {}
    told = set()  # The heads whose wait was told, once each.

    def merged(head):
        # The merge is in the run log; the wait ends and main is pulled.
        changed = None if head is None or heads[0] is None else head != heads[0]
        if True in asked:
            by = "driver"
        else:
            by = "telegram" if record.get("telegram_merge") == number else None
        runlog.merged(args.state, number, head, changed, by, stood if by == "driver" else None)
        if by != "telegram":
            # A /merge's own answer already told the maintainer.
            notify.tell(args, f"merged: #{number}")
        return (None, 0), None

    def read():
        # The paths come from pr_files, every file and a rename's old path; pr_state's are not read.
        # The state comes first: a pull request merged or closed is not path-checked, as the check
        # can no longer stop it, and its files are not read.
        state, _, _, body, reason, head = github.pr_state(project, args.gh, number)
        if reason is None and state not in ("MERGED", "CLOSED"):
            paths, reason, capped = github.pr_files(project, args.gh, number)
        if reason:
            return None, reason
        # The head of the first successful read is kept: a commit pushed after the green changes it.
        if not heads:
            heads.append(head)
        if state == "CLOSED":
            return (f"park: #{number} was closed without a merge", 1), None
        if state == "MERGED":
            return merged(head)
        line = gated(paths, body, human_only, number)
        line, needed = under_settings(line, args, level2, paths, body, human_only, number)
        if line is None and capped:
            line = f"park: #{number} has {github.FILES_MOST} files or more: the path check cannot read them all"
        if line:
            keys.update(pr=number)
            if head is not None:
                keys["head"] = head
            return (line, 1), None
        if level2 is not None and state == "OPEN" and not asked:
            stood.update(needed)
            ended = level_2_merge(args, project, number, level2, asked, head)
            if ended is not None:
                if ended[0].startswith("park:"):
                    # The moved park keeps pr and head, as a gated park does.
                    keys.update(pr=number, **({} if head is None else {"head": head}))
                return ended, None
            failed = asked[-1] if isinstance(asked[-1], str) else None
            if failed is not None:
                # Whether it merged is read from GitHub, not from the merge's exit: someone else may have.
                state, _, _, _, again, head = github.pr_state(project, args.gh, number)
                if again or state != "MERGED":
                    return (f"park: the merge of #{number} failed: {failed}", 1), None
                return merged(head)
        # At level 1, or at level 2 below its count, the pull request waits for the maintainer: a
        # /merge read at the next poll merges it at heads[0], the head its checks went green on,
        # unless this read's head moved. With no head a merge could not name one, so nothing waits.
        maintainers = level2 is None or (asked and asked[-1] is False)
        if state == "OPEN" and heads[0] is not None and maintainers:
            record["waited"] = (number, heads[0], head)
            if heads[0] not in told:
                told.add(heads[0])
                notify.tell(args, f"ready: #{number} waits for your merge\n/merge merges it")
        return None, None

    def newest():
        # A failed read leaves nothing waited: a /merge acts only on the newest read's head.
        result, reason = read()
        if reason:
            record.pop("waited", None)
        return result, reason

    try:
        line, code = poll(args, project, record, newest)
    finally:
        # Nothing waits once this wait ends: a /merge read in the evidence wait merges nothing.
        record.pop("waited", None)
        record.pop("telegram_merge", None)
    if line is not None:
        return line, code, keys
    _, line = tree.to_main(project, read_facts(project), MERGED, git)
    if line:
        return line, 1, {}
    sha = read_facts(project).origin_main
    if sha is None:
        return f"cannot read the project: no origin/main after #{number} merged", 2, {}
    line, code = wait_evidence(args, project, record, sha)
    closing = re.fullmatch(r"Day (\d+): the closing PR", record.get("step") or "")
    if line is None and code == 0 and closing:
        notify.tell(args, f"done: Day {closing.group(1)} closed, #{number}'s evidence run is green")
    # Only a run that ended lowers: one not finished after --wait-minutes says nothing of the merge.
    if in_force in LOWERS_FROM and code == 1 and " ended `" in line:
        lower(args, in_force, evidence=sha)
    return line, code, {}
