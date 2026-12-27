# The tooling

`tooling/` holds this repository's commands: each one a body of its own, run by hand, by a hook or
by CI. They sit in one folder per concern, the folders below, in the order a Day meets them (#339;
flat before it, as `scripts/` was). The specs, the workflows and the docs name them by path; a
record that names an older path is read at the new one through
[`path-map.json`](path-map.json), whose `path_map.py` follows a path moved more than once. Its
`splits` list each new file a kept file gave text to, so an earlier break whose `find` went there
is checked and run in the new file. The
dashboard's build (`spec-drift.py`, its pipeline, `demo-data.py`, `dashboard-reconcile.py` and
`publish-counts.py`) is in `dashboard/build/`, indexed in [`dashboard/README.md`](../dashboard/README.md).
The tests of the commands in a folder are in the folder of `tooling/tests/` by the same name
(`python tooling/tests/<folder>/test_<name>.py`). Two tests stay beside their scripts on purpose:
`start/test_setup_check.py`, which Day 10's break record runs (C10.29), and `test_token_usage.py`,
frozen by C16.19 (a hold in force), which reads the repository as its own folder's parent, so it
and `token-usage.py` stay in `tooling/` itself.

## Starting: `start/`

| File | What it does |
|---|---|
| `behaviour-index.py` | List the ticked criteria that still describe the behaviour in force. |
| `setup-check.py` | Is a copied kit set up? One line per item, from GitHub's settings and the files. |

## Gates on a pull request: `gates/`

| File | What it does |
|---|---|
| `pre-push.py` | Run every pull-request check that has a local command, one line per check; exit 1 on any failure. |
| `pr-names.py` | A pull request's branch, title, commit subjects and Jira keys agree with each other. |
| `invariants.py` | Fail a pull request that edits what the project must not change, and name each file. |
| `lost-asserts.py` | Warn, and never fail, when a pull request removes a test or an assert from a test file on the base. |
| `plan-links.py` | Check the plan's commitments and the links from criteria to them. |
| `criteria-wording.py` | Keep accepted day criteria unchanged outside `day-NN/spec-<slug>` PRs. |
| `case-count.py` | Does a pull request that edits a brief with known cases show the cases' count on that brief? |
| `check-links.py` | Check that every relative link in the given Markdown files points at a file that exists. |
| `code-size.py` | No file or function grows past its size limit; the list of today's exceptions, `code-size.json`, only shrinks. |
| `service-wiring.py` | Every service under services/ is wired into compose and Prometheus the way the first one was. |
| `brief-check.py` | Check the paths and names a brief gives the implementer against the tree, before it is sent. |
| `test-parallel.py` | Run driver/tests/ one file per process, in parallel; print failures and the counts. |

## Seen red and breaks on purpose: `breaks/`

| File | What it does |
|---|---|
| `seen-red.py` | Run the branch's tests on the code as it was before the day, and print the `seen red:` line. |
| `track-red.py` | Run each test a track's `new` criteria name, on the code before the track and on the track; on a spec PR, check that each criterion has a Tracks row. |
| `break.py` | Break the code on purpose once, run the check, put the code back, and print the `broken:` line. |
| `break-lines.py` | Print a branch's break lines from its break record, or check a spec's `broken:` lines against it. |
| `track-breaks.py` | Replay a track PR's breaks, and the day's earlier tracks', on the PR's code, before the close does. |

## The close: `close/`

| File | What it does |
|---|---|
| `close-evidence.py` | Replay a closed day, or a short spec landed, on main; with --rehearse, a closing branch before it merges. |
| `evidence.py` | Each ticked criterion's evidence holds up at the commit its day's close merged. |
| `close-views.py` | A closing PR's defect views, printed from one record: the Defect lines in the day spec's Notes. |
| `relabel.py` | A second, blind reading of a day's Defect lines, and how far it agrees with the tags they carry. |
| `phase-table.py` | The phase-end table: what the maintainer reads at a phase's stop, beside the plan-auditor's report. |

## Agents with cases: `agents/`

| File | What it does |
|---|---|
| `agent-cases.py` | Does an agent still answer its known cases as it did before its brief was edited? |
| `improve-loop.py` | A proposed brief for one agent with known cases, measured before it reaches a pull request. |

## Counts from outside git: `counts/`

| File | What it does |
|---|---|
| `replay-history.py` | Whether each in-force criterion still holds at each merge on main: its breaks re-run on that merge's code. |
| `driver-runs.py` | Count the driver's run log into docs/dashboard/driver-runs.json, for the dashboard. |
| `pr-times.py` | Time each merged pull request end to end, from the main sessions' transcripts and its CI runs, into docs/dashboard/pr-times.json. |
| `infra-summary.py` | Summarises one infra-ci run for the dashboard: the criteria that ran and failed, the steps, and an hour's cost. |

## Guards on a session: `guards/`

The guards and the log of their refusals sit in [`tooling/guards/`](../tooling/guards/README.md)
(#337), their tests in `tooling/tests/guards/`; `.claude/settings.json` runs them from there.

## Beside the folders

| File | What it does |
|---|---|
| `path_map.py` | Where a moved file now is, so an old record is read at the path the code it runs on holds. |
| `token-usage.py` | Count the Claude Code tokens spent on this repository, per date, migration day, model and agent. |
