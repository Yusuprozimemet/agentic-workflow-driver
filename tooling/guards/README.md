# The guards

The hooks `.claude/settings.json` runs on every working session in this repository, and the log
of what they refuse. They moved here from `scripts/` in #337; their tests are in
`tooling/tests/guards/`, run one file at a time (`python tooling/tests/guards/test_<name>.py`).

| File | What it does |
|---|---|
| `refusal_log.py` | Every refusal a guard makes, one JSON line each, so the dashboard can count them. |
| `auditor-guard.py` | The auditors only read: a hook in the project settings (.claude/settings.json) makes it so. |
| `read-guard.py` | A Read of a whole large file is sent back once to read the part it needs. |
| `cap-output.py` | A long Bash result keeps its first and last 3,000 characters in the context; the rest is saved. |
| `step-guard.py` | After the maintainer says "merged", the session finishes step 5 and stops: new work waits for a new session. |
| `session-size.py` | Warn when a session's context passes 150k tokens, and again at each further 50k; never block. |
| `file-size.py` | Tell the agent, after an edit, when the file it edited is over its size limit; never block. |
