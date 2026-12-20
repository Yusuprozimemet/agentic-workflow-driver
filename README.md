# agentic-workflow-driver

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/agentic-workflow-driver-logo-on-dark.svg">
  <img alt="agentic-workflow-driver" src="docs/images/agentic-workflow-driver-logo-on-light.svg" width="661">
</picture>

A driver for projects set up from the
[agentic workflow kit](https://github.com/Yusuprozimemet/agentic-workflow-kit): `run-steps.py`
runs a project's day loop, one `claude -p` session per step, and parks for the maintainer when a
step needs a person. The maintainer writes the project's `plan.md` and answers the parks.

The driver is built one Day at a time: `python tooling/start/behaviour-index.py` prints what it does
now, and the [dashboard](https://yusuprozimemet.github.io/agentic-workflow-driver/) which Day is
next. [plan.md](plan.md) is the goal; the day specs in [specs/](specs/) are the
steps; [CLAUDE.md](CLAUDE.md) is the working order. This repository is itself run by hand, one day
spec at a time, as the kit describes ([docs/kit.md](docs/kit.md)); the driver never drives it.

```mermaid
flowchart LR
    M["Maintainer<br/>plan.md, gates, parks"]
    D["Driver<br/>starts steps, merges, parks"]
    S["Step session<br/>one step, one PR"]
    V["Reviewer session<br/>fresh context, read-only"]
    CI["CI on GitHub<br/>required checks"]

    M -- "plan.md, on / off / halt" --> D
    D -- "next step, new session" --> S
    S -- "pull request" --> CI
    D -- "pull request to read" --> V
    CI -- "green or red" --> D
    V -- "blocker or none" --> D
    D -- "parks, status, report" --> M
```

The rest of the driver, finished and still to build, is drawn in
[docs/in-pictures.md](docs/in-pictures.md): its system design, architecture, data flow, state
machines and the maintainer's journey.

- Set up from the kit at `393dda6` (2026-11-06).
- Kit commits the driver's contract test has passed on: `393dda6` (Day 1, #3).

Run the tests with `python tooling/gates/test-parallel.py`, one test file per process (they need
`numpy`: `python -m pip install -r requirements.txt`); CI runs the same tests serially with
`python -m unittest discover -s driver/tests -t .` and `-s dashboard/tests -t .`. The style check is
`ruff check . && ruff format --check .`.

## Findings

Each closing PR adds what its day found; the details are in
[docs/lab-notebook.md](docs/lab-notebook.md).

- **Day 01:** the auditors found 14 of the day's 18 defects in the spec, before any code. Every
  `new` test was seen red, and nothing the day made escaped it. The close's evidence rehearsals
  caught two recorded breaks that could not replay: one report held a hash that changes on
  every run, the other a Windows path. Only CI's Linux rehearsal caught the second.
- **Day 08:** the driver ran one day of another project at level 1, three pull requests merged
  unchanged, two parks, one refusal, and that day's evidence replay green. The spec-auditor found 66 of the
  day's 85 defects before any code. The trial did not meet the usage limit, so that part stays not proven.
- **Day 14:** the driver merged a pull request on its own for the first time (bearing #154),
  after a count run of 15 merges at level 1 in its container. Level 2 cost $1.38 per merged pull
  request against the baseline's $1.86, the reviewer included, but over 2 pull requests, and the
  other one was merged by hand. Its gate read only that `main` requires some check, not which
  ones: the plan change after the stop makes it read the kit's checks by name.
- **Day 18:** the level 3 trial did not reach level 3. On bearing the driver ran one phase at
  level 2 and merged two pull requests on its own (#174, #175); then an escape took it back to
  level 1, as built, and it chained no phase. Two phase ends ran no audit, because the next
  Days' specs had merged ahead. The run cost $2.65 per merged pull request against the
  baseline's $1.86, and 58.9 replies against 34.4, over the 8 pull requests its sessions made.
  The plan change after the stop drops the level 3 Day and puts two gate Days before Telegram.
- **Day 24:** the maintainer ran a day of bearing from Telegram: the driver was started, asked
  for its status, sent a note, stopped once and told to merge three pull requests (#194, #198,
  #199), all from the phone. It cost $2.38 per merged pull request against the baseline's $1.86,
  over 3 pull requests. The phone was not enough alone: apart from its parks, the driver sent nothing between
  commands, so a session at the PC told the maintainer when to act; a `/stop` took 5 minutes to
  land and left two parks behind; and the waits between steps ran from 7.5 to 10 minutes. The
  plan change after Phase 4 adds Day 25 for these.
