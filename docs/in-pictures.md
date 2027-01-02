# The finished project, in pictures

What `agentic-workflow-driver` is when the plan is done: its system design, architecture, data
flow and the maintainer's journey, drawn with Mermaid. Read from `main` at `1d75c7a4`
(2026-12-12); sections 2, 15 and 16, and what Telegram and Days 21 to 26 changed
in the drawings of sections 3, 4, 5 and 12, brought up to 2027-01-02. GitHub draws the diagrams; in VS Code they need a Mermaid preview extension.

This page only draws. Where it disagrees with [plan.md](../plan.md), the merged specs in
[specs/](../specs/) or the code, they win. The repository's own working order is drawn in
[docs/workflow.md](workflow.md), [docs/architecture.md](architecture.md) and
[docs/end-to-end.md](end-to-end.md); this page is about the product.

## Contents

1. [What it is](#1-what-it-is)
2. [Built and still to build](#2-built-and-still-to-build)
3. [System design: who talks to what](#3-system-design-who-talks-to-what)
4. [Architecture: the driver's parts](#4-architecture-the-drivers-parts)
5. [Trust boundaries: what a session can reach](#5-trust-boundaries-what-a-session-can-reach)
6. [The loop](#6-the-loop)
7. [Data flow: one step, end to end](#7-data-flow-one-step-end-to-end)
8. [Where the state lives](#8-where-the-state-lives)
9. [The gates a pull request passes](#9-the-gates-a-pull-request-passes)
10. [State machines: the switches, a step, a start](#10-state-machines-the-switches-a-step-a-start)
11. [Levels of autonomy](#11-levels-of-autonomy)
12. [The maintainer's journey](#12-the-maintainers-journey)
13. [How this repository is built](#13-how-this-repository-is-built)
14. [How it is measured](#14-how-it-is-measured)
15. [What the trials found](#15-what-the-trials-found)
16. [What it does not stop](#16-what-it-does-not-stop)

## 1. What it is

`run-steps.py` runs the kit's day loop on another project. It asks the project for its next step,
starts one fresh `claude -p` session for that step in a container, waits for the pull request and
its checks, has a second session review it, merges it when the level allows, and goes on. When a
step needs a person it opens an issue (a park), the phone is notified, and the run ends.

The maintainer keeps four things: `plan.md`, the gates, everything outside the repository, and the
parks. The driver holds no rule of the workflow: it reads them from the project.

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

## 2. Built and still to build

Twenty-six Days have closed by 2027-01-02. The next step `spec-drift.py` prints is "Day 27: write
its day spec".

```mermaid
timeline
    title The plan, phase by phase
    section Phase 0, the dry run, done
        Day 1 : the next step and the action, --dry-run
        Day 2 : preflight of the kit and the CLI
    section Phase 1, level 1, done
        Day 3 : config, lock, halt and clear
        Day 4 : one step, --once
        Day 5 : parks, the run's issue, STOP, off
        Day 6 : the loop, a fix resumed twice at most
        Day 7 : recovery, status
        Day 8 : the trial at level 1 (a stopping point)
    section Phase 2, level 2, done
        Day 9 : the usage limit, refusal logs
        Day 10 : the session's container
        Day 11 : heartbeat, events, status --watch
        Day 12 : the reviewer
        Day 13 : the level 2 merge
        Day 14 : the trial at level 2 (a stopping point)
    section Phase 3, level 3, done
        Day 15 : the level 2 gate by name
        Day 16 : back one level on an escape
        Day 17 : the phase-end audit and the chain
        Day 18 : the trial (a stopping point), no step ran at level 3
    section Phase 4, two gates, the driver's faults, then Telegram, done
        Day 19 : a phase's end at any step
        Day 20 : the host's git and the path check
        Day 21 : the host's own .git
        Day 22 : the driver's own faults
        Day 23 : Telegram, watch and stop
        Day 24 : Telegram, start and steer
    section Phase 5, the phone run, done
        Day 25 : the phone that says what is happening (a stopping point)
    section Phase 6, who answers a park
        Day 26 : the loop with settings, done
        Day 27 : the maintainer agent, next
```

| Part | State |
|---|---|
| Dry run, preflight, switches, one step, parks, the loop, recovery, status | built, tested, run on a real project |
| Container sessions, heartbeat and events, the reviewer, the level 2 merge | built, tested, run on a real project |
| Back one level on an escape | built, tested, seen in the Day 18 trial |
| The phase-end audit | built, tested, run on two real projects; in the Day 18 trial two phase ends ran no audit, the gap Day 19 closed |
| Level 3, phases chain | built, tested, run on two real projects, woordjes and trading-workflow, on waived counts; never earned |
| The host runs no git against a `.git` a session can write (Day 21) | built and tested; Day 21 closed (#373) |
| The driver's own faults, #374's P1 to P10 (Day 22) | built and tested; Day 22 closed (#386) |
| The Telegram remote (Days 23 to 25) | built, tested, run on a real project |
| The two merge settings (Day 26) | built and tested; no run on a real project has had either on |
| The maintainer agent for stuck sessions (Day 27) | not built |

## 3. System design: who talks to what

One script on a PC that stays on, and GitHub on the phone. No server, no database, no GitHub App.

```mermaid
flowchart LR
    subgraph Person["The maintainer"]
        PC["At the PC<br/>on, off, halt, clear, raise, status, listen"]
        PHONE["On the phone<br/>GitHub app: merge, close a park, open STOP"]
        TG["Telegram bot<br/>on, status, stop, merge, note"]
    end

    subgraph Host["The PC that stays on"]
        DRV["Driver<br/>run-steps.py and driver/"]
        STATE[("State folder<br/>run log, lock, halt file,<br/>heartbeat, session events")]
        CHK[("Project checkout<br/>for example ../bearing")]
        subgraph Box["Docker container, one per session"]
            SES["Step session<br/>claude -p, one step, one PR"]
            REV["Reviewer session<br/>read-only"]
            AUD["Plan-auditor session<br/>at a phase's end"]
        end
    end

    subgraph GH["GitHub"]
        REPO[("Project repository<br/>branches, pull requests")]
        CI["CI<br/>required checks, evidence.yml"]
        ISS["Issues<br/>the run's issue, parked, STOP"]
    end

    API["Claude<br/>through the Claude Code CLI"]

    PC -->|"switches"| DRV
    PHONE -->|"merge, close, STOP"| GH
    TG -->|"commands, mirrored to the run's issue"| DRV
    DRV <-->|"reads and writes"| STATE
    DRV -->|"docker run, the step on stdin"| Box
    Box -->|"events on stdout, one JSON line each"| DRV
    SES -->|"edits, commits"| CHK
    SES -->|"push, open the PR"| REPO
    REV -->|"reads the PR"| REPO
    Box -->|"model calls"| API
    REPO --> CI
    DRV -->|"gh: checks, merge, evidence run"| REPO
    DRV <-->|"gh: parks, heartbeat comment, poll for STOP"| ISS
    ISS -->|"notification"| PHONE
```

## 4. Architecture: the driver's parts

`run-steps.py` is the entry point; everything else is in [driver/](../driver/), on the plain
standard library. The decision is pure (no I/O), each read of the outside world is one call that parks when it
fails, and every act is written to the run log before it happens.

```mermaid
flowchart TB
    CLI["run-steps.py<br/>--dry-run, --once, on, off, halt, clear, raise,<br/>status, listen, preflight, live-check"]

    subgraph Decide["Decide: pure, no I/O"]
        STEPS["steps.py<br/>the kind of each next-step sentence,<br/>a phase's end from the run order"]
        DEC["decide.py<br/>start, wait, or park with its reason"]
    end

    subgraph Act["Act"]
        ONCE["once.py<br/>one step's checks in order,<br/>then one session; its parts are<br/>checks, start, session, limits,<br/>parks and phone .py"]
        LOOP["loop.py<br/>poll the PR's checks, resume a fix<br/>twice at most, merge, go on; its parts are<br/>night, switchread, fixes, level2<br/>and escapes .py"]
        REVIEW["review.py<br/>the reviewer session and its verdict"]
        AUDIT["audit.py<br/>the plan-auditor at a phase's end"]
        SW["switches.py<br/>halt, clear, raise, off"]
        STAT["status.py<br/>where the driver is, --watch"]
        LIS["listen.py<br/>an /on from the phone starts on,<br/>read while no driver runs"]
    end

    subgraph Edges["Read and write the outside world"]
        GHM["github.py<br/>PRs, checks, protection, merge, evidence run"]
        ISSM["issues.py<br/>parks, the run's issue, STOP"]
        HG["hostgit.py, boxgit.py, tree.py<br/>the checkout's git, in a container<br/>when the sessions are; the host's, hooks off"]
        BOX["box.py, containers.py<br/>the docker run command, the write probe,<br/>each container named and bounded"]
        TEL["telegram.py, notify.py<br/>the bot's commands and buttons,<br/>the short messages to the phone"]
        STREAM["stream.py<br/>the session's stream-json events"]
        PRE["preflight.py, livecheck.py<br/>the kit, the CLI, Docker, the image"]
        HOME["home.py<br/>the driver's own repository is clean<br/>and at the commit it started from"]
    end

    subgraph Keep["State on disk"]
        CFG["config.py<br/>driver.json"]
        LOCK["lock.py<br/>one driver at a time"]
        RUNLOG["runlog.py<br/>run.jsonl, fsynced line by line"]
        SWLOG["switchlog.py<br/>switches.jsonl, the level in force"]
        SET["settings.py<br/>the settings file each session gets"]
    end

    subgraph InSession["Given to each session, from the driver's folder"]
        HOOKS["hooks/<br/>guard.py, halt.py, readonly.py, probe.py"]
        RULES["rules/<br/>session.md, reviewer.md"]
        IMG["docker/Dockerfile<br/>Claude Code, python, git, gh"]
    end

    CLI --> ONCE & LOOP & SW & STAT & LIS
    LIS --> LOOP & TEL
    ONCE --> DEC --> STEPS
    LOOP --> ONCE
    LOOP --> REVIEW & AUDIT
    ONCE & LOOP --> GHM & ISSM & HG & BOX & TEL & STREAM & PRE & HOME
    ONCE & LOOP & SW & STAT --> CFG & LOCK & RUNLOG & SWLOG
    ONCE --> SET --> HOOKS
    BOX --> IMG
    REVIEW --> RULES
```

What each hook refuses, in a session the driver started:

| Hook | Refuses |
|---|---|
| `guard.py` | a merge of a pull request, a push to `main`, a command that names the driver's folder, an edit inside it |
| `halt.py` | every tool call while the halt file exists, subagents included |
| `readonly.py` | for the reviewer only: any `git` or `gh` call that is not a read |
| `probe.py` | not a hook: run in the container before each session to see that the driver's folder cannot be written and the project can |

The hooks read the command, not what a program does. Docker's read-only mounts are what prevent a
write; the hooks refuse and log.

## 5. Trust boundaries: what a session can reach

A session reaches what the driver mounts, and nothing else.

```mermaid
flowchart LR
    subgraph HostOnly["On the host only, never mounted"]
        DFOLDER["The driver's folder<br/>its code, driver.json, .git"]
        SECFILE["The secrets file<br/>outside both repositories"]
        PROFILE["The maintainer's profile,<br/>~/.claude, gh login"]
        SOCK["The Docker socket"]
        BOT["The Telegram bot's token"]
    end

    subgraph Container["The session's container, never privileged"]
        WORK["/work<br/>the project's checkout"]
        RO["hooks, rules, settings file,<br/>state folder with the halt file"]
        REF["state/refusals<br/>the hooks' log"]
        CCFG["CLAUDE_CONFIG_DIR<br/>the session's transcripts"]
        ENV["two secrets as environment variables<br/>GH_TOKEN, a Claude Code token"]
    end

    DFOLDER -->|"read-only mount"| RO
    DFOLDER -->|"writable mount"| REF
    DFOLDER -->|"writable mount"| CCFG
    SECFILE -->|"--env-file"| ENV
    CHKOUT[("The project's checkout<br/>on the host")] -->|"writable mount"| WORK
```

The two secrets are the weak point by design: a fine-grained token that can push and open pull
requests on the trial's repository, and a long-lived Claude Code token. A session could send
either out over the network ([section 16](#16-what-it-does-not-stop)).

## 6. The loop

```mermaid
flowchart TD
    P(["The maintainer writes plan.md"]) --> N["Driver: the project's spec-drift.py<br/>prints the next step"]
    N --> Q{"A stopping point, a phase's end<br/>at levels 1 and 2, or every Day done?"}
    Q -- yes --> H
    Q -- no --> W{"Tree clean, and brought to main<br/>equal to origin/main?"}
    W -- no --> H
    W -- yes --> S["New session: claude -p<br/>does that one step,<br/>opens one PR, stops"]
    S --> R{"A PR on GitHub for the step's branch,<br/>PARK, or neither?"}
    R -- "PARK or neither" --> H
    R -- PR --> C{"Required checks green,<br/>reviewer has no blocker?"}
    C -- "no, twice at most" --> F["Driver resumes that step's session<br/>with the failing check's lines"]
    F --> C
    C -- "still no" --> H
    C -- yes --> T{"Touches plan.md, or parks<br/>with no merge setting for it:<br/>a human-only file, Oversized?"}
    T -- yes --> H
    T -- no --> L{"Level 2 or 3?"}
    L -- "level 1" --> MM["The maintainer merges<br/>from the phone"]
    L -- yes --> M["Driver merges<br/>the commit it checked"]
    MM --> E
    M --> E["Driver: evidence run after a close,<br/>pull main"]
    E --> N
    H{{"Park: open an issue,<br/>the phone is notified,<br/>the run stops"}} --> A(["The maintainer answers: merges,<br/>edits plan.md, or closes the issue"])
    A --> N
```

## 7. Data flow: one step, end to end

What moves, and where it is written. The run log's line is written and flushed before the session
starts, so a crash always leaves a line that says a session may exist.

```mermaid
sequenceDiagram
    autonumber
    actor M as Maintainer
    participant D as Driver on the host
    participant L as State folder
    participant P as Project checkout
    participant X as Session in the container
    participant G as GitHub
    participant V as Reviewer session

    M->>D: python run-steps.py on
    D->>L: take the lock, read the halt file and the run log
    D->>G: open issues (STOP, parked), open pull requests
    D->>P: run scripts/spec-drift.py --out
    P-->>D: JSON with now.next_step, order, each Day's phase and status
    D->>D: decide, with no I/O, to start, wait or park
    D->>L: run.jsonl start line with the step, branch prefix and session id
    D->>L: write the settings file naming the hooks by absolute path
    D->>X: docker run, the step's prompt on stdin
    loop every tool call
        X->>X: halt.py and guard.py decide, a refusal is logged
    end
    X->>P: edit, test, commit on the step's branch
    X->>G: push, open one pull request
    X-->>D: stream-json events, the result event last
    D->>L: events.jsonl per session, heartbeat.json, cost and refusals
    loop every poll, 30 seconds by default
        D->>L: halt file first
        D->>G: issues next (STOP halts, the run's issue closed stops), then the checks
        D->>G: edit the heartbeat comment on the run's issue
    end
    alt checks red
        D->>X: resume the same session with the failing lines, twice at most
    else checks green
        D->>V: start the reviewer on the pull request
        V-->>D: verdict, blocker or none
        D->>G: the PR's files against the human-only list
        D->>D: the driver's own repository still clean and unmoved
        D->>G: gh pr merge --match-head-commit (level 2)
    end
    opt the step was a close
        D->>G: the evidence.yml run on the merge commit
    end
    D->>P: fetch, switch to main, fast-forward only
    D->>D: next step, or park and stop
```

## 8. Where the state lives

No database. Git and GitHub hold what happened; the state folder holds only what they cannot. The
driver decides from git and GitHub first, and a lost or torn log makes it park, not guess.

```mermaid
flowchart TB
    subgraph Truth["Decides: git and GitHub"]
        BR["branches<br/>day-NN/spec-*, track-*, close-the-day"]
        PRS["pull requests<br/>found by branch and author"]
        MRG["merges and the evidence run"]
        ISSUES["issues<br/>the run's, parked, STOP"]
    end

    subgraph StateDir["Records: the driver's state folder, uncommitted"]
        RUN["run.jsonl<br/>start, pid, end, fix, park, merge, review lines"]
        SWI["switches.jsonl<br/>on, off, halt, clear, level"]
        LCK["lock<br/>the driver's process and start time"]
        HALT["halt<br/>a plain file: its existence is the stop"]
        HB["heartbeat.json<br/>overwritten at each poll"]
        EVT["sessions/*.events.jsonl<br/>each event's time and kind"]
        SETT["settings.json, container-settings.json<br/>written afresh per session"]
        REFU["refusals/hooks.jsonl<br/>each call a hook refused"]
        LIVE["live-checked.txt<br/>the CLI versions the tests passed on"]
        CC["claude/<br/>the sessions' transcripts"]
    end

    CFGJ["driver.json, committed<br/>project, human_only, budget_usd,<br/>steps_per_night, level, review,<br/>container_image, waived_checks,<br/>waive_earned_counts,<br/>resume_after_restart,<br/>merge_oversized, merge_protected"]

    Truth -->|"read at every start"| START{"The start table,<br/>first row that applies"}
    RUN -->|"only: a step's session id,<br/>its fixes, a session that may live"| START
    LCK --> START
    HALT --> START
    CFGJ --> START
    SWI -->|"the level in force"| START
```

## 9. The gates a pull request passes

Four rings. The first two and the evidence run belong to the project's workflow and exist in
manual mode too; the driver adds the third, and reads the escapes and the audit in the fourth.
A check a project does not have is waived by name in `driver.json` (for bearing, "A track's
breaks replay"), and `on` prints each waived check.

```mermaid
flowchart LR
    subgraph R1["Ring 1: in the step session, before the push"]
        A1["new tests seen red on main"]
        A2["track-reviewer on the brief,<br/>then on the diff"]
        A3["each check broken on purpose once"]
        A4["the tests the change touches, then<br/>pre-push: style, names, links,<br/>diff under 400 lines"]
        A1 --> A2 --> A3 --> A4
    end

    subgraph R2["Ring 2: CI on the pull request, required by name"]
        B1["Description uses the template"]
        B2["Diff stays reviewable"]
        B3["Branch, title, commits and Jira keys agree"]
        B4["Frozen files stay unedited"]
        B5["Criteria keep their wording"]
        B6["Track tests seen red"]
        B7["A track's breaks replay"]
        B8["Dashboard metric tests gate"]
        B9["A closed day's evidence replays"]
        B10["the project's own tests"]
    end

    subgraph R3["Ring 3: the driver, before a level 2 merge"]
        C1["main requires a PR, no bypass,<br/>each kit check by name<br/>less waived_checks"]
        C2["reviewer: no blocker"]
        C3["path check: every file and a rename's<br/>old path against human_only,<br/>less the files in merge_protected"]
        C4["no Oversized line,<br/>unless merge_oversized"]
        C5["the driver's own repository unmoved"]
        C6["merge only the head commit it checked"]
        C1 --> C2 --> C3 --> C4 --> C5 --> C6
    end

    subgraph R4["Ring 4: after the merge"]
        D1["the evidence.yml run on a close's merge commit"]
        D2["escapes read after each close:<br/>one level down"]
        D3["the phase-end audit parks<br/>with the plan-auditor's report"]
    end

    R1 --> R2 --> R3 --> R4
    R2 -. "red twice" .-> PARK{{"Park"}}
    R3 -. "any no" .-> PARK
    R4 -. "failed, missing or pending" .-> PARK
```

## 10. State machines: the switches, a step, a start

**The switches.** Two, both the maintainer's: the mode, and the emergency stop.

```mermaid
stateDiagram-v2
    [*] --> Manual
    Manual --> Driver: on
    Driver --> Manual: off, after the current step
    Driver --> Parked: the driver parks
    Parked --> Driver: the maintainer closes the issue, then on
    Parked --> Manual: off
    Driver --> Halted: halt, now
    Parked --> Halted: halt, now
    Halted --> Manual: clear, at the PC only
```

A halt writes the halt file (every tool call is refused from then on), kills the driver's process
tree and the session's container, merges nothing, and reports on the run's issue. It is sticky and
it undoes nothing.

**One step.**

```mermaid
stateDiagram-v2
    [*] --> Decided: the next step is a known sentence
    Decided --> Logged: start line written and flushed
    Logged --> Running: the session starts in its container
    Running --> PrOpen: a PR exists on the step's branch
    Running --> Parked: PARK line, no PR, a crash, the budget passed
    Running --> Waiting: the usage limit, reset within limit-hours
    Waiting --> Running: the same session resumed
    PrOpen --> Fixing: a required check is red
    Fixing --> PrOpen: the same session resumed, twice at most
    Fixing --> Parked: still red
    PrOpen --> Reviewed: checks green
    Reviewed --> Parked: a blocker, or a human-only file or Oversized that no setting covers
    Reviewed --> AwaitingMerge: level 1
    Reviewed --> Merged: level 2, the driver merges
    AwaitingMerge --> Merged: the maintainer merges
    Merged --> EvidenceChecked: after a close
    EvidenceChecked --> Parked: failed, missing or pending
    Merged --> [*]: main pulled, next step
    EvidenceChecked --> [*]: main pulled, next step
    Parked --> [*]: the run stops
```

**Every start is the same start.** `on`, a restart after a crash and the answer to a park all read
this from the top; the first row that applies decides.

```mermaid
flowchart TD
    S(["on"]) --> A{"The halt file, or an open<br/>STOP issue from the maintainer?"}
    A -- yes --> A1["Nothing: halted until clear"]
    A -- no --> B{"A live process or a running container<br/>of a session the log names?"}
    B -- yes --> B1["Start nothing; when it stops,<br/>read the table again"]
    B -- no --> C{"An open parked issue<br/>of the driver's own?"}
    C -- yes --> C1["Wait for the maintainer to close it"]
    C -- no --> D{"An open pull request<br/>from the maintainer's account?"}
    D -- yes --> D1["Wait on its checks and its merge;<br/>no session"]
    D -- no --> E{"Uncommitted changes<br/>in the project?"}
    E -- yes --> E1["Park with the paths, the branch,<br/>the last commit, the session id"]
    E -- no --> F{"A branch of the next step<br/>with no pull request?"}
    F -- yes --> F1["Park: unfinished work"]
    F -- no --> G{"A clean tree<br/>on another branch?"}
    G -- yes --> G1["switch main, merge --ff-only;<br/>park if either refuses"]
    G -- no --> H["Clean, on main equal to origin/main:<br/>start the step"]
    G1 --> H
```

The driver's git never runs `reset`, a checkout of a path, `clean`, `stash`, `branch -D`, a forced
push or the deletion of a branch. What a crash left in the tree stays until the maintainer decides.

## 11. Levels of autonomy

Earned one level at a time, and lost the same way.

```mermaid
flowchart LR
    L0["Level 0<br/>manual mode:<br/>the maintainer starts each step,<br/>merges, says merged"]
    L1["Level 1<br/>the driver starts steps;<br/>the maintainer merges<br/>from the phone"]
    L2["Level 2<br/>the driver also merges a PR<br/>that passes every gate and<br/>touches no human-only file<br/>but those merge_protected lists"]
    L3["Level 3<br/>the driver also starts the next phase<br/>when the plan-auditor's verdict<br/>is no plan change"]

    L0 -->|"the driver exists, its dry run names<br/>the step; auto mode; a scoped token"| L1
    L1 -->|"15 PRs in a row merged unchanged,<br/>from container sessions; main requires<br/>a PR, no bypass, the kit's checks by name"| L2
    L2 -->|"two phases in a row at level 2 with<br/>no escape, no merge by hand,<br/>no step at level 1"| L3

    L3 -.->|"an escape"| L2
    L2 -.->|"an escape"| L1
    L1 -.->|"raise, at the PC only"| L2
```

An escape is a Defect line found at the close, by the dashboard or in a Day's review, or a failed
evidence replay after a merge. The driver reads the project's escapes after each close and runs one
level lower from the next step, until the maintainer runs `raise`.

## 12. The maintainer's journey

Scores are how much of the maintainer's attention a moment costs: 5 is none, 1 is a conversation
at the PC.

```mermaid
journey
    title A day of the project at level 2, for the maintainer
    section Before, at the PC
      Write plan.md and the Day's spec: 2: Maintainer
      Run preflight and live-check: 4: Maintainer
      Run on: 5: Maintainer
    section While it runs, away
      Steps run, one session each: 5: Driver
      Glance at the heartbeat comment: 4: Maintainer
      A green PR merges by itself: 5: Driver
    section A park
      The phone shows a parked issue: 3: Driver, Maintainer
      Read the reason and the PR: 3: Maintainer
      Merge or edit, close the issue: 3: Maintainer
      Run on again: 4: Maintainer
    section Something looks wrong
      Open a STOP issue from the phone: 4: Maintainer
      Read the halt's report: 3: Maintainer
      Look, then clear at the PC: 2: Maintainer
    section A phase's end
      The driver parks with the audit's report: 4: Driver
      Read the report, sample PRs: 2: Maintainer
      Change plan.md or lift the stop: 2: Maintainer
```

A park, from the phone:

```mermaid
sequenceDiagram
    actor M as Maintainer, on the phone
    participant G as GitHub
    participant D as Driver
    participant X as Step session

    X-->>D: last line is PARK with its reason
    D->>G: open an issue labelled parked, or comment on the open one
    D->>D: release the lock, stop
    G-->>M: notification
    M->>G: read the issue and the pull request
    alt the answer is a merge or an edit
        M->>G: merge, or push the change
    else it needs a conversation
        M->>M: open VS Code on the PC, work in manual mode
    end
    M->>G: close the issue
    Note over M,D: closing means go on, it is not an instruction, and nothing restarts by itself
    M->>D: python run-steps.py on
    D->>G: read the start table from the top
```

What each place can do:

| | At the PC | GitHub on the phone | Telegram |
|---|---|---|---|
| Turn the driver on | `on` | | `/on`, with `listen` running at the PC |
| Stop after the current step | `off` | close the run's issue | |
| Stop everything now | `halt` | an issue whose title starts with `STOP` | `/stop` (Day 23) |
| Where am I | `status`, `status --watch` | the run's issue and its heartbeat comment | `/status`; `/watch` and `/quiet` turn its "still running" messages on and off |
| Leave a note | | | `/note` |
| Answer a park | close the issue | close the issue | buttons (Day 24) |
| Merge | | the GitHub app | `/merge`, counted as the maintainer's (Day 24) |
| Raise the level, clear a halt | `raise`, `clear` | never | never |

## 13. How this repository is built

The driver is itself built by the workflow it runs, by hand, one Day at a time. The driver never
drives its own repository.

```mermaid
flowchart LR
    subgraph Layers["Three layers that must agree"]
        PLAN["plan.md<br/>the goal: phases,<br/>stopping points, commitments"]
        SPEC["specs/day-NN-*.md<br/>criteria tagged new or hold,<br/>each with a Plan line"]
        CODE["code on main"]
        PLAN --> SPEC --> CODE
    end

    subgraph Day["One Day"]
        AUD["spec-auditor reads the spec<br/>against today's code"]
        SC["spec-change PR"]
        TR["one PR per track:<br/>brief, track-reviewer, implementer,<br/>seen red, diff review, breaks"]
        CL["closing PR:<br/>ticks with evidence, Notes,<br/>lab notebook, break manifest"]
        EV["evidence.yml replays the Day on main"]
        AUD --> SC --> TR --> CL --> EV
    end

    subgraph Agents["Agents, each with a fresh context"]
        PA["plan-auditor"]
        SA["spec-auditor"]
        TRV["track-reviewer"]
        IM["implementer<br/>the only one that writes code,<br/>never commits"]
        DR["defect-rater<br/>blind relabel at a phase's last close"]
        EOP["three end-of-phase auditors"]
    end

    SPEC --> AUD
    EV --> CODE
    Agents -. "advice, read-only" .-> Day
    MAINT["Maintainer<br/>says start Day N and merged;<br/>nothing merges without them"] --> Day
```

A criterion's life, from draft to in force:

```mermaid
stateDiagram-v2
    [*] --> Drafted
    Drafted --> Audited: the spec-auditor runs its check
    Audited --> Drafted: wrong or cannot fail
    Audited --> New: fails on today's code
    Audited --> Hold: true today, must stay true
    New --> SeenRed: fails on main before its code
    SeenRed --> Green: the track lands
    Hold --> Broken: broken on purpose once
    Broken --> Green: code put back
    Green --> Ticked: the closing PR, with evidence
    Ticked --> Replayed: evidence replay at the closing commit
    Replayed --> InForce: the behaviour index lists it
    InForce --> Replaced: a later Replaces line
    Replaced --> [*]
```

## 14. How it is measured

Every merge to `main` rebuilds the public
[dashboard](https://yusuprozimemet.github.io/agentic-workflow-driver/) from git and GitHub. What
those cannot hold lives on the `dashboard-data` branch, never on `main`.

```mermaid
flowchart LR
    subgraph Src["Where facts are made"]
        GIT["git, main<br/>plan, specs, breaks, code, tests"]
        GHS["GitHub<br/>pull requests, workflow runs, issues"]
        LOCAL["The maintainer's machine<br/>transcripts, refusal logs,<br/>the driver's run log"]
        HAND["Hand-kept tables<br/>user stories, promises, file stations"]
    end

    subgraph Col["Collection"]
        HK["session start and stop hooks"]
        TU["token-usage.py"]
        DRN["driver-runs.py"]
        RC["recheck.yml<br/>replays recorded breaks"]
        PUB["publish-counts.py"]
    end

    DD[("dashboard-data branch<br/>sessions, tokens, refusals,<br/>driver runs, replay history")]

    subgraph Build["dashboard.yml, on every merge"]
        SD["spec-drift.py"]
        SOURCES["pipeline/sources<br/>git, GitHub, specs, hand-offs, plan"]
        COUNTS["pipeline/counts<br/>metrics, score, one module per view"]
        PAGEB["pipeline/build<br/>one-file page: HTML, CSS, JS, data"]
        SD --> SOURCES --> COUNTS --> PAGEB
    end

    OUT1["spec-drift.json<br/>now.next_step and about 50 more keys"]
    OUT2[("GitHub Pages<br/>the dashboard")]

    LOCAL --> HK --> TU & DRN --> PUB --> DD
    RC --> DD
    GIT & GHS & HAND --> SD
    DD --> SD
    PAGEB --> OUT1 & OUT2
    OUT1 ==>|"the next step"| WHO["The maintainer, or the driver"]
    OUT2 ==>|"where we are"| WHO
```

The driver reads the same shape from the project it drives: that project's own
`scripts/spec-drift.py --out`, whose `now.next_step` is the sentence the driver acts on.

## 15. What the trials found

The trials of Days 8 to 25 ran on another project, bearing; the runs at level 3 on two more, woordjes
and trading-workflow. The yardstick is the kit's baseline from manual
mode: $1.86 and 34.4 replies per merged pull request. Dollars are API list prices, not a bill.

| Trial | What ran | Result |
|---|---|---|
| Day 8, level 1 | one Day of bearing; the maintainer merged | 3 pull requests merged unchanged, 2 parks, 1 refusal, the evidence replay green |
| Day 14, level 2 | the driver's first own merge (bearing #154), after 15 merges at level 1 in the container | $1.38 per merged pull request against $1.86, the reviewer included, but over 2 pull requests, one merged by hand |
| Day 18, level 3 | one phase at level 2, two merges by the driver (#174, #175) | did not reach level 3: an escape took it back to level 1, as built, and it chained no phase; $2.65 against $1.86 and 58.9 replies against 34.4, over 8 pull requests |
| Day 24, from the phone | one Day of bearing; the maintainer merged three pull requests by `/merge` | $2.38 per merged pull request against $1.86; a session at the PC told the maintainer when to act |
| Day 25, from the phone | one more Day of bearing; four pull requests merged by `/merge` | $5.54 in all; the driver said itself when it needed the maintainer; the wait between steps about 2.5 minutes, over the 2-minute aim |
| Level 3 on woordjes, from 2026-12-27 | 9 of its 13 closed Days at level 3, on waived counts | two phase ends chained; over the 13 Days, escapes took it back one level four times |
| Level 3 on trading-workflow, from 2026-12-29 | 13 of its 15 closed Days at level 3, on waived counts | two phase ends chained; over the 15 Days, escapes took it back one level three times |

Level 3 has run on 22 of the 28 closed Days of those two projects by 2027-01-02, and no project has
earned it ([plan.md](../plan.md), "Levels").

The checking agents are measured too, on known cases, worst of three runs: the driver's reviewer
gave the right verdict on 18 of the 22 cases then on file (the count recorded in
[specs/agent-cases/reviewer.json](../specs/agent-cases/reviewer.json)); the spec-auditor named 30 of
44 known faults and the track-reviewer 14 of 21. No single checker is enough alone, which is why a pull request passes four
rings.

## 16. What it does not stop

From [plan.md](../plan.md), "What this does not stop", and the Phase 3 end audit (2026-12-10), whose
security verdict was "Unsafe for more autonomy": acceptable as it ran, at level 1 or a watched
level 2, on a pilot repository with nothing to steal.

```mermaid
flowchart TB
    subgraph Holds["Held today"]
        H1["A write to the driver's folder, its hooks<br/>or the halt file: Docker refuses it"]
        H2["A red merge, a push to main,<br/>an edit to .github/workflows:<br/>GitHub refuses it, with bypass off"]
        H3["A green PR that edits a gate:<br/>the driver's path check parks it,<br/>unless merge_protected lists the file"]
        H4["A hook or core.fsmonitor in the checkout's<br/>.git run by the host's git: off since Day 20"]
        H5["A key of the checkout's .git/config, or the project's<br/>spec-drift.py, run on the host: in the container<br/>since Day 21, when the sessions are"]
    end

    subgraph Open["Not stopped"]
        O1["A session sends out one of its<br/>two secrets over the network"]
        O2["A session merges its own PR through<br/>GitHub's API, which the hook's pattern<br/>does not name"]
        O3["A session opens or closes issues<br/>with the shared account: a park's answer<br/>or a STOP closed within the poll"]
        O4["A PR changes the script of the check<br/>that judges it; only the path check stands"]
        O5["A PR weakens a gate whose file<br/>merge_protected lists: no person is asked"]
    end

    FIX1["A second identity with a required approval:<br/>the dropped plan, not needed for a pilot"] -.->|"would close"| O2 & O3
```
