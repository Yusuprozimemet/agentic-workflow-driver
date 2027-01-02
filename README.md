# agentic-workflow-driver

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/agentic-workflow-driver-logo-on-dark.svg">
  <img alt="agentic-workflow-driver" src="docs/images/agentic-workflow-driver-logo-on-light.svg" width="661">
</picture>

**A driver that runs an AI coding agent through a project one step at a time, stops where a
person is needed, and measures how far its own checks can be trusted.**

Seeing that an agent's tests passed is not enough. Here:

- **Every new test is seen failing first**, on the code as it was, before the code that makes
  it pass is written.
- **Every check is broken on purpose once**, and what it reported is recorded
  ([specs/breaks/](specs/breaks/)) and replayed after the merge.
- **Every checking agent is scored on faults it is known to face**, and the scores are
  published, the bad ones too: on the worst of three runs the reviewer gives the right verdict
  on 18 of its 22 known cases.

**Finished on 26 December 2026.** Built in the open, one Day at a time: 25 Days, all closed, 440
merged pull requests, 2,241 tests, 380 criteria in force. Every figure is recounted from git and GitHub on the
[live dashboard](https://yusuprozimemet.github.io/agentic-workflow-driver/).

## Why: no more babysitting

The main problem with agentic software development is babysitting. You sit at the computer
while the agent reads the context, writes the tests, runs the tests, and so on. The agent does
the work, but you still can't leave.

The driver is built to remove that. It is a Python script that runs on your computer and works
through a plan step by step. Each step gets its own Claude Code session, and the work goes to
GitHub as pull requests with CI. When it needs you, usually to approve a merge, it stops and
sends you a Telegram message. As much of the rest as could be is automated.

<img alt="Run the driver from your phone: Remote Control opens the main Claude Code session, which reads GitHub and the driver's run log and can start the driver; the Telegram bot sends status, stop and merge straight to the driver, which asks you when a step parks" src="docs/images/driver-diagram.png" width="560">

From a phone there are two ways in:

- 🔵 **Remote Control** opens the main Claude Code session. Ask "how's it going?", have it
  explain a run, or tell it to start the driver.
- 🟠 **The Telegram bot** goes straight to the driver, with `/status`, `/stop`, `/merge` and
  the other commands listed below.

The merge decision stays with the maintainer on purpose: no need to watch every step, but a say
in what gets merged. The driver is built; one more phase is planned, so that fewer steps have to
wait for a person (`plan.md`, Phase 6).

## What it does

`run-steps.py` runs the day loop of a project set up from the
[agentic workflow kit](https://github.com/Yusuprozimemet/agentic-workflow-kit). It reads the
project's next step, starts one new `claude -p` session for it, waits for CI on the pull
request, has a second session review it, and then merges or parks. A park is an issue that says
what the driver could not finish or would not decide. The maintainer writes the project's
`plan.md` and answers the parks.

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

## What stays with a person

The driver takes the person out of the loop, not out of the responsibility. Four things it never
does:

1. **The plan.** Writing `plan.md`, changing it, and lifting each stopping point it names.
2. **The gates.** CI, hooks, `CLAUDE.md`, the scripts, branch protection. An agent that merges
   its own work and can edit the checks has no checks, so the driver refuses to merge a pull
   request that touches a file on the project's human-only list, unless the maintainer listed
   that file by its exact path.
3. **Everything outside the repository.** Accounts, tokens, secrets, spending limits, deploys.
4. **Parks.** A step the agent could not finish or would not decide.

## Autonomy is earned one level at a time

| Level | The driver | The maintainer | So far |
|---|---|---|---|
| 1 | starts each step in a new session, watches the checks, finds the next step | merges each pull request, answers parks | run on a real project |
| 2 | also merges a pull request that passes every gate and touches no human-only file but those the maintainer listed | answers parks, reads the report | run on a real project |
| 3 | also starts the next phase when the plan-auditor names no plan change | acts at the plan's stopping points | run on 22 of 28 closed Days in two projects, on waived counts |

A level is entered on a count, not on a feeling: level 2 needs 15 pull requests in a row merged
at level 1 with no change asked for, the sessions in the driver's container, and `main` requiring
each of the kit's checks by name. A defect that escapes the step that should have caught it takes
the driver back one level. By 2 January 2027 that had happened eight times: once in the Day 18
trial, four times on woordjes and three on trading-workflow.

The maintainer can also run it from a phone: a Telegram bot takes `/on`, `/status`, `/stop`,
`/merge` and `/note`, and `/quiet` and `/watch` turn its "still running" messages off and on.

## Findings

The driver is tried on [bearing](https://github.com/Yusuprozimemet/bearing), a separate project.
Cost is per merged pull request, in API list prices, against $1.86 when the same workflow is run
by hand.

| Trial | What happened | Cost |
|---|---|---|
| Day 8, level 1 | three pull requests merged unchanged, two parks, one refusal | not compared |
| Day 14, level 2 | the driver's first merge on its own, after 15 of 15 at level 1 | $1.38, over 2 |
| Day 18, aimed at level 3 | two merges on its own, then an escape took it back to level 1; no phase chained | $2.65, over 8 |
| Day 24, from the phone | a day started, steered, stopped and merged from Telegram; the phone was not enough alone | $2.38, over 3 |

The checkers, each on the worst of three runs over its known cases
([specs/agent-cases/](specs/agent-cases/)):

| Agent | What it reads | Score |
|---|---|---|
| spec-auditor | a Day's spec, before any code | names 30 of 44 known faults |
| track-reviewer | a brief, then the diff | names 14 of 21 known faults |
| reviewer | the open pull request | right verdict on 18 of 22 cases |

None of them is enough alone, which is why there are several, each from a fresh context, and why
the tests and the breaks do not depend on any of them.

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
- **Day 25:** another day of bearing ran with every command sent from the phone: four pull requests
  merged by `/merge`, $5.54 in all. The driver now said itself when it needed the maintainer, and
  the wait between steps fell to about 2.5 minutes, over the 2-minute aim. A session at the PC
  still watched the run.
- **woordjes, a new project (2026-12-27):** the first run at level 3, with the earned counts
  waived. All seven days closed in 17 hours: 41 pull requests, 35 merged by the driver. It parked
  12 times, and a script outside this repository merged the other six.

## What it has not proven

- **No phone day has run with nobody watching.** Both had a session at the PC.
- **Level 3 has never been earned.** It has run on 22 of the 28 closed Days of two projects, woordjes
  (9 of 13) and [trading-workflow](https://github.com/Yusuprozimemet/trading-workflow) (13 of 15),
  by 2 January 2027, every time on counts that were waived.
- **The samples are small.** The cost figures above stand on 2, 8 and 3 pull requests.
- **The usage limit was never met** in a trial, so the wait built for it is untested live.
- **It is not a security boundary.** The session, the driver and the maintainer share one GitHub
  account. A session that set out to merge its own pull request could, with a command the hook
  does not name. The container does not stop a session from using the network with the two
  tokens it holds.
- **An independent audit said so.** At the end of Phase 3 the security auditor's verdict was
  "Unsafe for more autonomy": acceptable as it ran, at level 1 or a watched level 2, on a pilot
  repository with nothing to steal.

The full lists are in [plan.md](plan.md), under "What this does not stop" and "Unverified".

## Try it

It needs Python (built on 3.12), the GitHub CLI, the Claude Code CLI (checked on 2.1.322) and, for
the container, Docker Desktop. The project it drives must be set up from the kit
([docs/kit.md](docs/kit.md)). It is built and run on Windows 11; CI runs on Linux.

```bash
python -m pip install -r requirements.txt
python run-steps.py preflight --project ../your-project   # is the kit all there, is the CLI right?
python run-steps.py --dry-run --project ../your-project   # print the next action, change nothing
python run-steps.py --once --project ../your-project      # one step: one session, one pull request
python run-steps.py on --project ../your-project          # run the loop
python run-steps.py status --watch                        # where it is now
python run-steps.py halt                                  # stop now, the session included
```

Start with `--dry-run`: it only reads. `driver.json` holds the rest: the project, the human-only
files, the level, the budget, and the container's image and secrets file
([docs/container.md](docs/container.md)).

## How this repository is built

This repository is itself run by hand, one day spec at a time, as the kit describes
([docs/kit.md](docs/kit.md)); the driver never drives it.

- [plan.md](plan.md) is the goal, in phases. It changes rarely.
- [specs/](specs/) holds one spec per Day. Each criterion is `new` (fails today) or `hold` (true
  today, broken on purpose once). The rules are in [specs/README.md](specs/README.md).
- [CLAUDE.md](CLAUDE.md) is the working order every session reads, and
  [docs/procedure.md](docs/procedure.md) the detail of each step.
- `python tooling/start/behaviour-index.py` prints every criterion in force with its tests.
- Set up from the kit at `393dda6` (2026-11-06).
- Kit commits the driver's contract test has passed on: `393dda6` (Day 1, #3).

Run the tests with `python tooling/gates/test-parallel.py`, one test file per process (they need
`numpy`: `python -m pip install -r requirements.txt`); CI runs the driver's tests with the same runner, in four
jobs at once, split by the seconds each file takes (`-j 1 --shard I/4`), and the dashboard's tests
(`python -m unittest discover -s dashboard/tests -t .`) in a job of its own. The style check is
`ruff check . && ruff format --check .`.
