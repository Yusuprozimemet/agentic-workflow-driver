"""A pull request found open at a start, and the session that opened it: with driver.json's
resume_after_restart a red check or a reviewer's blocker on it resumes that session, as it does in the
run that opened it (the short spec resume-after-restart). The run log names the session; without one,
or with a tree that is not clean, the pull request parks as before."""

import json
import os
import re

from driver import box, boxgit, runlog
from driver import settings as driver_settings
from driver.start import command, reached


def maker(state, number):
    # The start line of the session that opened #number or last fixed it, or None: also when the log
    # cannot be read, since a fix may not be counted then.
    try:
        records, reason = runlog.read(state)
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
    return None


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
    made = maker(args.state, number)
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
