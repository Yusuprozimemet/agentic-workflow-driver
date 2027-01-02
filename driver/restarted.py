"""A pull request found open at a start, and the session that opened it: with driver.json's
resume_after_restart a red check or a reviewer's blocker on it resumes that session, as it does in the
run that opened it (the short spec resume-after-restart). The run log names the session; without one,
or with a tree that is not clean, the pull request parks as before."""

import json
import os
import re

from driver import box, boxgit, github, runlog
from driver import settings as driver_settings
from driver.decide import _is_branch_of
from driver.start import command, reached
from driver.steps import classify


def running(records, branch, at):
    # The newest step session that ran when the pull request was created, on a branch of its step. Its
    # end line may be a PARK's, which names no pull request, or missing, when it was killed.
    ends = {r.get("session"): r["at"] for r in records if r.get("event") == "end"}
    for record in reversed(records):
        if record.get("event") != "start" or record["at"] > at:
            continue
        step = classify(record["step"])
        # A review's start line carries the step too, with a prefix of its own.
        own = step.prefix and step.prefix == record.get("prefix") and _is_branch_of(step, branch)
        if own and at <= ends.get(record["session"], at):
            return record
    return None


def maker(args, project, number):
    # The start line of the session that opened #number or last fixed it, or None: also when the log
    # cannot be read, since a fix may not be counted then.
    try:
        records, reason = runlog.read(args.state)
    except OSError:
        return None
    if reason or records is None:
        return None
    opened = re.compile(rf"opened: #{number} from ")
    for record in reversed(records):
        fixed = record.get("event") == "fix" and record.get("pr") == number
        ended = record.get("event") == "end" and opened.match(str(record.get("outcome")))
        if fixed or ended:
            session = record.get("session")
            for line in records:
                if line.get("event") == "start" and line.get("session") == session:
                    return line
            return None
    pr = github.created(project, args.gh, number)
    return running(records, *pr) if pr and pr[1] else None


def keep(state, record):
    # run.json is what a halt's report reads: it names the session, as at a session's own start.
    path = os.path.join(state, "run.json")
    with open(path, "rb") as run_file:
        kept = json.loads(run_file.read())
    kept.update(step=record["step"], session=record["session"])
    with open(path, "wb") as run_file:
        run_file.write(json.dumps(kept).encode("utf-8"))


def found(args, home, project, number, record, config):
    # Returns (command, line): the claude command of the session that opened #number, with record made
    # that session's, or (None, None) when the pull request parks as before. A line is the container's
    # probe refusing. A tree with changes may hold someone's work, which the session could lose.
    if config is None or config.get("resume_after_restart") is not True:
        return None, None
    made = maker(args, project, number)
    if made is None or boxgit.read(project, "status", "--porcelain") != "":
        return None, None
    _, line = reached(args, home, project, config)
    if line:
        return None, line
    session = made["session"]
    # since and the step are the session's own, so that its outcome finds its pull request.
    record.update(step=made["step"], session=session, at=made["at"], restarted=True)
    keep(args.state, record)
    settings = driver_settings.write(args.state, home)
    argv = command(args, home, config, settings, session)
    if "container_image" in config:
        record["container"] = f"driver-{session}"
        driver_settings.write(args.state, home, inside=True)
        argv = box.command(
            args.docker,
            config["container_image"],
            config["container_secrets"],
            home,
            args.state,
            project,
            record["container"],
            argv,
        )
    return argv, None


def told(record, number):
    # The first words of the first fix after a restart: the start may have moved the project to main.
    if not record.pop("restarted", False):
        return ""
    return (
        "The driver was restarted since your last turn, and the project may be on main: switch to "
        f"the branch of #{number} and bring it up to its remote before you change anything.\n"
    )
