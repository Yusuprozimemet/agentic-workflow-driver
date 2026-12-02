# How the work runs

The rules are in [`CLAUDE.md`](../CLAUDE.md) and [`specs/README.md`](../specs/README.md). This page
draws them: who does what, what triggers what, and how to start.

Three layers have to agree. [`plan.md`](../plan.md) is the goal, and changes rarely. The day specs
in [`specs/`](../specs/) are the steps. The code is where the steps land.

## Who does what

```mermaid
flowchart LR
    M["Maintainer<br/>decides and merges"]
    S["Main session (Opus 5.5)<br/>specs, briefs, review,<br/>commits and PRs"]
    PA["plan-auditor<br/>big picture:<br/>plan ↔ specs ↔ code"]
    SA["spec-auditor<br/>one day:<br/>spec ↔ code"]
    I["implementer (Opus)<br/>code and tests<br/>from a brief"]
    CI["CI on GitHub<br/>tests, checks,<br/>400-line gate"]
    D["Dashboard<br/>dashboard/build/spec-drift.py"]

    M -- "'start Day N' / 'merged'" --> S
    S -- "calls" --> PA
    S -- "calls" --> SA
    PA -- "findings, read-only" --> S
    SA -- "findings, read-only" --> S
    S -- "brief" --> I
    I -- "diff, never commits" --> S
    S -- "the brief, then the diff" --> TR["track-reviewer<br/>one track, twice:<br/>brief, then diff"]
    TR -- "findings, read-only" --> S
    S -- "PR" --> CI
    CI -- "green or red" --> M
    S -- "after each merge" --> D
    D -- "where we are" --> M
```

The auditors ([`.claude/agents/`](../.claude/agents/)) only read and report. They never edit
files or open PRs, which is what keeps them independent from the session that writes the code.
The implementer writes each track's code from a brief and never commits; the main session reviews
its diff, runs the checks, breaks the code on purpose, and opens the PR.

Before every push, the main session makes sure each test can fail; some things stop the work
instead of being patched:

```mermaid
flowchart TD
    T{"A test passes before<br/>and after the change.<br/>Has it ever been seen to fail?"}
    T -- no --> B["1. break the code on purpose<br/>2. run it, note what it said<br/>3. revert; never merge it"]
    T -- yes --> C["run the checks CI runs;<br/>read the reports, not exit codes"]
    B --> C
    C --> P["commit, then the PR"]
    P --> W{{"stop: wait for 'merged'"}}
    X["Stop and ask, do not patch:<br/>a frozen test needs an edit,<br/>anything applied needs an edit,<br/>a criterion cannot be met as written"] --> R(["record the departure;<br/>never deviate silently"])
```

## How big a change

Not every change is a day. Take the lowest rung that qualifies, and say which in the PR
([`specs/README.md`](../specs/README.md#size-of-change) has the full table).

| Rung | Branch | Qualifies | Keeps |
|---|---|---|---|
| area branch | `<area>/<slug>` | no product behaviour changes: kit tooling, docs, dashboard, CI, plan | the branch and title rules, the diff limit, a seen-red test and a `broken:` line when the PR has a check |
| short spec | `change/<slug>` | one product behaviour, one PR, no contract test, frozen file or `Replaces:` | `S-<slug>.N` criteria, seen red, breaks, `Defect` lines, the behaviour index, the replay |
| day spec | `day-NN/...` | plan work, and anything the rows above exclude | the auditors, tracks, the close, the blind relabel, the replay |

## What triggers what

```mermaid
flowchart TD
    Start(["Maintainer: 'start Day N'"]) --> Phase{"First day<br/>of a phase?"}
    Phase -- yes --> PA1["plan-auditor<br/>does this phase still add up<br/>to the plan's outcome?"]
    Phase -- no --> SA
    PA1 --> SA["spec-auditor<br/>run every check on today's code,<br/>try to break each 'hold'"]
    SA --> Fix["Main session: spec-change PR<br/>(plan-change PR if the plan is wrong);<br/>spec-auditor rechecks what the fixes rewrote"]
    Fix --> W1{{"wait: 'merged'"}}
    W1 --> Track["Main session: one track PR<br/>from fresh main"]
    Track --> W2{{"wait: 'merged'"}}
    W2 --> Dash["refresh dashboard"]
    Dash --> More{"More tracks?"}
    More -- yes --> Track
    More -- no --> Close["closing PR: tick criteria,<br/>Notes, lab notebook"]
    Close --> W3{{"wait: 'merged'"}}
    W3 --> Dash2["refresh dashboard"]
    Dash2 --> Last{"Last day<br/>of the phase?"}
    Last -- yes --> PA2["plan-auditor<br/>phase-end review<br/>(after the last phase:<br/>the three end-of-phase<br/>auditors too),<br/>then the outside<br/>review's prompt"] --> Stop(["Stop. Report.<br/>Wait for the maintainer."])
    Last -- no --> Stop
```

| Trigger | Runs | Produces |
|---|---|---|
| "start Day N", first day of a phase | plan-auditor, then spec-auditor | findings, then a spec-change or plan-change PR |
| "start Day N", any other day | spec-auditor | findings, then a spec-change PR |
| "merged" | dashboard refresh, then the next track or the closing PR | a PR, then wait |
| "merged" on a phase's last closing PR | dashboard refresh, then the plan-auditor, phase-end review, on fresh `main`, and the outside review's prompt ([`outside-review.md`](outside-review.md)) for the maintainer to give a model outside the repository | a report and a prompt; nothing starts until the maintainer says so |
| "merged" on the closing PR of Phase 3 (level 3: phases chain, the last phase `plan.md` names) | dashboard refresh, then the three end-of-phase auditors, independently, on fresh `main` | three reports for the maintainer; nothing is destroyed until they say so |
| any time, by hand | either auditor | for example "use the plan-auditor on Phase 3" |

The dashboard refresh needs no step from anyone. Every merge to `main` rebuilds the page from git and
GitHub, and from the `dashboard-data` branch for what those do not hold: the sessions' counts and the
driver's, pushed from the maintainer's machine when a session starts or ends
(`dashboard/build/publish-counts.py`), and the re-check rows, pushed after every merge by
`.github/workflows/recheck.yml`. Nothing of that is committed to `main`, the close included. With the
branch or one of its files missing, the page says so instead of drawing it.

## Starting, for someone new

1. Clone the repository and open Claude Code in it. `CLAUDE.md` and the two agents load on
   their own; there is nothing to install for them.
2. Read `plan.md`, then `specs/README.md`.
3. Run `python dashboard/build/spec-drift.py --out spec-drift.json`, or open the dashboard (https://yusuprozimemet.github.io/agentic-workflow-driver/), for the
   current day and the next step.
4. Say "start Day N". The session follows the order above and stops at every PR.

Three things to know: nothing merges without the maintainer; nothing starts after a phase ends
until they say so; an auditor's findings are advice, and the maintainer decides what becomes a PR.
