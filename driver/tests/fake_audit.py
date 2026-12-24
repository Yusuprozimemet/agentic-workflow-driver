"""A fake claude that also answers the plan-auditor: a session with --agent plan-auditor gets the case's
reply, as a result line with its cost and session id, or nothing at all when the reply has no_result.
A call with --resume, the driver's ask for the verdict line, gets the reply's `again` when it has one,
else the same reply; the session id is the word after --resume or --session-id. Its do runs first, so
a reply can change the project, sleep past the bound or start a child a STOP stops. Every other call
is tests/test_once.py's fake claude."""

import json
import os
import sys

from driver.tests.test_once import FAKE, claude_program
from driver.tests.test_preflight import HELP

# The branch goes in before the step's own `do`, so that an audit call never runs it.
ANCHOR = 'if spec["do"]:\n'
AUDITOR = """def is_auditor(args):
    return any(args[i : i + 2] == ["--agent", "plan-auditor"] for i in range(len(args)))


if is_auditor(args):
    reply = spec["reply"]
    flag = "--resume" if "--resume" in args else "--session-id"
    if flag == "--resume" and reply["again"] is not None:
        reply = reply["again"]
    if reply["do"]:
        exec(reply["do"])
    if reply["no_result"]:
        sys.exit(0)
    session = args[args.index(flag) + 1]
    result = {
        "type": "result",
        "is_error": reply["is_error"],
        "result": reply["text"],
        "total_cost_usd": reply["cost"],
        "session_id": session,
    }
    print(json.dumps(result))
    sys.exit(0)
"""


def reply(text="", is_error=False, do="", no_result=False, cost=0.25, again=None):
    return {
        "text": text,
        "is_error": is_error,
        "do": do,
        "no_result": no_result,
        "cost": cost,
        "again": again,
    }


def fake_audit(folder, answer, help=HELP, do=""):
    spec = {
        "version": "2.1.170 (Claude Code)",
        "help": help,
        "do": do,
        "result": {"type": "result", "is_error": False, "result": "done"},
        "reply": answer,
    }
    # Files are written as bytes: on Windows, text mode would add a carriage return to each line.
    (folder / "fake.json").write_bytes(json.dumps(spec).encode("utf-8"))
    assert FAKE.count(ANCHOR) == 1, (
        "FAKE no longer has the one line the plan-auditor branch goes before"
    )
    text = FAKE.replace(ANCHOR, AUDITOR + ANCHOR)
    (folder / "fake.py").write_bytes(text.encode("utf-8"))
    program = claude_program(folder)
    if os.name == "nt":
        program.write_bytes(f'@"{sys.executable}" "%~dp0fake.py" %*\r\n'.encode())
    else:
        program.write_bytes(f"#!{sys.executable}\n{text}".encode())
        program.chmod(0o755)
    return str(program)
