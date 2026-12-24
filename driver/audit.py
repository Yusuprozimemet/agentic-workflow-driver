"""The phase-end audit: at a phase's end, before its park's issue opens, the driver starts one session of
the project's plan-auditor on the phase that ended and the next one. brief() reads the project's
.claude/agents/plan-auditor.md less its front matter; agents() writes <state>/audit-agents.json, the
file --agents reads, afresh: one agent, plan-auditor, whose prompt is that brief. The file goes in
<state>, not on the command line: cmd.exe drops a newline and what follows it.

verdict() reads the report's last non-empty line; only the two exact verdict lines count. cut() keeps
the report short enough for the park's issue. no_plan_change() reads back the head run() writes, so
level 3 chains only on a report with that verdict.

run() starts the session with the reviewer's read-only settings, in the container when the config has
one, compares the project's git state before and after as the reviewer's does, and writes its `audit`
end line; it returns the park's line, its code and the report the park's issue holds. A report that
does not end in an exact verdict line is asked for it once, in the same session (--resume), and the
answer's line is the verdict."""

import json
import os
import re
import shutil
import uuid

from driver import box, livecheck, once, review, runlog, start, stream
from driver import settings as driver_settings
from driver.preflight import image_claude

PHASE_PARK_PREFIX = "park: the end of Phase "
LINE = re.compile(r"park: the end of Phase (.+?): Day (.+?) starts Phase (.+)$")
DESCRIPTION = (
    "Audits the phase that ended and the next one, reads only, and ends with a verdict line."
)
TOOLS = ["Read", "Grep", "Glob", "Bash"]
VERDICTS = {"verdict: no plan change": "no plan change", "verdict: plan change": "plan change"}
CUT = 60_000
ASK = (
    "Your report's last line is not a verdict line. Reply with that line alone, no code fence and "
    "nothing after it: `verdict: no plan change` or `verdict: plan change`.\n"
)
ASKED = "no verdict line: asked once more"


def brief(project):
    # The project's own brief, None when it has none. The front matter (the lines between the first
    # two ---) is the agent file's, not the prompt's.
    path = os.path.join(project, ".claude", "agents", "plan-auditor.md")
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        text = f.read().decode("utf-8")
    lines = text.splitlines(keepends=True)
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return "".join(lines[i + 1 :])
    return text


def agents(state, prompt, inside=False):
    state = os.path.abspath(state)
    os.makedirs(state, exist_ok=True)
    body = {"plan-auditor": {"description": DESCRIPTION, "prompt": prompt, "tools": TOOLS}}
    path = os.path.join(state, "audit-agents.json")
    with open(path, "wb") as f:
        f.write(json.dumps(body, indent=2).encode("utf-8"))
    return "/state/audit-agents.json" if inside else path


def verdict(text):
    # The last non-empty line, stripped, and only an exact verdict line: a code fence or any other
    # wording reads "none".
    filled = [line.strip() for line in text.splitlines() if line.strip()]
    if not filled:
        return "none"
    return VERDICTS.get(filled[-1], "none")


def cut(text):
    if len(text) <= CUT:
        return text
    return (
        text[:CUT] + f"\nreport cut: {len(text) - CUT} more characters in the session's transcript"
    )


def head(session, v):
    # The report's first line, written in this one place: no_plan_change() reads it back.
    return f"plan-auditor: session `{session}`, verdict: {v}\n"


def no_plan_change(report, session):
    # True only for a report run() wrote for this session with the `no plan change` verdict.
    return isinstance(report, str) and report.startswith(head(session, "no plan change"))


def prompt(a, day, b):
    return (
        f"At the end of Phase {a}, before Day {day} starts Phase {b}: audit Phase {a} as it ended and "
        f"Phase {b}, as your brief says. Change nothing, and end with the verdict line.\n"
    )


def run(args, home, project, config, record, reason):
    # One plan-auditor session at the phase's end. Returns None when a STOP issue stopped it (the
    # halt file says why), else (line, code, report, session): the line is the phase end's park,
    # unless the session changed the tree or a halt was set while it ran.
    a, day, b = LINE.match(reason).groups()
    text = brief(project)
    if text is None:
        return reason, 1, "plan-auditor: no report: the project has no plan-auditor brief", None
    session = str(uuid.uuid4())
    boxed = "container_image" in config
    audit_record = {"step": record["step"], "session": session}
    if boxed:
        audit_record["container"] = f"driver-{session}"
    agents_path = agents(args.state, text, inside=boxed)
    settings_path = driver_settings.review(args.state, home, inside=boxed)
    if boxed:
        version = livecheck.version(
            *image_claude(args.docker, config["container_image"], args.state)
        )
    else:
        version = livecheck.version(shutil.which(args.claude))
    runlog.start(
        args.state,
        record["step"],
        "audit",
        session,
        version,
        container=audit_record.get("container"),
    )
    argv = start.command(
        args,
        home,
        config,
        settings_path,
        session,
        extra=("--agents", agents_path, "--agent", "plan-auditor"),
    )
    # The auditor's brief is its agent's prompt; the step's rules file is not sent to it.
    at = argv.index("--append-system-prompt-file")
    del argv[at : at + 2]
    if boxed:
        # The container mounts both folders, and only a step's start makes them; a park never does.
        for folder in ("refusals", "claude"):
            os.makedirs(os.path.join(args.state, folder), exist_ok=True)
        argv[argv.index("--settings") + 1] = "/state/review-container-settings.json"
        argv = box.command(
            args.docker,
            config["container_image"],
            config["container_secrets"],
            home,
            args.state,
            project,
            audit_record["container"],
            argv,
        )
    before = review.snapshot(project)
    # The run's issue when `on` reached the phase end after a step of its own: the heartbeat and a
    # STOP's report go on it, as the reviewer's do. None at a run's first step: no step opened one.
    number = record.get("issue")
    done = once.run_session(argv, prompt(a, day, b), args, project, number, audit_record)
    if done is None:
        return None
    stopped = once.halted_after(args, session)
    if stopped:
        return stopped, 1, None, session
    out = "" if done is once.PAST else done[0].decode("utf-8", errors="replace")
    none = f"audit: Phase {a}, verdict: none"
    what = review.changed(before, review.snapshot(project))
    if what is not None:
        once.write_end(args.state, session, none, out)
        return f"park: the plan-auditor changed {what} (session `{session}`)", 1, None, session
    why = no_report(args, done, out)
    if why is not None:
        # The audit's own end, not past_bound's park line: the phase end parks either way.
        once.write_end(args.state, session, none, out)
        return reason, 1, f"plan-auditor: no report: {why} (session `{session}`)", session
    return answered(args, project, number, audit_record, argv, before, reason, out)


def no_report(args, done, out):
    # The words for a session that gave no report; None when it gave one.
    if done is once.PAST:
        return f"the session ran past {args.session_minutes:g} minutes"
    data = stream.result(out)
    if data is None or not isinstance(data.get("result"), str):
        return "the session ended without a result"
    if data.get("is_error") is True:
        return "the session ended in an error"
    return None


def answered(args, project, number, record, argv, before, reason, out):
    # The report's verdict, and when it is none, one ask for the line alone in the same session. The
    # first end line is written before the ask, so a stop or a crash in it keeps the first run's cost.
    a = LINE.match(reason).group(1)
    session = record["session"]
    text = stream.result(out)["result"]
    v, asked = verdict(text), ""
    if v == "none":
        once.write_end(args.state, session, f"audit: Phase {a}, {ASKED}", out)
        again = ["--resume" if part == "--session-id" else part for part in argv]
        done = once.run_session(again, ASK, args, project, number, record)
        if done is None:
            return None
        stopped = once.halted_after(args, session)
        if stopped:
            return stopped, 1, None, session
        out = "" if done is once.PAST else done[0].decode("utf-8", errors="replace")
        moved = review.changed(before, review.snapshot(project))
        if moved is not None:
            once.write_end(args.state, session, f"audit: Phase {a}, verdict: none", out)
            return f"park: the plan-auditor changed {moved} (session `{session}`)", 1, None, session
        came = no_report(args, done, out)
        if came is None:
            v = verdict(stream.result(out)["result"])
            came = "no verdict line" if v == "none" else f"verdict: {v}"
        asked = f"asked once more for the verdict line: {came}\n"
    once.write_end(args.state, session, f"audit: Phase {a}, verdict: {v}", out)
    return reason, 1, f"{head(session, v)}{asked}\n{cut(text)}", session
