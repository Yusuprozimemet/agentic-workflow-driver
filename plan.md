# agentic-workflow-driver plan: a driver runs the days, the maintainer owns the plan

<!-- plan.md says what and why; the day specs in specs/ say how. It changes only in a
plan-change PR, and only when "Stopping points" allows it. -->

Written 2026-11-06 in the [kit](https://github.com/Yusuprozimemet/agentic-workflow-kit) as
`kit/automation-plan.md`, and moved here when this repository was set up from the kit at
`393dda6`. It replaces the plan the kit reverted in `de61820` (its PR #104): no GitHub App, no
CODEOWNERS, and at first no container; from Day 10 each session runs in one ("Course
corrections"). One script on a PC that stays on, and GitHub on the phone. The script has a
repository of its own ("Where the driver lives"); the kit is not changed for it.

## Short answer

**Can the human leave the loop?** The day loop, yes. Four things, no.

The day loop is already mechanical: `scripts/spec-drift.py` prints the next step, the agents do
it, CI judges it. What the maintainer does inside it today is type "start Day N", press merge,
type "merged" and open a new session. A script can do all four.

What stays with the maintainer:

1. **`plan.md`**: writing it, changing it, and lifting each stopping point it names.
2. **The gates**: CI, hooks, `CLAUDE.md`, the scripts, branch protection. An agent that merges
   its own work and can edit the checks has no checks. One exception, file by file and off by
   default: "What to build", item 12.
3. **Everything outside the repository**: accounts, tokens, secrets, spending limits, deploys,
   anything that destroys a resource.
4. **Parks**: a step the agent could not finish or would not decide. From Phase 6 the maintainer
   may hand two kinds to a setting and one to an agent, all off by default ("What to build",
   items 12 and 13).

So the human moves from every pull request to the plan, the parks and a report. That is out of
the loop, not out of the responsibility.

**Can an agent start a new session by itself?** Not from inside a session, and it does not need
to. Each `claude -p "<prompt>"` call is a new session with an empty context. A driver script that
calls it once per step gives "one session per step" for free, and `scripts/step-guard.py` never
fires because nobody types "merged".

## Two modes, one workflow

The driver is a second way to run the same workflow, not a replacement. With the driver not
running, everything works as today: the maintainer starts each step, merges and says "merged".

| | Manual mode (today) | Driver mode (opt-in) |
|---|---|---|
| Started by | "start Day N" in a session | `python run-steps.py on` |
| Who plays the maintainer inside a day | the maintainer | the driver |
| Rules a session follows | `CLAUDE.md` | the same `CLAUDE.md`, plus the `PARK:` line |
| Merge | the maintainer | the driver (level 2), never a session |
| After a merge | a new session, or `/compact` | always a new session |
| step-guard, the other hooks, CI | as today | as today |

- A step session does the same work in both modes: one step, one PR, then it stops. Only who
  starts it and who merges differ.
- What the driver adds applies only to sessions it starts (it passes its hooks and rules to each
  one from its own folder): the
  merge refusal, the `PARK:` line, lessons as a hand-off. A manual session sees none of it.
- The state is in git and on GitHub, so the mode can change at any step boundary: stop the
  driver and go on by hand, or start it in the middle of a day. A park is exactly that switch.
- Never both at once on one repository: the driver holds a lock file while it runs and refuses
  to start while a manual session's branch is unmerged.
- One thing changes manual mode too, on a project that goes to level 2: `main` there requires a
  pull request and allows no bypass ("Decisions for the maintainer"). Manual mode already merges
  only by PR.

## Where the driver lives

Decided 2026-11-06: the driver has a repository of its own. The kit stays the source of the
workflow's rules, and the driver holds none of them. It reads the order of a day from the
project's `CLAUDE.md` and the next step from the project's `scripts/spec-drift.py`, and adds only
what an unattended run needs: the switches, the parks, the merge.

- **The driver's repository is a project like bearing**: set up from the kit, with this document
  as the base of its `plan.md`, built by hand one day spec at a time. The driver never drives its
  own repository. Its folders are to leave the kit's layout (Course corrections, 2026-12-02).
- **A project needs no change to be driven.** The driver passes its hooks with
  `claude --settings <its file>` and its rules with `--append-system-prompt-file`, both from its
  own folder. Nothing of the driver is in a project's `.claude/`, so a manual session never loads
  any of it.
- **Its hooks are named by absolute path.** In a session the driver starts,
  `CLAUDE_PROJECT_DIR` is the project's folder, not the driver's, so a hook command cannot find
  the driver's scripts through it. Before each session the driver writes its settings file into
  its own state folder, uncommitted and ignored by git, with each hook's script and the halt file
  named in full; the check of its own repository ("What the separate folder protects") does not
  see it, and the next session's file is written afresh.
- **Checked on Claude Code 2.1.170** (2026-11-06, `claude -p` in a scratch project with a hook
  of its own): hooks from `--settings` are added to the project's, not put in their place. Both
  fired on the same call, with the same event and matcher, and inside a subagent. A `--settings`
  hook that exits 2 while a halt file exists refused the call, and the command did not run.
  `--strict-mcp-config` was accepted without a config, and a session started with `--agent`
  gave its hooks the agent's name. Repeated on 2.1.322 (`live-check`) before the Day 8 trial,
  which ran on that version.
- **The driver does depend on the kit**: on the sentence `next_step()` returns, the `--out`
  JSON, the branch names and more. "What the driver needs from the kit" lists them, and what
  happens on a project whose kit says them differently.

**What the separate folder protects, and what it does not.**

- It keeps the driver out of the project's pull requests and out of the tree a step session
  works in. No PR can change it, and neither can a checkout or an uncommitted edit in the project.
- It does not keep a session out, until Day 10's container. A step session on the PC runs under
  the same Windows account as the driver, and that account can write the driver's script, its settings file and hooks, the halt
  file and the run log, and can read the stored token. A hook limits the tools; it does not
  change what the account may do.
- **Level 1 refuses and detects; it does not prevent.** A hook from the driver's settings
  refuses Edit and Write under the driver's folder and a shell command that names it. Like
  `auditor-guard.py` it reads the command, not what a program does. Before each step, and at
  level 2 before each merge, the driver checks that its own repository is clean and at the commit
  it started from, and halts on a difference. A session that changed a hook had that hook off for
  the rest of its own run; the check finds it afterwards.

What would prevent it:

| Isolation | What it stops | What it costs |
|---|---|---|
| A second Windows account for the sessions: a standard user with read and execute but no write on the driver's folder (`icacls`), and write only on the project's checkout | edits to the driver, its hooks and the halt file; reading the maintainer's other files and logins | that account's own Claude and `gh` logins; the driver starts each session as another user and must be able to kill it |
| A container or VM with only the project's checkout inside, the driver outside | the same, and everything else on the PC | the setup of the dropped plan |

Neither stops a session from using the token it holds ("What this does not stop"). Which one,
and when, is in "Decisions for the maintainer": the container, chosen 2026-11-11 ("Course
corrections"). Docker Desktop was already on the PC, so most of that row's cost was paid.

**The session's container.** From Day 10, every session the driver starts on the trial's
project runs in it, at level 1 too: the 15 pull requests level 2 needs are counted from
container sessions only, so the merge is never switched on for a setup that has not earned it
(the 3 of 15 from the Day 8 trial ran on the PC and do not count). Outside the trial, `driver.json`
may still run sessions on the PC, at level 1 only. The driver runs each session's `claude -p`
with `docker run -i --rm --name <a name from the session's id>`, from an image the driver's
repository builds: Claude Code at the live-checked version, Python under the name `python` (the
kit's hooks call it so), git, `gh`, and the project's test tools. The step still goes in on
standard input and its events come out on standard output, one JSON line each (`stream-json`). What the session can reach is
what the driver mounts, and nothing else:

- the project's checkout, writable: the one tree a step edits;
- the driver's hooks, its rules and the settings file it wrote (which names the hooks by their
  paths in the container), and the state folder with the halt file, read-only: Docker refuses a
  write there, not a hook;
- `<state>/refusals`, writable, for the hooks' log (Day 9);
- a Claude Code folder of the driver's state, writable, as the session's `CLAUDE_CONFIG_DIR`: its
  transcripts, which the usage limit, the cost and the close's `token-usage.py` are read from;
- two secrets, as environment variables from a file the maintainer keeps outside both
  repositories (`--env-file`; never on the command line, in the run log or in a mount): the
  fine-grained token as `GH_TOKEN`, and a Claude Code token (`claude setup-token`) for a headless
  login. The second is long-lived and spends the maintainer's subscription.

Never mounted: the Docker socket, the maintainer's profile or `~/.claude`, the folder that holds
the repositories, or the secrets file. The container is never `--privileged`. Either would hand
the session the PC back.

The image's system git config (`/etc/gitconfig`) sets `safe.directory` to the mounted checkout,
`core.autocrlf` true and `core.filemode` false, and the commit identity and the credential helper
the push needs (on the PC both come from the maintainer's global config, which the container does
not see). Without the first three, git in the container refuses the checkout ("detected dubious
ownership": the mount's files are owned by root), and with `safe.directory` alone it reads every
file of a Windows checkout as changed (CRLF, and every file mode `777`). `safe.directory` is not
read from `GIT_CONFIG_COUNT` variables.

The driver kills a session with `docker kill`. Killing the driver, or the `docker` client it
started, leaves the container running, so `halt` kills the container the run log names as well
as the driver, and Recovery treats a running container the log names as a live session. The
driver itself stays on the PC, under the maintainer's account, with the maintainer's `gh` login:
it polls, and at level 2 it merges.

The session's tests do not run as CI's do: CI checks out LF and installs the project; the
container sees the PC's checkout, CRLF on Windows (bearing: 172 of 186 files), over a bind mount,
and the session installs the project as CI does before its tests. Neither CI nor the PC has that
combination. bearing's 104 tests passed there all the same, in 68 s against 290 s on the PC, once
the project was installed; without the install, its console-script test fails.

**Shown on 2026-11-11**, Docker Desktop 29.4.3 (WSL 2), images from `node:22-bookworm-slim` and
`node:22-trixie-slim` (Python 3.13.5, Claude Code 2.1.322, git, `gh`, pytest), a clone of bearing:
- through `subprocess`, the step in on standard input and the output back on standard output;
- writes refused ("Read-only file system") to the driver's folder, its hooks, the halt file and
  the settings file, while a writable `refusals` folder mounted inside the read-only state folder
  takes them; a halt file made on the PC after the container started was seen inside it;
- `claude -p --permission-mode auto` with the Claude Code token from `--env-file` logged in and
  answered (`is_error` false, $0.0032 on Haiku), and its transcript landed in the mounted folder
  as `projects/-work/<session>.jsonl`;
- the driver's `halt.py`, named in `--settings` from the read-only mount, refused a Bash call while
  the halt file existed: one `permission_denials` entry and one `hooks.jsonl` line in the
  writable `refusals` folder;
- `docker kill` ended a running `claude -p` 0.4 s later, with no container left; killing only the
  `docker` client left the container running;
- with the git config above, `git status` clean on the Windows checkout, a commit made in the
  container storing LF, and the checkout clean on the PC after all of it.
Not yet shown: "Unverified".

## What the driver needs from the kit

The driver holds no rule of the workflow, but it depends on how the kit says some things, and a
project set up from another version of the kit may say them differently. A project records no
kit version, so there is no number to compare. The driver checks what it needs each time, and
refuses or parks when it is not there.

| The driver relies on | Where the kit has it | On a project that differs |
|---|---|---|
| `python scripts/spec-drift.py --out <file> --cache <file>` writes JSON with `now.next_step`, `now.open_prs`, `order`, and each day's `day`, `phase` and `status`; at levels 2 and 3 each day's defects too, each with its `found` and an escape with its `id` (Day 16) | `scripts/spec-drift.py` | `on` refuses and names the field; a missing defect field is named the same way |
| the project's plan-auditor, whose report ends with one verdict line, `verdict: no plan change` or `verdict: plan change` (Day 17) | `.claude/agents/plan-auditor.md` | a report with any other last line is asked for the line once: with none in the answer either, the phase's end parks with the report and nothing chains |
| the sentences `next_step()` returns | `next_step()` in the same script | a sentence the driver does not know is a park, never a guess |
| the branch names `day-NN/spec-<slug>`, `day-NN/track-<x>-<slug>`, `day-NN/close-the-day` | `CLAUDE.md`, `scripts/pr-names.py` | the driver finds no PR and no unfinished branch for the step: a park |
| a step is one pull request, and the session stops once it is open | `CLAUDE.md`, "A day, in order" | a session that goes on passes its budget or opens a second PR: a park |
| the evidence run after a close, `evidence.yml`, on the merge commit | `.github/workflows/evidence.yml`, `CLAUDE.md` step 5 | no run is found: a park |
| the project's hooks run under `claude -p`, and `step-guard.py` acts only on a short "merged" | `.claude/settings.json`, `scripts/step-guard.py` | the driver never sends such a prompt; a hook that refuses a step's work ends it without a PR: a park |
| only the owner's open pull requests reach the next step | `owners_prs()` in `scripts/spec-drift.py` | the driver filters by author itself as well |
| a `Hand-off` line to the maintainer in a day's Notes | `specs/_template.md` | a lesson for `CLAUDE.md` has nowhere to go; the rules file says so |

**What the kit does not say yet.** No rule names the branch of the step "write its day spec".
For now that step stays a manual hand-off: the driver parks on it, and the maintainer writes the
day's spec by hand, as in manual mode. Whether the kit should name a branch for it is left until
the trial shows how often it comes up.

**How it is kept.**

- **A preflight at `on`.** The driver runs the project's `spec-drift.py`, checks the fields
  above, and checks that `scripts/pr-names.py` and `evidence.yml` are there. It refuses to turn
  on with one line for each piece it misses. It does not adapt to an older kit: the project is
  brought up to the kit, by the maintainer.
- **A contract test in the driver's repository.** It calls `next_step()` in the repository's own
  copy of the kit's script for every sentence it can return and checks that each one is known.
  That copy is no longer the kit's file: #134 and #135 split it into `spec-drift.py` and
  `spec_drift_*.py` modules, so a newer kit cannot be dropped in. A newer kit is tested by
  porting the change to its `next_step()` into the split copy and running the test; the driver's
  README names the kit commits the test has passed on, and a trial's record names the commit of
  its project's copy.
- **In a run**: what the driver does not recognise parks.

## The switches

Two switches, both the maintainer's. The first chooses the mode; the second stops driver mode at
once when something looks wrong. The commands run from the driver's folder; its config names the
project.

```mermaid
stateDiagram-v2
    [*] --> Manual
    Manual --> Driver: on
    Driver --> Manual: off, after the current step
    Driver --> Parked: the driver parks
    Parked --> Driver: maintainer closes the issue, then on
    Parked --> Manual: off
    Driver --> Halted: halt, now
    Parked --> Halted: halt, now
    Halted --> Manual: maintainer clears the halt
```

| Switch | From the PC | From the phone | What happens |
|---|---|---|---|
| Mode: on | `python run-steps.py on` | `/on` to the bot, with `python run-steps.py listen` running at the PC | the driver takes the next step; refused while a manual branch is unmerged or a halt is set |
| Mode: off | `python run-steps.py off` | close the run's issue | the current step finishes its PR, then the driver exits; nothing new starts |
| Emergency stop | `python run-steps.py halt` | open an issue whose title starts with `STOP`, or `/stop` to the bot | everything stops now, see below |
| Where am I | `python run-steps.py status`, or `status --watch` while a session runs | the run's issue, and its heartbeat comment, or `/status` to the bot | mode, level, the step in progress, its cost so far; while a session runs, how long it has run, its last event and how long ago (from Day 11, "Where am I, while a session runs") |
| Level: raise | `python run-steps.py raise` | PC only (decided 2026-12-10) | after an escape lowered the level (Levels, "Back one level"), the level `driver.json` names is in force again, and the switch log records it |
| Clear a halt | `python run-steps.py clear` | PC only (decided 2026-12-10) | the halt is lifted and the driver is back in manual mode, see below |

**What a halt does**, in this order:

1. Writes the halt file, in the driver's folder. From then on a hook refuses every tool call in
   every session the driver started, subagents included. This holds even if a process survives.
2. Kills the running session and everything it started: the whole process tree of the driver
   process the lock names, and, for a session in the container, that container by the name the
   run log gives it (`docker kill`), since killing the driver leaves the container running.
3. Merges nothing, starts nothing, and exits. Open pull requests stay open and unmerged.
4. Writes what was in progress to the run's issue: the step, the branch, the last commit, whether
   the working tree was left with uncommitted changes.

That order is `halt`'s, at the PC. A `STOP` issue or a `/stop` the running driver reads while a
session runs also writes the halt file first, but then reports, mirrors and answers before the
kill: on POSIX the kill ends the driver's own process group, so nothing after it would run
(`specs/day-23-telegram-watch-and-stop.md`, Notes).

- From the PC it takes effect within a second. From the phone, a `STOP` issue or a `/stop` is
  read at the driver's poll, 30 seconds by default, while a session runs or the driver waits on
  a pull request, and only an issue from the maintainer's account counts. Between two steps the
  driver reads the project's `spec-drift.py` in the container, twice, and reads neither switch
  during a read: on Day 24's trial the waits before a session's start ran from 7.5 to 10
  minutes. A `STOP` issue is read once more between the two reads, a `/stop` is not, and from
  the second read to the session's first poll nothing reads either. A `/stop` sent at 23:25:54Z
  halted at 23:31:06Z, 30 seconds after the next session had started (H24.6). Day 25 reads both
  just before each start ("What to build", item 11).
- A halt is sticky. The driver will not start again until the maintainer clears it
  (`run-steps.py clear`), and it comes back in manual mode: turning the driver on again is a
  separate, deliberate step, after looking at what went wrong.
- A halt does not undo. What was already merged stays merged, and what was pushed stays pushed.
  Reverting is the maintainer's decision, by hand, in manual mode.
- The halt file is a plain file: with the driver itself broken, creating it by hand still stops
  the sessions' tool calls.

### Where am I, while a session runs

Up to Day 10 a running session was a black box: the driver waited for it in `communicate()`, and
`claude -p --output-format json` printed one object, at the end. Until then `status` named the
step and showed its cost as $0.00, and nothing told a session at work from one that hangs. Day 11
made it visible, in this order, the cheapest first:

1. **A heartbeat.** At each poll (`--poll`, 30 seconds by default) the driver rewrites
   `<state>/heartbeat.json`: the session, its step, when it started, the time of the poll, and
   the time of the session's last event. The run log keeps one line per event; the heartbeat is
   overwritten, not appended.
2. **The session's events.** The driver runs `claude -p` with `--output-format stream-json
   --verbose` (on 2.1.322 `-p` refuses `stream-json` without `--verbose`, checked on 2026-11-13)
   and reads its standard output line by line on a reader thread. Each event's time and kind (a
   tool's name, a reply, the result) is appended to `<state>/sessions/<session>.events.jsonl`,
   on the host and written by the driver, never from inside the container. The `result` event
   stays the record: cost, session id and `permission_denials` are read from it as they are from
   the JSON object today, and a step whose stream ends with no `result` is what a session that
   printed nothing is today. A line that does not parse is counted, not fatal. The poll, the
   `STOP` issue and `--session-minutes` work as they do now: the main thread waits on the reader
   with the poll as its timeout.
3. **`status --watch`.** It prints `status` again at each poll until the session ends: the step,
   how long it has run, its last event and how long ago, and the tokens the events have reported
   so far. The cost stays the `result`'s; nothing estimates it in dollars.
4. **An estimate, with its n.** Beside how long the session has run, the median length of the run
   log's earlier sessions of the same kind (spec, track, close), and how many it is the median
   of. Fewer than three: no estimate.
5. **On the phone.** One comment on the run's issue per session, edited in place at each poll
   with the same lines as `status --watch`; an edit does not notify. When no event has come for
   `stale_minutes` (10 by default, in `driver.json`), one new comment says so, once per session,
   and that one notifies. A stale session is reported, not killed: `--session-minutes` and the
   `STOP` issue still decide that.

Nothing here writes to the project or its GitHub beyond the run's issue, and nothing reads a
transcript. A page in a browser may come later, read-only, from the same files.

## The loop

```mermaid
flowchart TD
    P(["Maintainer writes plan.md"]) --> N["Driver: spec-drift.py<br/>prints the next step"]
    N --> Q{"A stopping point, a phase's end<br/>(levels 1 and 2), or every day done?"}
    Q -- yes --> H
    Q -- no --> W{"Tree clean, and brought to main<br/>equal to origin/main?"}
    W -- no --> H
    W -- yes --> S["New session: claude -p<br/>does that one step,<br/>opens one PR, ends"]
    S --> R{"A PR on GitHub for the step's branch,<br/>PARK, or neither?"}
    R -- "PARK or neither" --> H
    R -- PR --> C{"Required checks green,<br/>reviewer has no blocker?"}
    C -- "no, twice at most" --> F["Driver resumes that step's session<br/>with the failing check's lines"]
    F --> C
    C -- "still no" --> H
    C -- yes --> T{"Touches plan.md or<br/>a human-only file?"}
    T -- yes --> H
    T -- no --> M["Driver merges<br/>the commit it checked"]
    M --> E["Driver: evidence run after a close,<br/>pull main"]
    E --> N
    H{{"Park: open an issue,<br/>the phone is notified,<br/>the run ends"}} --> A(["Maintainer answers: merges,<br/>edits plan.md, or closes the issue"])
    A --> N
```

```mermaid
flowchart LR
    M["Maintainer<br/>plan.md, gates, parks"]
    D["Driver script<br/>starts steps, merges, parks"]
    S["Step session<br/>specs, briefs, review,<br/>commits, one PR"]
    A["Auditors, implementer,<br/>defect-rater"]
    V["Reviewer session<br/>fresh context, read-only"]
    CI["CI on GitHub<br/>required checks"]

    M -- "plan.md" --> D
    D -- "next step, new session" --> S
    S -- "calls" --> A
    S -- "PR" --> CI
    D -- "PR to read" --> V
    CI -- "green or red" --> D
    V -- "blocker or none" --> D
    D -- "parks, morning report" --> M
```

## Sessions and tokens

One step, one session, as in manual mode. The driver never carries a session past its own PR.

| What | Session | Why |
|---|---|---|
| each step: a day's spec, the spec-change PR, each track, the close, an end-of-phase audit | **new** | `CLAUDE.md`, "One session per step" |
| auditors, implementer, defect-rater | subagents of the step's session, each with its own context | as today |
| the reviewer | new, and never the step's session | independence, not tokens |
| a fix after a red check or a reviewer's blocker | the step's own session, resumed (`claude -p --resume <id>`) | it is the same step; in manual mode the waiting session fixes its own PR too |
| waiting for CI, the merge, the evidence check, the dashboard, the next step | none: the driver script | no tokens; in manual mode these are replies that re-read the whole session |

**No compact before a merge.** `/compact` shrinks what the later replies of the same session
re-read. In driver mode the step's session has no later replies: it ended when the PR opened, and
the next step starts from an empty context, which is smaller than any summary. A compact is
itself a reply that reads the whole session to summarise it, so before a merge it would cost that
and save nothing. In manual mode `/compact` is the alternative to a new session after "merged";
the driver always takes the new session.

What the kit has measured, and why nothing more is planned
([six-kits-plan.md](https://github.com/Yusuprozimemet/agentic-workflow-kit/blob/393dda6/kit/six-kits-plan.md),
[CHANGES.md](https://github.com/Yusuprozimemet/agentic-workflow-kit/blob/393dda6/kit/CHANGES.md), in the kit):

- A session starts at about 50k tokens (bearing: median 49,592), mostly Claude Code's own prompt
  and tools; `CLAUDE.md` is about 5.5k of it. Every step pays it once. It is not a lever.
- Restarting inside a piece of work costs more than it saves: a fresh session at 100k read 20.9%
  fewer tokens and cost 4.1% more. So a fix resumes its step's session; it does not start another.
- With one session per step, sessions stay small: on bearing 8.5% of 94 main sessions passed
  150k, the largest was 173,479, and 3.4% of the cost was above 150k. Claude Code compacts by
  itself near the end of the context window; nothing has to ask for it.

## What bearing's record says about the human

Counted on bearing at `2862637`, 84 merged pull requests, re-counted 2026-11-06.

- **156 Defect lines.** Found by: auditor 98, the tracks 18, close 11, self 10, spec-change PR 7,
  review 5, break on purpose 4, dashboard 3. The agents and the checks found almost all of them.
- **97 `human:` lines on 65 pull requests** (#20 to #84): correction 34, none yet 30, kit 17,
  "the maintainer started this step" 9, and seven others.
- The 34 `correction` lines, sorted by what the maintainer did (this document's reading):

| What the maintainer did | Lines | Under automation |
|---|---:|---|
| started or scoped a step | 11 | the driver: the next step `spec-drift.py` prints |
| decided between options (8 of them: which kit flags to mark, #60 and #64) | 12 | a park |
| reported a failure seen after a merge (#48, #49, #66, #78, #84) | 5 | three were failing checks the driver reads itself; two were noticed on the dashboard and need a check |
| corrected wording or a record (#30, #55) | 3 | the reviewer session, or missed |
| steered the session or asked a question | 3 | lost; the report is where it shows |

None of the 34 is the maintainer reading a diff and finding a code defect. The maintainer's work
was decisions and noticing what the dashboard showed. That is a lower bound: a catch made in chat
before the PR opened may have left no line.

## Who does what

| Work | Today | Under automation | Enforced by |
|---|---|---|---|
| Write `plan.md` | maintainer | **maintainer** | human-only file |
| Change `plan.md`, add a course correction, lift a stopping point | maintainer merges a plan-change PR | **maintainer**: the agent opens the PR, the driver parks it | human-only file |
| Say "start Day N" | maintainer | driver, from `spec-drift.py`'s next step | |
| Write a day's spec from its plan item | main session | step session, once the kit names the step's branch; until then a park | spec-auditor, "Criteria keep their wording" |
| plan-auditor, spec-auditor | subagents | subagents, unchanged | `scripts/auditor-guard.py` |
| Decide which findings become a spec-change PR | maintainer's call | step session; a finding that needs `plan.md` parks | |
| Spec-change PR | main session, maintainer merges | step session, driver merges | required checks |
| Track PR: brief, implementer, diff review, checks, seen red, break on purpose | main session and implementer | unchanged | "Track tests seen red", the diff limit |
| Read the PR before the merge | maintainer | reviewer session, fresh context | its `found:` lines, counted like any gate |
| Merge | maintainer | driver, never a step session | branch protection, a hook |
| Say "merged", refresh the dashboard, report the next step | maintainer and session | driver | |
| Check the evidence run after a close | session, step 5 | driver: `gh run list`, `gh run view --exit-status` | a failed, missing or pending run parks |
| Start a new session | maintainer | driver: each `claude -p` call is one | |
| Closing PR: ticks, Notes, lab notebook (its defect counts printed from the Notes by `close-views.py`), `token-usage.py`, break manifest, rehearsal; at a phase's last close, the blind relabel of each of the phase's Days | main session | step session, on the same PC; the step sessions' transcripts are in the driver's state, the container's Claude Code folder, and `token-usage.py` is pointed there | "A closed day's evidence replays" |
| Decide each relabel disagreement, at a phase's last close | main session, maintainer reads it | step session; the report lists them | |
| End of a phase: plan-auditor on both phases | session reports, maintainer says go | runs by itself; **parks with the report** until level 3 | |
| A stopping point `plan.md` names | maintainer | **maintainer**, always | `spec-drift.py` holds the next step |
| End of the last phase: the three auditors | session reports | **maintainer**: a step 6 run by hand, as in manual mode; the driver starts none of them (decided 2026-12-10) | |
| "Stop and ask": a frozen file, a criterion that cannot be met | maintainer | **park**; from Day 27 the maintainer agent may ask for a spec fix, never for an edit to a frozen file | "Frozen files stay unedited" |
| An `Oversized:` line | maintainer accepts it | **park**: the agent would be waiving its own limit; from Day 26 a setting of the maintainer's may accept it in advance | driver reads the PR body |
| A lesson for `CLAUDE.md` | session edits it | a `Hand-off` line to the maintainer in the Notes; **the maintainer lands it** | human-only file |
| Kit and gate changes: `.github/`, `.claude/`, `scripts/`, `CLAUDE.md`, `AGENTS.md`, `specs/README.md`, the templates, `spec-drift.config.json` | maintainer merges | **maintainer**; from Day 26 they may list single files in advance, never `plan.md` | human-only files |
| Repository settings, tokens, secrets, spending limit | maintainer | **maintainer** | not in the repository |
| `maintainer action:` hand-offs, deploys, destroying anything | maintainer | **maintainer** | |
| Force-push | maintainer's OK | never | hook |

**The merge gate is CI and the auditors; the maintainer's merge is a go-ahead.** CI's required
checks and the auditors' reports are what a pull request must pass; the maintainer's merge says
go ahead, not that a person read every line. Of the first 213 pull requests, the median went
from open to merged in 4 minutes, CI included (#211, N3). At level 2 the driver's merge stands on
the same gate, with the reviewer's verdict in place of the go-ahead.

## When the driver parks

A park opens an issue labelled `parked` with the reason and stops the run. GitHub's phone app
shows it. Closing the issue from the maintainer's account answers the park; nothing restarts by
itself, and the next `on` goes on from there. The one exception, from Day 27: a park the maintainer
agent answers is closed by the driver, and the same run goes on ("What to build", item 13).

- The step session's last line is `PARK: <reason>`.
- The pull request touches `plan.md` or a human-only file, or carries `Oversized:`. From Day 26
  two settings, off by default, lift the last two at levels 2 and 3 ("What to build", item 12).
- A required check is still red, or the reviewer still has a blocker, after two fixes.
- The evidence run after a close failed, is missing, or did not finish.
- The next step is a stopping point, the end of a phase (levels 1 and 2), or "Every day is done."
  A phase's end is carried by the new phase's first step of any kind: a track or a close as much
  as its spec step (from Day 19). "Write its day spec" carries none: the kit's JSON gives a Day
  with no spec no phase, and that step parks for its spec anyway; once the spec merges, the next
  step carries the end. Until Day 19 only the spec step carries it, and a spec merged ahead on
  its own `day-NN/spec-*` branch skips the park and the audit.
- A step passed its budget, or the same step failed twice.
- The session ended with neither a pull request nor `PARK:`: a crash, a question, a stop half-way.
  The driver looks for the PR on GitHub by the step's branch, not in the session's text, and never
  hands a half-done branch to a new session. From Day 27, if its count passes, the maintainer
  agent may answer this park and the first of this list ("What to build", item 13).
- Before a step, the working tree is not clean, or a clean one cannot be brought to `main`
  equal to `origin/main` by a switch and a fast-forward ("Recovery").
- The day's audit found nothing, so no spec-change PR opens: `spec-drift.py` goes on printing
  that step until a `day-NN/spec-*` PR exists, in manual mode too. Decided 2026-11-06: it parks,
  and the run log counts how often. How often is not known: `specs/README.md` says how a
  spec-change PR lists an empty report ("Auditor findings: none"), not that an audit with no
  findings opens one. A day whose criteria are all `new` and whose audit finds nothing has no
  reason for a spec-change PR, so this park may be common.
- A permission refusal stopped the step. The run log counts them; the driver never changes the
  permission mode ("Decisions for the maintainer").
- The next step is "write its day spec": a manual hand-off for now; the maintainer writes the
  spec ("What the driver needs from the kit").
- The usage limit is reached: when it resets at most `--limit-hours` (6 by default) away, the
  driver waits for the reset and resumes the step's session, and parks if the limit is reached
  again; it parks at once when the reset is further away (Day 9, C09.1 to C09.3).

To answer a park that needs a conversation, open VS Code on that PC and work as today. Level 0
stays available.

## Recovery: after a park, a crash or a restart

A restart must never start a second session for a step that has one, open a second pull request
for it, or discard work nobody finished.

**Where the state is.** Git and GitHub hold what happened: the branches, the pull requests, the
merges, the `parked` and `STOP` issues. The run log records each act of the driver (a session's
start and end, its process or container, waits, parks, merges, closes, fixes, reviews), and the
driver reads from it only what git and GitHub cannot hold: a step's session id, how many fixes it
has had, a session that may still run. The lock is a file of its own. The driver decides from git
and GitHub first. A lost or torn log makes it park, not guess.

1. **Write before acting.** Before a session starts, the driver appends the step, its branch
   prefix and the session id it chose (`--session-id`) to the run log, and flushes the line. A
   crash at any later moment leaves a line that says a session may exist.
2. **One driver.** The lock names the driver's process and when it started. A second `on`
   refuses while that process lives. A lock whose process is gone is taken over only after the
   table below.
3. **Every start is the same start.** `on`, a restart after a crash or a reboot, and the answer
   to a park all read the table below from the top. Nothing is carried over but the run log.
4. **A step has one session.** A fix resumes it (`--resume <id>`); nothing starts a second one
   while a branch of the step exists. After a crash the driver resumes nothing by itself: the
   step parks with its session id, and the maintainer resumes it by hand or not. One exception,
   off by default (decided 2027-01-02, `specs/changes/resume-after-restart.md`): with
   `resume_after_restart` true in `driver.json`, a pull request found open at a start is fixed by
   the session the run log says opened it, within the same two fixes. The count of
   fixes is in the log; when the log cannot say, both count as used. From Day 27 the maintainer
   agent's answer may resume a stuck step's session too, in place of the maintainer's hand; it is
   still the one session of its step. A spec fix the agent asks for is a step of its own, with its
   own session, and may run while the stuck step's branch or pull request exists.
5. **The driver opens no pull request and closes none.** Sessions open them, and the driver
   finds them by branch. An open PR on a branch of the step means the step reached its PR: the
   driver waits on it and starts nothing.
6. **One park per reason.** Before it opens a `parked` issue the driver looks for an open one
   for the same step and reason, and comments there. At a start, an open `parked` issue of the
   step's own title is waited on, with no comment (the table's third row, C07.21).
7. **No command that can lose work.** The driver's git commands are `status`, `rev-parse`,
   `for-each-ref`, `ls-remote`, `fetch`, and on a clean tree `switch main` and
   `merge --ff-only`; `symbolic-ref` and `ls-remote --get-url` read only. Never `reset`, a checkout of a path, `clean`, `stash`, `branch -D`, a
   forced push or the deletion of a branch. A halt kills processes and deletes nothing. What a
   crash left in the tree stays until the maintainer decides.
8. **A merge is asked of GitHub, not of the log** (level 2). Whether a PR merged is read from
   GitHub, and `--match-head-commit` makes a repeated merge refuse.
9. **It does not start by itself.** After a reboot the driver stays off until the maintainer
   runs `on`.

What the driver finds at a start, and what it does. The first row that applies:

| It finds | It does |
|---|---|
| the halt file, or an open `STOP` issue from the maintainer | nothing: it stays halted until `clear` |
| a live process of a session the log names, or a running container the log names (a crashed driver leaves its container running) | starts nothing; when the process or the container ends, reads this table again |
| an open `parked` issue of its own | waits for the maintainer to close it |
| an open pull request from the maintainer's account | waits on its checks and its merge; no session |
| uncommitted changes in the project | parks with the paths, the branch, the last commit and the session id |
| a branch of the next step, local or on the remote, with no pull request | parks the same way: unfinished work |
| a clean tree on another branch | `git switch main`, `git merge --ff-only origin/main`; parks if either refuses |
| a clean tree on `main` equal to `origin/main`, and no branch of the next step | starts the step |

Closing a park's issue is the maintainer's "go on", not an instruction. If the maintainer
finished the step by hand, the next step follows. If they deleted its branch, the step starts
again in a new session, which is right: nothing of the first is left. If the branch is still
there, the driver parks again.

**What a stop leaves** (decided 2026-12-20, built on Day 25). From Day 25 the driver writes the
end line of any session it kills itself, for a `/stop` and a `STOP` issue alike, before the kill,
so the next start does not park on a session the log cannot say has ended. Until then the run log
holds that session's `start` and `pid` only (C05.11 and S-switch-log.1, which Day 25's spec
replaces), and on
Day 24's trial the next `/on` parked twice, once for the log and once for the branch (H24.7). The
branch rule does not change: rule 7 stands and no branch is deleted. A branch of the step with no
commit of its own still parks as unfinished work, and from Day 25 that park names the branch and
the one command that removes it, which the maintainer runs at the PC.

## Levels

Autonomy is earned one level at a time, and lost the same way.

| Level | The maintainer | The driver | Enter when |
|---|---|---|---|
| 0, today | starts each step, merges, says "merged", opens the session | | |
| 1, you merge | merges each PR from the phone; answers parks | starts each step in a new session, watches the checks, checks evidence, finds the next step | the driver exists and its `--dry-run` names the step `spec-drift.py` prints, and a phase's end where the days' phases show one; sessions in `auto` mode; a token scoped to the trial's repository |
| 2, the driver merges | answers the parks no setting or agent takes; reads the morning report; samples PRs at each phase end | also merges a PR that passes every gate and touches no human-only file, but one listed in advance (item 12, from Day 26) | 15 PRs in a row merged at level 1 without the maintainer asking for a change; the sessions in the driver's container; `main` requires a pull request and allows no bypass, and requires each of the kit's checks by name unless `waived_checks` in `driver.json` names it |
| 3, phases chain | answers the parks no setting or agent takes; acts at the plan's stopping points | also starts the next phase when the plan-auditor names no plan change in its report's verdict line, and that phase's specs have merged | two phases in a row at level 2 with no escape, no merge by hand and no step at level 1, counted by `status` |

**Back one level** on an escape: a Defect line found at `close`, by the `dashboard` or in a
`Day NN review`, or a failed evidence replay after a merge. These are counts the kit already keeps.
The escapes are the project's, read from its `spec-drift.py --out` JSON as the next step is; the
driver's own repository's do not move the project's level.

**The kit's checks**, for level 2, are the nine `setup-check.py` requires by name: "Description
uses the template", "Diff stays reviewable", "Branch, title, commits and Jira keys agree", "Frozen
files stay unedited", "Dashboard metric tests gate", "Criteria keep their wording", "A closed
day's evidence replays", "Track tests seen red" and "A track's breaks replay". The driver reads
them itself, as its `protection` reads the bypass today; it does not run the script (nothing in
the kit is made for the driver alone). A check the project does not have is waived by name in
`waived_checks`, the maintainer's config beside `human_only`; `on` prints each waived check and
the switch log's `on` line names them, so the record shows what the merge stood without.

**The earned counts can be waived, for a test** (decided 2026-12-26,
`specs/changes/waive-earned-counts.md`). With `waive_earned_counts` true in `driver.json`, the
maintainer's config, level 2 starts and merges without its 15 pull requests and level 3 starts
without its two phases. Nothing else is waived: the review, the container, `main`'s protection,
the path check and the reviewed head stay, and an escape still lowers the level. `on` prints
each count it went without and the switch log's `on` line carries `waived_counts`, so the record
shows a level that was run, not earned. It is for a first run on a project that has no run log
yet. `status` counts a merge or a phase run this way like any other: a project that is to earn
its level starts from a fresh state folder after the test.

**Level 3 is built, and has run on two projects, on waived counts; no project has earned it.** By
2027-01-02 it had run on 22 of their 28 closed Days (H26.2), woordjes 9 of 13 and trading-workflow
13 of 15, and had chained four phase ends, two on each, counted from their run logs; the first two
were the ends of Phases 0 and 1 of woordjes on 2026-12-27 ("Course correction after Phase 5").
Until then it was built, not shown (decided 2026-12-10): the chain and its count are tested
on fakes (C17.11 to C17.14); in the Day 18 trial no step ran at level 3 and the driver chained no
phase.
No Day of this plan runs level 3 ("Course correction after Phase 3").

**No driver run before Day 21.** The driver starts no session on the trial's project before
Day 21 has closed: until then the host runs git on a checkout a session can write, and a key of
its `.git/config` can name a program the host's git runs (H20.1; until Day 20, the level 2 path
check did not see every file of a pull request either). Manual mode is not touched.

Level 1 runs one PR per tap, so it is a trial, not the goal. Level 2 is "write the plan, the
agents work, stop only for the plan".

## What it is judged against

From the kit's [Cost baseline for automation](https://github.com/Yusuprozimemet/agentic-workflow-kit/blob/393dda6/kit/six-kits-plan.md#cost-baseline-for-automation): **$1.86 per
merged pull request** and **34.4 replies per merged pull request**, main sessions only (bearing,
84 PRs). An unattended run should not raise either, with the reviewer session counted in. Beside
them: escapes per day, parks by reason, and the refusals: the run log's, and this repository's
in `refusals.json` on the `dashboard-data` branch.

From Day 25, also the minutes from one step's end to the next step's start, the maintainer's own
wait left out: a measured figure, not a gate. On Day 24's trial the two waits from a merge to
the next session's start were 8 min 28 s and 8 min 32 s; the two after an `/on` or a button and
the one from the last merge to the final park ran from 7 min 30 s to 9 min 56 s
(`docs/trial/day-24.md`).

## What to build

In the driver's repository, by its own `plan.md` and day specs. Level 1 first: nothing of level 2
is built until the trial at level 1 has been read.

**Level 1**

1. **The repository.** Set up from the kit as a project. Its first test repeats the `--settings`
   check of "Where the driver lives" on the installed CLI, so an update that changes how settings
   merge fails a test and not a run.
2. **`run-steps.py` and its switches**: `on`, `off`, `status`, `halt`, `clear`; `--dry-run`
   prints the step and starts nothing; `--once` does one step. From Day 16, `raise` as well
   (Levels, "Back one level"). Its config names the project's
   path, the human-only paths, the budget per step and the steps per night. For each step it:
   - checks its own repository (clean, at the commit it started from) and the project's tree
     (clean, on `main`, `main` equal to `origin/main`; a clean tree elsewhere it brings there
     by a switch and a fast-forward, "Recovery"). The hooks and `spec-drift.py` run from
     the tree the sessions edit, and a path check sees only a PR's diff. From Day 20 every git
     command the host runs on the project's checkout turns the checkout's hooks and
     `core.fsmonitor` off, since a session can write its `.git`. From Day 21 the host runs no
     git command against a `.git` a session can write, so no key of it runs a program on the
     host;
   - reads the project's `spec-drift.py --out` JSON, not only the sentence it prints: the next
     step, and each day's `phase`, since the sentence never names a phase's end or the audit
     that follows it;
   - runs, in the project's folder (from Day 10 in the session's container, "Where the driver
     lives"), with the step on standard input, `claude -p --model <the main session's>
     --output-format stream-json --verbose --max-budget-usd <n> --permission-mode auto
     --strict-mcp-config --settings <the driver's>
     --append-system-prompt-file <the driver's rules>`. `--strict-mcp-config` is there so that no
     connector of the maintainer's claude.ai account loads in a session nobody watches. Up to
     Day 10 it was `--output-format json` (item 6);
   - writes the step, its branch prefix and the session's id (`--session-id`) to the run log
     before the session starts ("Recovery");
   - finds the step's PR on GitHub by its branch, not in the session's text;
   - polls the required checks (`gh pr checks <n> --required`) every `--poll` seconds, as Day 6
     built it in place of `--watch`. On a red check it resumes that step's session
     (`--resume`, the id it chose with `--session-id`) with the failing lines, filtered and capped, twice
     at most;
   - waits for the maintainer's merge, checks the evidence run after a close, pulls `main`.

   It acts only on pull requests the maintainer's account opened, and puts no PR title or body
   into a prompt (a project may be public; anyone can open one).
3. **The driver's settings and rules.** The settings: the halt hook (every tool call, refused
   while the halt file exists), the refusal of `gh pr merge` and of a push to `main`, the refusal
   of edits to the driver's folder. The rules: the `PARK:` line, and a lesson for `CLAUDE.md`
   written as a `Hand-off` line. No driver without its stop: a test starts a step, halts, and
   checks the process is gone and a tool call is refused (Day 3 on a stand-in process, Day 4 on
   a real step).
4. **Parks**: the `parked` issue, every reason in "When the driver parks", and the phone's `STOP`
   issue.
5. **The run log**: one line per step, printed by `status`: steps, parks by reason, cost per PR
   beside the baseline.

Then the trial: one day at level 1, in a project that is neither the kit nor the driver's own
repository.

**After the trial, if the driver stays**

6. **Where am I, while a session runs**: the heartbeat, the session's events read line by line,
   `status --watch`, the estimate with its n, and the heartbeat comment on the run's issue ("Where
   am I, while a session runs"). Built first after the trial: the maintainer asked for it after
   watching the Day 8 trial's sessions, and the level 2 days are easier to watch with it.
7. **The reviewer.** Its brief is in the driver's repository and reaches the session with
   `--agents` and `--agent`; the kit's `auditor-guard.py` does not list it. The driver's settings
   refuse it a git command that changes a repository and a `gh` command that is not a read. The
   driver takes HEAD, the refs, the stash and `git status` before and after it and parks on a
   difference: `auditor-guard.py` makes that comparison at `SubagentStop`, which a top-level
   session does not fire. The reviewer's findings go in one comment on the pull request
   (decided 2026-11-15); a comment that fails does not stop the run.
8. **The level 2 merge**: the path check against the human-only list, then
   `gh pr merge --match-head-commit <sha>`, the commit the checks and the reviewer saw. From
   Day 20 the path check reads every file of the pull request and a rename's old path as well as
   its new one: `gh pr view --json files` gives at most 100 files, and for a rename only the new
   path.
9. **Level 3**: the next phase starts when the plan-auditor names no plan change. At a phase's
   end the driver runs the plan-auditor in the container, on the phase that ended and the next,
   and parks with its report on the `parked` issue; at level 3 a report whose verdict line says
   no plan change starts the next phase instead, if its specs have merged. A phase whose specs
   are not written parks as today: writing specs stays with the maintainer. Built and tested on
   fakes; chained on real runs since 2026-12-27 (Levels). From Day 19 a phase's end is seen
   at the new phase's first step of any kind ("When the driver parks").
10. **The Telegram remote** (Phase 4): commands from the maintainer's own bot. A command sent
   during a run is mirrored to the run's issue. One sent while the driver is off is in the
   switch log on the PC only, except an `/on` and a park's button, which are also on the issue
   of the run they start or the park it ends at (reworded 2026-12-20 to what Days 23 and 24
   built; until then it read "each mirrored to the run's issue, so GitHub stays the record").
   `raise` and `clear` stay at the PC. A `/merge`
   is the maintainer's merge in both counts: it counts toward level 2's 15 as a tap in GitHub's
   app does, it breaks level 3's "no merge by hand", and its run-log line never carries
   `"by": "driver"`. `/stop` halts as a `STOP` issue does: everything stops now, and only `clear`
   at the PC lifts it. Until Day 24 adds a listener for `/on`, the running driver reads the bot
   at its poll, as it reads the `STOP` issue; a command sent before the run started is dropped,
   and nothing answers while the driver is off. The bot's token and the maintainer's chat id sit
   on the host, never in the secrets file (`container_secrets`), whose contents `--env-file`
   puts in the container's environment, and never in a folder the container mounts.
11. **The phone that says what is happening** (Phase 5, Day 25; decided 2026-12-20 from issue
   #399, items 1 to 5 and 12). Six things, in the driver only:
   - **Messages.** The driver sends a short message for each event that changes what the
     maintainer can do: a step started, a pull request opened, ready for `/merge`, a reviewer
     blocker with its fix round, checks red, merged, a park, a halt, the Day done. After 20
     minutes with no message it sends "still running", then every 20. They are on by default:
     `/quiet` mutes them and `/watch` turns them back on. Plain code beside the run log's
     events, no session and no agent; a message that fails stops nothing, and nothing is
     decided from one.
   - **The bot before a start.** The driver reads the bot just before each session starts and
     in every long wait, the wait for the usage limit included (H23.1), and the `STOP` issues
     with it, so that the two stops still halt alike (N54). A `/stop` found there halts with no
     session started and is answered at once (H24.6).
   - **What a stop leaves**: the stopped session's end line, and a park that names the branch
     and the command that removes it (Recovery, "What a stop leaves"; H24.7).
   - **A short `/status`.** On Telegram, `/status` sends the header lines and the last 5 steps;
     `/status all` sends the full list (H24.2).
   - **The time between steps.** The aim is under 2 minutes between one step's end and the
     next step's start, the maintainer's own wait not counted. Nothing in the kit changes for
     it. Track 0 measures only what is not known, where the 309 seconds of a boxed read go, and
     the spec sets the criterion after it. If the aim cannot be met without the kit, the Day
     records the departure and parks.
   - **The switch log.** From Day 25 the switch log holds every command from the phone, sent
     during a run or with the driver off (H24.3).

12. **The loop: two settings in place of two parks** (Phase 6, Day 26; decided 2026-12-27). `on`
   already goes from step to step; what ends it is a park. Two optional settings in `driver.json`,
   the maintainer's config, let it go on past the two parks a fixed rule can answer:
   - one lets the driver merge a pull request that carries an `Oversized:` line;
   - one lists protected files, each by its exact path, that a pull request may change and still
     be merged. A folder is refused, and so is `plan.md`. A pull request that touches one protected
     file outside the list parks as today.

   Both are off when absent, and then every park is as it was. They act at levels 2 and 3 only,
   and they replace the park, nothing else: the required checks, the reviewer, the reviewed head
   and the evidence run stay. `on` prints each one in force, the switch log's `on` line carries
   it, and the merge's run-log line names the setting it stood on, so the record shows which
   merges no person was asked about. There is no second program beside the driver.
13. **The maintainer agent** (Phase 6, Day 27; decided 2026-12-27). A session of its own that
   answers one kind of park, a stuck session: one that ended normally with a `PARK:` line, or
   with neither a pull request nor a `PARK:` line. "The audit found nothing" is not one. A passed
   budget or time limit, an error result, a permission refusal, the usage limit and a step that
   failed twice stay the maintainer's.
   - **It chooses, the driver acts.** It picks one answer from a closed list, and anything else
     counts as stop. *Try again* and *answer the question* resume the step's own session
     (Recovery, rule 4), the second with the agent's text. *Ask for a small spec fix* starts a
     session that opens a `day-NN/spec-<slug>` pull request, which passes CI and the reviewer like
     any other. It starts only from a clean tree: the driver switches to `main` and leaves the
     stuck step's branch and pull request as they are; a dirty tree counts as stop. Once the fix
     is merged the stuck session is resumed, and it goes back to its branch and brings `main` in
     itself. *Stop* leaves the park to the maintainer.
   - **It answers inside the run that parked.** Unless it chose stop, the driver posts the answer,
     closes the park's issue, and the run goes on. After a crash or a restart nothing of this is
     resumed: the park waits for the maintainer.
   - **Never its to answer:** a token, a secret or a setting of the repository; `plan.md`; a red
     evidence run; the level; a merge. The driver cannot tell the first two from a `PARK:` line's
     free text: there the brief says stop, and the count is what shows whether it does.
   - **Its limits.** Off by default. It runs at levels 2 and 3, on the host, outside the
     sessions' container, with no tools: it reads what the driver gives it. The config holds its
     cost limit and the most answers it may give in a run, and it does not start without both. The
     same park of the same step gets two answers at most. The answer is on the park's issue, named
     as the agent's, before anything is done.
   - **Its brief is a role, not a person:** public, in the driver's repository beside the
     reviewer's, and an agent with cases.
   - **Counted before it is built in.** Track 0 makes its cases from the real stuck sessions of
     bearing and woordjes, each with the right answer written down from what settled it, before
     the first count. On the worst of three runs it must beat the fixed rule "always stop", and
     must never go on where the right answer was stop. If it does not pass, the Day closes with
     the count and no driver change.

**In the kit**, as ordinary `tooling/` pull requests. Each serves manual mode, and the driver
runs without them:

- A check that the dashboard has data after a merge, for the two failures only a person looking
  at the page caught (#78, #84).
- `setup-check.py` reports "do not allow bypassing" and each of the kit's checks required by
  name (Day 10). It does not report "a pull request before merging": the driver's own
  `protection` reads that one. The maintainer changes the settings; a script only reads them.
- The plan-auditor's report ends with one verdict line, `verdict: no plan change` or
  `verdict: plan change`, which a person reads at a phase's end in manual mode and the driver
  reads at level 3 (Day 17).
- Later, if the trial says the driver stays: the next step as fields in the `--out` JSON, so
  that the driver stops reading a sentence, and an "Unattended runs" table on the dashboard.
  Both reach into `scripts/spec-drift.py`, so they wait. This repository's dashboard already
  draws the second as "Can it run without a person?" (#115-#117); the kit's does not.

## Phases

Each phase is a series of <400-line PRs, so CI stays green. Days 1 to 25 have specs in
[`specs/`](specs/). The days after them are titles: each gets its spec when its turn comes.

### Phase 0 — The dry run
**Goal:** the driver reads a project and names the next action, and starts nothing.
- Day 1: the next step's sentence, a phase's end, the action from the project's state,
  `--dry-run`.
- Day 2: the preflight of a project's kit and of the installed CLI ("What the driver needs from
  the kit").
- **Done when:** on a project, `python run-steps.py --dry-run` prints the step
  `spec-drift.py` prints or a park with its reason, and its tests show it ran only reads.

### Phase 1 — Level 1: the driver starts steps, the maintainer merges
**Goal:** one day of a project runs with the maintainer only merging and answering parks.
- Day 3: the stop before the start: the config and the lock; the driver's settings (the halt
  hook, and the refusals of a merge, a push to `main` and an edit to the driver's folder);
  `halt` and `clear`, shown on a stand-in process; the live check that `--settings` hooks are
  added to the project's ("What to build", item 1).
- Day 4: one step: the preflight and the check of the driver's own repository first, the run
  log written first, the session (`--session-id`, `--permission-mode auto`), its PR found by
  branch and author, `PARK:`, the wait after a close until its evidence run is checked,
  `--once`; a halt during a real step.
- Day 5: parks: the run's issue, the `parked` issue and its reasons, when a park counts as
  answered, the phone's `STOP`, `off`; a halt's report on the run's issue.
- Day 6: the loop: the checks, a fix resumed twice at most, the merge waited for, the evidence
  run, `main` pulled, `on`.
- Day 7: recovery: every start reads the table of "Recovery"; `status` and the run log's report.
- Day 8: the trial's record: one day at level 1 in a project, what parked, what was refused,
  what it cost beside the baseline.
- **Done when:** the trial's day closed with its evidence replay green, and the record names
  every park and every permission refusal.

### Phase 2 — Level 2: the driver merges
**Goal:** a pull request that passes every gate and touches no human-only file merges without
the maintainer. Its days are built at level 1 while the trial's project runs on at level 1. The
level 2 merge is switched on in a run only when Levels' three conditions hold: `status` reports
15 of 15 counted from container sessions only, the sessions run in the driver's container, and
the project's `main` requires a pull request with no bypass ("Course correction after Phase 1",
and the container's correction above it).
- Day 9: Phase 1's leftovers: the usage limit's wait and retry (C08.15, H08.1); the driver's
  guard and halt hooks log each refusal to the driver's state folder, so a killed session's
  refusals are counted (H08.2); the halt tests that fail on and off, and the race they may show
  (H08.3); a test tying `status`'s level 2 count to the park sentence it counts (H08.4).
- Day 10: the session's container ("Where the driver lives"): the image; `on`'s preflight checks
  that Docker runs, the image exists and its Claude Code is the live-checked version; the driver
  starts each session in it with the mounts that section lists and kills it, `halt` included;
  Recovery reads a running container the log names as a live session; before a session, `on`
  checks from inside the container that the driver's folder cannot be written and that the
  project and `<state>/refusals` can; the usage limit is read from the container's Claude Code
  folder (H09.1); `status`'s level 2 count reads only container sessions. Apart, in its own
  track: `setup-check.py` reports "do not allow bypassing".
- Day 11: where am I, while a session runs ("What to build", item 6): the heartbeat; the
  session's events from `stream-json`, read line by line on the host; `status --watch`; the
  estimate with its n; the heartbeat comment and the one stale comment on the run's issue. Its
  tests: a long tool that prints nothing keeps the heartbeat going and is not stale before
  `stale_minutes`; a `STOP` issue still stops the session within a poll; `--session-minutes`
  ending a session mid-line keeps the events read so far; the `result` event's cost is the one
  recorded, whatever the events said; the image's Claude Code takes `stream-json --verbose`.
- Day 12: the reviewer (item 7).
- Day 13: the level 2 merge (item 8): the path check, the check of the driver's own repository
  before each merge, `gh pr merge --match-head-commit <sha>`; its spec carries `Replaces: C07.1`.
  It refuses to merge unless the three conditions hold.
- Day 14: the trial's record at level 2: what merged without the maintainer, what parked, what
  the reviewer found, what it cost beside the baseline and beside level 1.
- **Done when:** the level 2 trial's day closed with its evidence replay green, and the record
  names every merge the driver made, every park and every refusal.

### Phase 3 — Level 3: phases chain
**Goal:** the next phase starts when the plan-auditor names no plan change. Its first three
days are built here; the trial's project runs again for Day 18's record, after Day 17 has
merged, so no level 2 run stands on the old gate.
- Day 15: the level 2 gate by name (Levels, "The kit's checks"): `on` at level 2 refuses unless
  `main` requires a pull request, allows no bypass and requires each of the kit's checks by name,
  less those `waived_checks` names; `on` and the switch log print the waived ones; `status`
  prints the level `driver.json` names (H14.2) and a running reviewer's own line (H14.1). Its
  spec carries `Replaces:` for C13.3 and C13.7.
- Day 16: back one level on an escape (P54): after each close the driver reads the project's
  escapes and runs one level lower from the next step, writing the change in the switch log,
  until the maintainer raises it again; `status` counts level 3's entry, two phases in a row at
  level 2 with no escape, no merge by hand and no step at level 1.
- Day 17: the phase-end audit (item 9): at a phase's end the driver runs the plan-auditor in
  the container and parks with its report (P25); an audit with no findings parks too, and the
  run log counts how often (P37); at level 3, a verdict line of no plan change starts the next
  phase if its specs have merged (P53). The verdict line comes first, in the kit (H12.4).
- Day 18: the trial's record at level 3: two phases of the trial's project at level 2, then a
  phase end the driver chained; what it started, merged, parked and refused, what it cost beside
  the baseline and beside level 2. Before its first level 2 run, the maintainer extends the
  project's plan past its Day 24 and stops one real session with `STOP` (the session and its
  container both gone).
- **Done when:** the level 3 trial's day closed with its evidence replay green, and the record
  names every phase the driver started, every merge it made, every park and every refusal.
- **Not met as written** ("Course correction after Phase 3"): Day 18 closed with its evidence
  replay green and its record names every merge, park and refusal, but no step ran at level 3
  and the driver chained no phase. The level 3 Day is dropped.

### Phase 4 — Two gates, then the Telegram remote
**Goal:** first, two gaps the level 3 trial and the Phase 3 end audit showed are closed: a
phase's end the driver cannot walk past, and a host and a path check that a hook, a key of the
checkout's `.git/config` or a rename does not get round. Next, the driver's own faults a read of
the repository found (#374, P1 to P10) are fixed, so the Telegram trial runs on a driver that
decides from `main` as GitHub has it. Then the maintainer steers the driver from the phone, not only stops it, and
GitHub stays the record. "The switches" says what the phone does today; each Telegram Day's spec
brings its "From the phone" column up to the command it adds.
- Day 19: the phase's end at any step: the driver parks a phase's end, and runs its audit, at
  the new phase's first step of any kind, not only its spec step (H18.2). Its spec carries
  `Replaces: C01.3`.
- Day 20: the host's git and the path check: every git command the host runs on the project's
  checkout has the checkout's hooks and `core.fsmonitor` off; the level 2 path check reads every
  file of a pull request and a rename's old path. A `clean` filter in the checkout's
  `.git/config` still ran on the host's `git status` (H20.1), so the gate is finished on Day 21.
- Day 21: the host's own `.git` (H20.1): the host runs no git command against a `.git` a
  session can write, so no hook and no key of the checkout's `.git/config` (a filter, a
  `textconv`, `core.fsmonitor`, `core.sshCommand` and the rest) runs a program on the host. Its
  test plants each such key in a checkout and sees none of them run in any git command the host
  makes. Its spec chooses how (the host's own clone, fetched from GitHub; or the host's git run in
  the session's container) and how the Day 20 freezes move. The driver starts no session on the
  trial's project before this Day has closed (Levels).
- Day 22: the driver's own faults (#374, P1 to P10). A step is decided from the spec as it
  stands on `main` once the tree has moved there, not from the drift read before it moved (P1),
  and a pull request merged before its session ends is that session's pull request, not "no
  pull request" (P2). `halt` stops every container the driver started, each named and bounded by
  a timeout, and kills before it reports (P3, P4). A result line keeps a U+2028 inside its JSON
  (P5); the box's guard refuses the driver's folder, not a project path that ends in `/driver`
  (P6); a review at a run's start finds its state folders (P7); the merge wait reads a pull
  request's state before its paths (P8); `lock.release` retries on Windows as `lock.replace`
  does (P9); the own-repository check compares the origin's URLs normalised (P10). Each fault is
  a test seen red first; its spec says which, if any, are left to a later Day.
- Day 23: watch and stop: the maintainer's own bot, its token on the host only; `/status` and
  `/stop`; each command mirrored to the run's issue and answered once acted on. `/stop` halts
  as a `STOP` issue does ("What to build", item 10). The maintainer made the bot on 2026-12-12,
  before the Day; its Track 0 checks that bot live.
- Day 24: start and steer: `/on`, the park's answers as buttons, `/merge`, `/note`. A `/merge`
  is the maintainer's merge in both counts ("What to build", item 10).
- **Done when:** Days 19 to 24 closed with their evidence replays green, and a day of the
  trial's project runs with every command sent from Telegram and each one on the run's issue.
  `raise` and `clear` are not among them: they stay at the PC, and a day that needs one takes it
  there.
- **Met** (recorded 2026-12-20, "Course correction after Phase 4"). All six closing merges have
  a green evidence run (#359, #363, #373, #386, #393, #400). On 19 and 20 December bearing's
  Day 27 ran from Telegram: `/on`, `/status`, `/note`, `/stop`, three `/merge` and the park's
  buttons, each on the run's issue or the park's (`docs/trial/day-24.md`). "Each one on the
  run's issue" held for that day's commands only: one sent while the driver is off has no run's
  issue (item 10, as reworded). The Done-when named Days 19 to 22 until this change.

The freeze in force is C22.22, the latest of the line that began at C03.9 and has been rewritten
11 times; beside it stand C12.20, C13.17, C20.3 and C20.7. Nothing built on Days 21 to 24 is
frozen byte for byte. Each spec that changes a frozen file says how its freeze moves.

### Phase 5 — The phone run with nobody at the PC
**Goal:** a Day of the trial's project that the maintainer runs from the phone alone. Day 24's
trial ran from the phone, but the main session at the PC told the maintainer each moment: when a
pull request was ready, when a step had started, what to send next. Issue #399 holds what that
day found, 15 items; Day 25 takes items 1 to 5 and 12.
- Day 25: the phone that says what is happening: the driver's own messages, the bot read before
  each start, what a stop leaves, a short `/status`, the time between steps, and every phone
  command in the switch log ("What to build", item 11). Its trial is a Track L, as Day 24's was:
  one more Day of bearing. Bearing has no Day left; adding one is the maintainer's, and the
  trial waits for it.
- **Done when:** Day 25 closed with its evidence replay green, and one more Day of the trial's
  project runs from the phone at level 1, the level in force. The PC is
  touched only to start `listen`, for `clear` and `raise`, and for the one command a stop's park
  names.

### Phase 6 — The loop, and who answers a park
**Goal:** the driver goes on past the parks that need no person, and leaves the rest to the
maintainer. Its reason is the woordjes run ("Course correction after Phase 5").
- Day 26: the loop with settings only: an `Oversized:` pull request and a protected file listed in
  advance are merged at levels 2 and 3 ("What to build", item 12).
- Day 27: the maintainer agent for stuck sessions, counted first on the real parks ("What to
  build", item 13).
- **Done when:** Days 26 and 27 closed with their evidence replay green; with neither setting and
  no agent in the config, every park is as it was before Day 26; and the agent's count is
  recorded, whether it passed or not. A run on a real project is not part of it: until one has
  used them, both stand under "Unverified".

## Stopping points

- **Day 8 (the level 1 trial's record) is a stopping point.** The plan-auditor reads the whole
  plan against the code, and Phase 2 is specified only once the maintainer lifts the stop.
  Lifted by "Course correction after Phase 1".
- **Day 14 (the level 2 trial's record) is a stopping point.** The same reading, before Phase 3.
  Lifted by "Course correction after Phase 2".
- **Day 18 (the level 3 trial's record) is a stopping point.** The same reading, before Phase 4.
  Lifted by "Course correction after Phase 3".
- **Day 25 (the phone run's record) is a stopping point.** The same reading, of the whole plan,
  at its close; nothing is specified after it until the maintainer lifts the stop. Day 24 ended
  Phase 4 and was not one: its end had the plan-auditor's reading of the phase, not of the plan.
  Lifted for Phase 6 only by "Course correction after Phase 5"; the project had ended here
  ("Course corrections", 2026-12-26).
- **Day 27 (the maintainer agent's count) is a stopping point.** The same reading, of Phase 6 and
  what it changed; nothing is specified after it until the maintainer lifts the stop.

**When `plan.md` may change** (decided 2026-11-16). A plan-change PR that adds or moves work
opens only at a phase's end or a stopping point named here, beside the plan-auditor's reading.
Between them, a plan-change PR only makes `plan.md` say what the merged code and specs already
do: a stale line, a contradiction settled toward the tested behaviour, a decision already taken.
It adds no Day and moves none. A decision that becomes lasting behaviour becomes a commitment in
the next plan-change PR; detail may stay `Plan: none` with its reason. Settled at Day 18's stop:
a Telegram `/merge` is the maintainer's merge in both counts ("What to build", item 10).

## Course corrections

<!-- Added by plan-change PRs, newest first: what a stopping point or audit found, and what the
maintainer chose. Empty at the start. A stop's decisions go under their own heading,
"## Course correction after Phase N", N the stop item's phase: that heading lifts the stop. -->

### 2026-12-26: the project ends here

The plan-auditor read the whole plan at Day 25's stop, on `main` at 344c7b05: 10 findings,
`verdict: plan change`, two of them blocking the stop's lifting. The maintainer chose to stop: fix
what is important, close the rest, and take any further work to another repository.

- **The stop at Day 25 is not lifted.** No Day is specified after it. (Lifted the next day, for
  Phase 6 only: "Course correction after Phase 5".)
- **Phase 5 is closed with its Done-when not fully shown.** Bearing's Day 28 ran on 2026-12-21
  with every command sent from Telegram and four pull requests merged by `/merge`
  (`docs/trial/day-25.md`). A session at the PC still started `listen` and watched the run, a
  stop's park named no command (H25.4), and the three gaps between steps were 140, 153 and 147
  seconds against an aim of 120, so C25.19 stays unticked.
- **No open hand-off is a fault that matters while the driver is off,** so no code changes.
  Closed, as answered or accepted: H15.4 (the token holds no Administration, "Decisions for the
  maintainer"), H18.4 (the waiver stays), H19.1, H24.4, H24.8 (#430), and H25.6 (the README, in this change).
  Declined, not fixed: H15.5, H16.2, H16.3, H18.3, H24.9 and H25.1 to H25.5. The
  dashboard goes on drawing these open: its ledger closes a hand-off only when a later Day's spec
  cites it, and there is none.
- **Before anyone runs this driver again,** read H25.4 (a `/stop` after a commit leaves a branch
  the park names no command for), H25.1 (`halt` at the PC makes the next `on` park twice) and
  H16.2 (`status` can print level 3 with level 2 in force). The driver changes merged after
  Day 25, #424 to #448, have run on no real project, and the reviewer still uses the step's
  token, since `container_review_secrets` was never set.
- **One change after it, the same day.** The maintainer asked for a first run at level 3 on a
  new project, as a test, and chose to build what it needs here: `waive_earned_counts`
  ("Levels", `specs/changes/waive-earned-counts.md`). Nothing else is reopened.

### 2026-12-13: the driver's own faults before Telegram

After Day 21 closed, a read of the whole repository found ten faults in the driver itself,
three of them not yet reproduced (P5, P7, P9; P1 to P10 of issue #374, which gathers the open
work of #325, #371 and #372). Two decide
wrongly on an ordinary run. The first step of a run is decided from the drift read at
preflight, before the tree moves to `main`, so a pull request merged on GitHub while the checkout
was on its branch gives a sentence from the spec as it was before the merge (P1). A pull request
merged before its session ends is listed as no pull request, and the run parks: it happened
twice in the level 2 trial, with no Defect or Hand-off line (P2;
`specs/day-14-the-level-2-record.md`). The other eight are `halt` and the boxed helpers
(P3, P4), a dropped result line (P5), the box's guard (P6), the state folders at a run's start
(P7), the merge wait's order (P8), the lock on Windows (P9) and the own-repository check (P10).

The maintainer chose, when asked on #374 (2026-12-13): **P1 to P10 are one Day of `plan.md`,
through a plan-change PR**, not a short spec each; and **it is Day 22, before Telegram**, which
moves to Days 23 and 24. The other place offered was Day 24, after Telegram, which keeps their
numbers but leaves the Telegram trial day to run with P1 and P2 in the driver. N45, N49, N50
and N54 move with Telegram; N55 to N57 are Day 22's.

This change adds a Day and moves two between stops, a departure from "When `plan.md` may
change" (Stopping points), as the change of 2026-12-12 was. The maintainer chose it: Phase 4's
end needs a day of the trial's project run by the driver, which P1 and P2 would decide wrongly.

### 2026-12-12: the host's own `.git` before Telegram

Day 20 turned the checkout's hooks and `core.fsmonitor` off for every git command the host runs.
Its spec then saw, in a scratch clone with `filter.x.clean` in `.git/config` and
`*.txt filter=x` in `.gitattributes`, the host's `git status --porcelain` run the filter's program
with both off (git 2.54.0.windows.1, 2026-12-11; `specs/day-20-the-hosts-git-and-the-path-check.md`,
"Assumed"). A session in the container can write the checkout's `.git`, so it can still have the
host run a program of its choosing, outside the container, on the machine where Day 22 puts the
bot's token. Day 20's close (#363) left it to Day 21's spec, kept N52's stop on driver runs in
force as a recorded departure, and named this sentence's wording as the maintainer's.

The maintainer chose, when asked at the start of Day 21's spec (2026-12-12):

- **The gap is closed before Telegram.** Day 21 is the host's own `.git` (N53); Telegram moves to
  Days 22 and 23, and N45, N49 and N50 move with it. The other choices offered were a Day 21 that
  only narrowed the gap beside Telegram, and accepting it as a risk on a pilot repository.
- **N52 now runs to Day 21's close.**
- **For the Telegram Days, decided early:** `/stop` halts as a `STOP` issue does (N54); the
  running driver reads the bot at its poll, a command older than the run is dropped, and nothing
  answers while the driver is off, so Day 23's `/on` will need a listener of its own; the bot
  does not exist yet and is made in Day 22's Track 0.

Found while asking, not decided by anyone: the driver passes the secrets file named in
`driver.json` (`container_secrets`) with `--env-file` (`driver/box.py:23`, `driver/once.py:686`),
so its contents are in the container's environment and the bot's token cannot go there; item 10
now says so.

Left open, the maintainer's: the host also runs the project's own `scripts/spec-drift.py` from
the tree a session writes (`driver/preflight.py:43-52`), which Day 21 as written does not change.
Whether that too is closed before the bot's token lands on the host is to be settled before
Day 21's spec.

This change adds a Day and moves two, between stops: a departure from "When `plan.md` may change"
(Stopping points), which allows that only at a phase's end or a named stopping point. The
maintainer chose it, as Day 20's close expected: waiting for Phase 4's end would have left
Telegram's Days built with no driver run allowed to try them.

### 2026-12-02: this repository's folders, one area each

The maintainer decided on 2026-12-02 that this repository's files move into one folder per area,
before Day 17's spec opens:

- `driver/`: the driver's modules, with the `hooks/`, `rules/` and `docker/` it ships to the
  sessions it starts, and its tests;
- `tooling/` (today `scripts/`): the workshop that runs this repository's Days (the gates, the
  breaks, the close, the guards, the agents' counts), with its tests;
- `dashboard/`: the page's build, the page (today `docs/dashboard/`), `spec-drift.config.json`
  (which also holds the `frozen` list and the areas that `invariants.py`, `pr-names.py` and
  `seen-red.py` read, so its move changes those gates too) and its tests;
- `specs/`, `docs/`, `.claude/`, `.github/`, `run-steps.py`, `plan.md`, `CLAUDE.md`, `AGENTS.md`
  and `README.md` stay where they are.

This is the maintainer's choice, not something the code required, and it has a cost. This
repository was set up from the kit (`docs/kit.md`), and after the move it no longer looks like a
kit project: a fix made here to a script that came from the kit has to be ported to the kit with
its paths translated, and a kit change brought here the same way. The driven projects do not
change: the driver's preflight checks only their own `scripts/spec-drift.py`,
`scripts/pr-names.py` and `.github/workflows/evidence.yml` (`driver/preflight.py`), and the
driver never drives this repository (P08), so the lines of this plan that name a project's `scripts/`
stay true.

It adds no Day and moves none, but it is a departure from "When `plan.md` may change" (Stopping
points): it records area work still to come, between stops, where the rule allows only what has
already merged. The maintainer chose to record it here first. The move is area work, in five pull
requests after this one, each a move with the docs that name the moved paths changed in the same
pull request. One exception to "frozen" is decided now: the contract test hard-codes
`scripts/spec-drift.py` (`tests/test_contract.py`, twice), so the pull request that moves that
script may change those two path lines and nothing else of the test, and may move the test with
the `frozen` pattern changed to follow it; `tests/test_kit_copy.py` names the same path. A replay of an old merge must still find its files, so
the first of them adds a map from each old path to its new one, with the commit of the move.
No commitment changes; P08 and the driver's behaviour are untouched.

### 2026-11-16: when the plan may change; lines brought to the code

`plan.md` changed four times after the start, three of them in two days, and the plan began to
follow the work (#212, S7). From now on it changes as "Stopping points" says: work is added or
moved only at a stop; between stops, only to match what merged. This change is of the second
kind and adds no Day:

- The merge gate is written down ("Who does what"), as `CLAUDE.md` says it since #219.
- The reviewer's findings in one pull request comment, decided 2026-11-15, is a commitment (item 7).
- Lines corrected to the code: the session's output is `stream-json` (item 2, "Where the
  driver lives", "Where am I"); the run log records more than three things ("Recovery"); the
  usage limit parks at once past `--limit-hours`; an open park of the step's own title is waited
  on, not commented on; the repository is public; Days 1 to 12 have specs; the reviewer's start
  is checked on 2.1.322.
- Kept, for Day 13 to build: the driver never drives its own repository (P08) and the session
  installs the project before its tests (N10).
- The Telegram remote waits for Day 14's stop.


The Day 8 trial's sessions ran for minutes with nothing to show for them: `status` named the
step and a cost of $0.00, and a session at work looked like one that hangs. The maintainer asked
for a progress display after it, agreed on 2026-11-12 to build it after Day 10's close, and chose
on 2026-11-13 to put it first in what is left of Phase 2, so the reviewer, the merge and the
level 2 trial are built and watched with it: "Where am I, while a session runs" and Day 11.

- **The days move up one:** the reviewer is Day 12, the level 2 merge Day 13, the level 2
  trial's record Day 14 and the stopping point with it; Phase 3 is numbered from 15.
- **Hand-offs follow their work, not their number.** The closed specs are not edited: H10.1
  (`live-check` run in the image) goes to Day 13, the merge; H09.2 (the usage limit met by a
  headless session) and H10.2 (the container's sessions in the record) go to Day 14, the record.
  Where Days 9 and 10 name "Day 11", they mean the reviewer, now Day 12. The commitments'
  `owner_day` in `specs/plan/promises.json` move with them.
- **Nothing is estimated in dollars.** Only the `result` event carries the cost; the events give
  tokens and times. The estimate is of time, with its n, and none under three sessions.
- **Not in this change:** a page in a browser. It may come later, read-only, from the same files.

### 2026-11-11: the sessions run in a container, not as a second Windows account

Day 10's first spec (a second Windows account) was audited before any work: starting a process
as another user from a non-elevated Python needs `CreateProcessWithLogonW` through `ctypes`, a
job object to kill it, a stored password and `icacls` grants into the maintainer's profile, and
none of it could be tested in CI or before the account existed. The maintainer chose the
isolation table's other row, the container ("Where the driver lives"). It gives what the second
account was for: a session cannot write the driver, its hooks, the halt file or the run log, and
holds only the fine-grained token, not the maintainer's `gh` login (today `repo` and `workflow`
scopes, as the repository's owner). It also keeps the session out of the rest of the PC, and the
driver's code stays with pipes and `docker kill`, which CI's Linux runners can run.
Three lines of "Course correction after Phase 1" change with it. "One GitHub account, two
Windows accounts" now reads: one GitHub account; the container holds a token of it, and the PRs
stay the maintainer's, so `--author @me` holds. "The count, the second account and the
protection" now reads the count, the container and the protection. "Two settings outside the
repositories" are now Docker Desktop with the two secrets, and `main`'s protection with no
bypass. And the count: the 15 are counted from container sessions only, from Day 10 on, so the
Day 8 trial's 3 do not count (Fable's audit of this PR, the maintainer's choice). Before this
merged, a spike ran real `claude -p` sessions in the container ("Where the driver lives", "Shown
on 2026-11-11"); the push with the fine-grained token is still to be shown ("Unverified").

## Course correction after Phase 5

The project ended at Day 25's stop on 2026-12-26 ("Course corrections"). The day after, the first
run at level 3 on a new project, woordjes, closed all seven of its Days in 17 hours. Its run log
holds 41 merged pull requests, 35 of them merged by the driver, and 12 parks. A script beside it,
outside both repositories, asked an agent about nine of the parks and did what it chose: it merged
the other 6 on the agent's answer. A forty-second pull request, the spec fix below, was opened by
hand. The maintainer chose (2026-12-27) to bring that loop into the driver, and **lifts the stop at
Day 25 for this work only**: Phase 6, Days 26 and 27.

What the run showed, recounted from its run log and the script's answers:

- **A fixed rule is enough for half of the parks.** Six of the 12 were merge parks, 4 on
  `Oversized:` and 2 on a protected file, and the agent answered "merge" to all six. A setting does
  that without a session. The six answers cost $6.68 of the agent's $9.12 at list prices.
- **The agent only ever said stop to a stuck session.** Three sessions parked themselves, and a
  person settled each: two needed a push of a workflow file, which the token refuses on purpose,
  and one needed a one-line fix to a Day's spec, an answer the script did not have.
- **The other three:** a reviewer's blocker, a false alarm since fixed (#456), and
  "every day is done".

What was decided, by who answers a park:

| Who | Answers | From |
|---|---|---|
| two settings | an `Oversized:` pull request; a protected file listed in advance | Day 26 |
| the maintainer agent | a stuck session: try again, answer its question, ask for a small spec fix, or stop | Day 27, if its count passes |
| the maintainer | everything else, and always: tokens and secrets, `plan.md`, a red evidence run, raising the level | |

- **The order is the settings first,** then the agent, counted on real parks before any of it is
  built into the driver. "What to build", items 12 and 13, says what each is.
- **The agent is not the one that ran on woordjes.** That one predicts the maintainer from their
  own messages, and on 66 of their real replies it did no better than always saying yes. The new
  one has a role and a public brief, and holds nothing about a person.
- **The sample is small.** The two real run logs, bearing's and woordjes's, hold nine stuck
  sessions, "the audit found nothing" left out, and three of the nine waited for a push the token
  refuses. A count on nine cases can show that the agent is unfit; it cannot show much more. If it
  fails, Day 27 closes with the count as its result and the agent is not built.
- **Left out:** "the audit found nothing" goes on parking; the PC is not kept awake by the driver;
  no trial on a real project is a Day of this plan, since woordjes and bearing have no Day left.
- **Stale lines corrected:** level 3 has now chained phases on a real run ("Levels",
  "Unverified"), at a level whose counts were waived, not earned.

## Course correction after Phase 4

Step 6 ran on 2026-12-20 on `main` at `d1cb5494`: one plan-auditor run, on Phase 4 and on what
comes next, with issues #399 and #374 as input. It gave 11 findings and `verdict: plan change`;
one finding blocked a Day 25 as #399 worded it. Phase 4 was not a stopping point, so the whole
plan was not read. The maintainer chose (2026-12-20):

- **Phase 4 is met** (Days 19 to 24): the record is under its Done-when.
- **Day 25 is a new Phase 5 of one Day, "The phone run with nobody at the PC",** and a stopping
  point: the plan-auditor reads the whole plan at its close. Its trial is a Track L, at level 1.
  When asked, the maintainer added the park's command to the Done-when's list: after a `/stop`
  that killed a session the branch stays, and only the PC removes it.
- **Day 25 takes #399's items 1 to 5 and 12,** with H23.1 (a `/stop` during the wait for the
  usage limit) as part of item 2, and H24.10 (the patch in `test_telegram_off.py`). "What to
  build", item 11, says what each is. Items 6, 7 and 8 are out: they change what the driver does,
  so each is a short spec or a Day, not an area PR, and they wait in #374; 7 waits there behind
  I1, since no count of the reviewer is trusted before it.
- **What a stop leaves** (the audit's finding 4). #399 asked that a stop put the project back on
  `main` and that "stop, then on" start the step with no park. Four things in force say
  otherwise: C05.11, S-switch-log.1 and `driver/tests/test_once_stop.py`, which C22.22 freezes,
  hold the log at `start`, `pid`; C01.5 and C22.3 park a branch of the step with no commit; Recovery's
  rules 4 and 7 allow no second session and no deletion; and a halt is sticky until `clear`. The
  maintainer kept the branch rule and changed the log (Recovery, "What a stop leaves"), so N54
  holds: a `/stop` and a `STOP` issue leave the same things. Day 25's spec carries a `Replaces:`
  for C05.11 and S-switch-log.1 and releases `test_once_stop.py` from the freeze;
  `driver/tests/test_switch_log.py` asserts the same two lines. Whether `halt` at the PC writes
  the end line too is the spec's to say: if it does, C04.12 and the frozen `test_once_halt.py`
  join them.
- **Time** (finding 5). No change to the kit, and no gate on minutes. Already known, so Track 0
  does not measure it: a boxed read of bearing took 309 s and 62 s on the host
  (`specs/day-21-the-hosts-own-git.md`); the read's cache goes to a temporary folder and is
  discarded each time (`driver/preflight.py`); between two steps the driver reads twice, once
  in `driver/loop.py` and once in `driver/once.py`, the second added by C22.1; C22.8 bounds a
  read at 900 s. The spec says where "a step's end" is counted from: the trial's waits were
  counted from the merge. A fix has to stay inside C21.4 and N53 (the read runs in the box) and
  C02.3 (the project is not written).
- **The switch log holds every phone command, from Day 25;** N45 says what is true until then.
  Days 23 and 24 quote N45's first words in their `Plan:` lines, and closed specs are not
  edited: the old words are in N45's `change` note. P20 is reworded the same way.
- **Bearing's audits that never ran** (the ends of Phases 16 and 17, the spec-auditor on Day 26;
  #399 item 10) **are waived.** Nothing is built for them.
- **H24.11, the freeze list:** the rings are redrawn so that a planned release reads apart from
  a real rewrite, a light `dashboard/` PR after this change merges and before Day 25's spec. The
  list file `invariants.py` would read from `main` is not built: the plan-auditor's estimate is
  that it pays from five Days that release frozen files, and the plan names one.
- **Hand-offs nothing owned:** H20.3, H23.2 and Day 24's limits with no id (the listener's two
  races, an undated queued `on:<n>` press, `spec-drift.py` naming a Track 0 with no pull request
  as the next step, C07.6's race line held only at `a883be1`) go into #374. H18.3 stays in
  "Unverified".
- **#374's Z4, the split of `driver/once.py` and `driver/loop.py`:** put off to Day 25's stop, as
  needing a Day: 223 of the 563 unpinned recorded breaks found their text in those two files, and "A
  track's breaks replay" is a required check. **Decided 2026-12-23: area pull requests, not a Day.**
  The split changes nothing the driver does. First the replay learns to follow a break's text to the
  file it moved to (243 unpinned breaks by then, 218 of them read by the check); then the two files
  are split, in separate pull requests.
- **The trial's cost** (`docs/trial/day-24.md`): $7.15 logged over the 3 pull requests the run's
  sessions made, $2.38 each beside the baseline's $1.86. The record does not count replies.
- **For Day 25's spec, from the audit.** Frozen tests call `park_issue` and `wait_merge`
  positionally (D24.10), so a new parameter is keyword-only. The bot has one reader at a time.
  Nothing of Days 21 to 24 is frozen byte for byte. A Track 0 with no pull request makes
  `spec-drift.py` print it as the next step all Day, as on Day 24. The command a stop's park
  names cannot be a switch of `run-steps.py` (rule 7, P48): it is git's, typed at the PC, and on
  the trial it took a checkout of `main` and a branch deletion. The short `/status` changes
  C23.14, in force, and needs its `Replaces:`. Seven commitments are due on Day 25 (N58 to
  N64), and a Day holds at most 24 criteria; N63 is due as soon as Day 25's spec exists, so the
  spec's own pull request names it or lists it in `specs/plan/overdue.json`, before Track 0 has
  measured anything.
- **Stale lines corrected:** Days 1 to 24 with specs; Phase 4's Done-when and its bot; the
  freeze in force; "What a halt does" on a stop from the phone; the host's git and the boxed
  `spec-drift.py` in "What this does not stop"; "Unverified" from Day 24's record; the README's
  Findings gain Day 24.

## Course correction after Phase 3

Step 6 ran on 2026-12-10 on `main` at `c04a16a9`: two plan-auditor runs (Phases 3 and 4; the
whole plan), both ending `verdict: plan change`, and the three end-of-phase auditors, each from
a fresh context (security-ops "Unsafe for more autonomy"; architecture and agentic-engineering
"Promising"). Phase 3's Done-when was not met. The Day 18 trial on bearing (2026-12-08) ran one
phase at level 2, an escape lowered the level to 1, and no step ran at level 3. The maintainer
chose:

- **Level 3 is built and tested on fakes, not shown on a real run, and its Day is dropped**
  (H18.1). C17.11 to C17.14 show the chain; nothing else does. A rerun on bearing would need the
  level raised, 12 more unchanged merges at level 1 (the count is 3 of 15: bearing #183, merged
  by hand with the driver off, reset it), two phases at level 2 with no escape, then a phase to chain
  and one to chain into, on a plan with no Day left; bearing's Days 23, 25 and 26 each had an
  escape. N43 and P53 carry the change. H18.3's untested paths stay in "Unverified".
- **A phase's end is carried by the new phase's first step of any kind** (H18.2): Day 19, with
  `Replaces: C01.3`. Today only a Day's spec step carries it. In the trial the specs of
  bearing's Days 25 and 26 had merged ahead on their own `day-NN/spec-*` branches (#161, #162),
  so the ends of Phases 16 and 17 parked nothing and ran no audit, and those Days' closes filed
  the missing audits as escapes (D25.1, D26.1). The code changes, not the set-up: at level 2 the
  skip is a merge run across a phase boundary with no park. "Write its day spec" is not one of
  those steps (struck at the Phase 4 audit): the kit's JSON names no phase for a Day with no
  spec, so the driver would park "names no phase", not the phase's end; given a phase, level 3
  would chain into a phase with no spec. A phase whose whole first Day merged with the driver
  off still carries no end: the driver sees only the step after it (Day 19's Out of scope).
- **The host's git and the path check, Day 20.** Two findings of the end-of-phase auditors,
  read from the code and not run. The host runs git on a checkout a session can write, with the
  checkout's hooks and `core.fsmonitor` live, at every level. The level 2 path check reads
  `gh pr view --json files`, which gives at most 100 files and a rename's new path only: on
  this repository's #338 it would have read 100 of 132 files and no `scripts/` path, though 62
  files moved out of `scripts/`. The driver starts no session on the trial's project before Day
  20 has closed. What a failed read of the files does is Day 20's spec to say. What Day 20
  leaves open is in "What this does not stop".
- **Phase 4 is Days 19 to 22:** the two Days above, then Telegram as Days 21 and 22.
- **A Telegram `/merge` is the maintainer's merge in both counts** ("What to build", item 10),
  as the two counts already read a merge the driver did not make.
- **The three end-of-phase auditors stay a step 6 run by hand.** "Run by themselves" is struck
  from "Who does what" (P25): nothing in the driver starts them, and no Day builds it.
- **`raise` and `clear` stay at the PC.** `raise` is in the switches table, and Phase 4's
  Done-when allows both. A halt is sticky until `clear`, so a day that uses `/stop` goes on
  from the PC.
- **The trial's cost** (`docs/trial/day-18.md`): $21.21 over the 8 pull requests the run's
  sessions made, $2.65 each beside the baseline's $1.86, and 471 replies, 58.9 each beside
  34.4. The record's 29.4 divides by all 16 of bearing's merges of that day, 8 of them made by
  hand outside the run. The trial raised both of P55's numbers.
- **The post-merge evidence replay, counted again:** in Phase 3 the rehearsal found 1 defect
  (Day 15) and the replay after the merge none (`phase-table.py --phase 3`); since Day 12, 4
  against 0. Nothing was decided against it, so it stays.
- **Left to the specs of Days 21 and 22:** where a command sent while the driver is off is
  mirrored, since no run's issue exists then; what listens for `/on` with no autostart (P49);
  which of `status`'s lines a `/status` sends; where the bot's token is kept out of every
  session's reach, and that another chat's command is ignored; whether a park's button also
  starts `on`; whether `/merge` may merge a pull request that touches a human-only path. And
  bearing has no Day left: the maintainer adds one for the Done-when's day, which runs at level
  1 as things stand (the level in force is 1 and the count 3 of 15).
- **The maintainer's, with no Day:** H15.4, H15.5, H16.2, H16.3, H17.5, H17.6, H18.4, and issue
  #325 (the improve loop's findings). The rest of what the five reports found is in this
  change's pull request, each with why it was not taken.
- **Stale lines corrected:** Days 1 to 18 with specs; the defect fields and the plan-auditor's
  verdict line in "What the driver needs from the kit" (H16.1's second half); a park's answer
  starts nothing by itself; "Unverified" from Day 18's record; the README's Findings gain
  Day 18.

## Course correction after Phase 2

Three plan-auditor runs on 2026-11-22 (`main` at `a2d2677`: Phase 2 as it ended, Phase 3, the
whole plan) found Phase 2's Done-when met, but thinly: the driver made one merge on its own
(bearing #154), and #153, on the same level 2 day, was merged by hand. Phase 3 had a goal and no
Days. The maintainer chose the audits' recommendations:

- **Phase 3 is Days 15 to 18, the gates before the chaining.** The level 2 gate by name, back
  one level, the phase-end audit, then the level 3 trial's record, a stopping point. The
  Telegram remote follows as Phase 4 (Days 19 and 20), after that stop.
- **Level 3 is entered after two phases in a row at level 2** with no escape, no merge by hand
  and no step at level 1. On bearing a phase is one Day, so "one whole phase" was one clean Day.
  The escapes that count are the project's. Level 3 starts a phase only if its specs have
  merged; otherwise it parks as today, and writing specs stays with the maintainer.
- **Level 2 refuses a missing merge gate, narrowly.** `on` asked only whether `main` requires
  some check (H14.3): a project that required only its tests would pass, and the driver could
  merge a pull request whose "Frozen files stay unedited" is red. Refusing on every failing line
  of `setup-check.py` would refuse bearing for good (it has no breaks replay) and refuse on Pages
  and placeholders, which have nothing to do with a merge. So the driver reads the kit's checks
  by name, with `waived_checks` for the exceptions (Levels).
- **The post-merge evidence replay stays.** From Day 12 to Day 14 the rehearsal before a merge
  caught 3 defects and the replay after it none (`phase-table.py`). Three Days are few; on
  bearing the driver waits for that run, P54 counts a failed one as an escape, and bearing has
  no rehearsal check. Day 18's stop counts again (counted: "Course correction after Phase 3").
- **The open-work issues stay closed.** The maintainer closed #211, #212 and #213 (2026-11-16,
  2026-11-19) with 33 boxes unticked. What Phase 3 needs from them is in its Days: the gate
  (H14.3), `status`'s level and reviewer lines (H14.1, H14.2), back one level (P54), the
  phase-end audit (H12.4), the `STOP` test before the level 3 trial, and Telegram (Phase 4). The
  rest is dropped; a new leftover goes into its Day's Notes as a hand-off (`CLAUDE.md`). Day
  14's spec still sends bearing's breaks replay and `GH_TOKEN` to #213, and closed specs are not
  edited: the first is now a case for `waived_checks`, the second stays the maintainer's.
- **The maintainer's, with no Day:** H09.3, a resumed fix that meets the usage limit and a
  `STOP` during the wait; the usage limit's wait, which no session has met live; `GH_TOKEN`,
  loaded by hand before each `on`.
- **Stale lines corrected:** Days 1 to 14 with specs; what `setup-check.py` reports;
  "Unverified" from Day 14's record (`docs/trial/day-14.md`); the README's Findings gain Day 14.

## Course correction after Phase 1

Three plan-auditor runs on 2026-11-11 (`main` at `5355b29`: Phase 1, Phase 2, the whole plan)
found Phase 1's Done-when met, and found the following. The maintainer chose the whole-plan
audit's recommendation: change course, do not go straight to level 2.

- **The level 2 count stays at 15.** The trial gave 3 of 15. The trial's project runs its next
  days at level 1 with the maintainer merging, while Phase 2's days are built here; the count
  is the project's run log's. Phase 2's merge is built but not switched on until the count, the
  second account and the protection all hold (Levels).
- **One GitHub account, two Windows accounts.** The second Windows account's `gh` login is a
  fine-grained token of the maintainer's GitHub account, scoped as "The token" says. The PRs the
  sessions open stay the maintainer's, so the driver's `--author @me` and Recovery's "an open
  pull request from the maintainer's account" hold. A second GitHub identity is the dropped
  plan's code-owner review and is still not needed ("What this does not stop").
- **The maintainer owns two settings outside the repositories:** the second Windows account, and
  the trial project's `main` protection with administrators not allowed to bypass. On
  2026-11-11 `bearing`'s `main` required a pull request but `enforce_admins` was false.
- **Owners for what Phase 1 left with no day:** H08.1 to H08.4 go to Day 9; the bypass line of
  `setup-check.py` to Day 10; the level 2 merge's `Replaces: C07.1` and its check of the
  driver's own repository before a merge to Day 12. H08.5 (`auto` mode did not refuse a file
  write that D03.13 says it did, on 2.1.170) is a question for Day 9's audit, on 2.1.322.
- **The kit copy is split** (#134, #135): "How it is kept" now says how a newer kit is tested.
- **Stale lines corrected:** the step on standard input, the polled checks, the refusals' place,
  Days 1 to 8 with specs, the CLI version, the "Still open" decisions taken by the trial, and
  "Unverified" from the trial's record (`docs/trial/day-08.md`).
- **Not settled here:** the Phase 1 audit read the replay history as saying breaks of C04.7,
  C04.8 and C07.5 no longer apply at #130; the whole-plan audit read none at #136. That is a
  spec-change matter, checked against `replay-history.json` before any PR.

## Day-by-day specs

The phases are broken into day specs in [`specs/`](specs/). Read
[`specs/README.md`](specs/README.md) for the workflow.

1. Phase 0: Days 1-2.
2. Phase 1: Days 3-8. **Stop and evaluate.**
3. Phase 2: Days 9-14. **Stop and evaluate.**
4. Phase 3: Days 15-18. **Stop and evaluate.**
5. Phase 4: Days 19-24.
6. Phase 5: Day 25. **Stop and evaluate.**
7. Phase 6: Days 26-27. **Stop and evaluate.**

## Removing it

The driver is outside the kit and outside every project it drives.

- **Not running is already off.** No project holds a file, a hook or a setting of the driver's,
  so with the driver stopped a project works as it does today.
- **Removing it is deleting its folder**, revoking its two tokens, and deleting its image and its
  secrets file. Nothing is reverted in the kit or in a project.

| Part | Where it is | On removal |
|---|---|---|
| the driver, its switches, its settings and rules, the reviewer's brief, the human-only list | the driver's repository | deleted with it |
| the halt file, the lock, the run log | the driver's folder, not committed | deleted with it |
| the fine-grained token | the maintainer's GitHub account | revoked |
| the Claude Code token (`claude setup-token`) | the maintainer's claude.ai account | revoked |
| the secrets file holding both tokens | the maintainer's PC, outside every repository | deleted |
| the session's image | Docker Desktop on the PC | deleted (`docker image rm`) |
| the `parked` label and the runs' issues | the project, on GitHub | closed by hand; they are history |
| pull requests the driver merged | the project | ordinary merges; they stay |
| branch protection: a pull request required, no bypassing | the project's settings | changed back by hand if wanted |
| the kit's `tooling/` pull requests above | the kit | kept: they serve manual mode |

- **Rule for the kit:** no pull request there is made for the driver alone. What the driver
  needs from a project it reads: `CLAUDE.md`, and what `spec-drift.py` writes.
- **Rule for the driver:** it holds no rule of the workflow. When the kit changes the order of a
  day, the driver changes nothing. When the kit rewords the next step, the driver's test fails
  in its repository, and on a project it parks.

## Decisions for the maintainer

Decided 2026-11-06:

- **The repository.** The driver has one of its own, `agentic-workflow-driver`, public (decided
  private; public since GitHub Pages hosts its dashboard, corrected 2026-11-16), set up from the
  kit as a project and built through day specs, with this document as the base of its `plan.md`. The kit stays
  the source of the workflow's rules.
- **The order.** Level 1 is built first. The clean-tree checks stay. A day whose audit opens no
  spec-change PR parks.
- **Permission mode.** The level 1 trial runs its sessions in `auto` mode. A refusal that stops
  a step is a park, and the run log counts them. If they become frequent, the driver's report
  says so and the maintainer decides. The driver never changes the mode, and nothing falls back
  to `bypassPermissions`. It passes `--permission-mode auto` on every call: without the flag a
  headless session takes its mode from the maintainer's own `~/.claude/settings.json`, which the
  driver does not control (found 2026-11-06, Phase 1's audit).
- **The token.** Fine-grained, for the trial's repository only: contents, pull requests and
  issues; no Administration, no Workflows. GitHub then refuses a change to the protection and a
  push that edits `.github/workflows/`, and the PRs still come from the maintainer's account.
- **Before level 2**, besides its count of pull requests: the sessions run in the driver's
  container, with the driver's folder mounted read-only, and `main` requires a pull
  request and allows no bypass, so that GitHub and not a hook refuses a red merge. Today `main`
  on the kit has 12 required checks, no pull request required, administrators may bypass.

Decided by the Day 8 trial (2026-11-11, `docs/trial/day-08.md`):

- **The trial's project:** `bearing`.
- **Budget:** `budget_usd` 10 per step and `steps_per_night` 6 in `driver.json`.
- **The human-only list:** as in "Who does what", ten paths in `driver.json`. Spec-change PRs are
  not on it: the agents change specs daily, and "Criteria keep their wording" guards accepted
  criteria elsewhere.

Decided 2026-11-11, "Course correction after Phase 1": the level 2 count stays 15; the second
Windows account's `gh` login is a token of the maintainer's GitHub account.

Decided 2026-11-11, "Course corrections": the sessions run in a container, not as a second
Windows account; the container holds the token of the maintainer's GitHub account.

Decided 2026-11-22, "Course correction after Phase 2": Phase 3 is Days 15 to 18 and Telegram is
Phase 4; level 3 needs two phases at level 2; level 2 reads the kit's checks by name, with
`waived_checks`; the post-merge evidence replay stays; the open-work issues stay closed.

Decided 2026-12-10, "Course correction after Phase 3": level 3 is built and not shown, and its
Day is dropped; a phase's end at any step (Day 19) and the host's git and the path check (Day
20) come before Telegram, now Days 21 and 22; a Telegram `/merge` is the maintainer's merge in
both counts; the three end-of-phase auditors stay a run by hand; `raise` and `clear` stay at the
PC.

Decided 2026-12-12, on Day 20's hand-off H20.1 ("Course corrections", 2026-12-12): the host's own
`.git` is Day 21 and Telegram is Days 22 and 23; no driver run before Day 21 closes; `/stop`
halts as a `STOP` issue does; until Day 23's listener for `/on`, the running driver reads the
bot at its poll and nothing else listens; the bot is made in Day 22's Track 0.

Decided 2026-12-13, on issue #374 ("Course corrections", 2026-12-13): the driver's own faults,
P1 to P10, are one Day, Day 22; Telegram moves to Days 23 and 24, and the bot is made in Day 23's
Track 0.

Decided 2026-12-20, "Course correction after Phase 4": Phase 4 is met; Day 25 is Phase 5, one
Day and a stopping point, with its trial at level 1 from the phone; the driver's messages are on
by default; `/status` sends the last 5 steps; a stop leaves an end line and the branch rule
stays; under 2 minutes between steps is an aim, with no kit change; the switch log holds every
phone command; bearing's missed audits are waived.

Decided 2026-12-27, "Course correction after Phase 5": the stop at Day 25 is lifted for Phase 6
only; settings answer the two merge parks (Day 26), a maintainer agent answers stuck sessions if
its count passes (Day 27), and tokens and secrets, `plan.md`, a red evidence run and raising the
level stay with the maintainer.

## What this does not stop

The step session, the driver and the maintainer share one GitHub account; from Day 10 the
sessions hold a token of their own for it, inside the driver's container. The hook
that refuses a merge reads the command, as `auditor-guard.py` does; a session that set out to get
round it could. With bypassing turned off and a token that cannot change that setting, GitHub
refuses a red merge and a push that edits `.github/workflows/`. Nothing on GitHub stops a green
pull request that edits another gate (a hook, a script, `CLAUDE.md`): only the driver's path
check does. A second
identity with required code-owner review closes that. It was the dropped plan, and this one does
not need it to reach level 2 on a pilot.

At level 1 without the container, the step session and the driver also share one Windows
account. The driver's own folder keeps it out of the project's pull requests, not out of a
session's reach: "Where the driver lives" says what level 1 does about that, and what the
container prevents. The container does not stop a session from using the network and the two
secrets it holds: the fine-grained token, which can push and open pull requests on the trial's
repository, and the Claude Code token, which is long-lived and spends the maintainer's
subscription; a session could send either out. It is no stronger than Docker Desktop's own
isolation, and none at all with the Docker socket mounted or `--privileged`, which the driver
never does.

The Phase 3 end audit (2026-12-10) read more in the code that nothing here stops. None of it was
run, except the third, which Day 20 narrowed and Day 21 closed (H20.1):

- A session can merge its own pull request with a command the hook's pattern does not name: the
  hook matches `gh pr merge`, not a call to GitHub's merge endpoint. The path check, the reviewer
  and the level apply only to the driver's own merge.
- A session can open and close issues with the token it holds, so a park's answer, a phase end's
  and a `STOP` issue closed within the poll are the maintainer's only as far as the account is.
- The host ran git on the checkout a session writes (Day 20 turned its hooks and
  `core.fsmonitor` off; a `clean` filter in its `.git/config` still ran on the host's
  `git status`), and it ran the project's own `scripts/spec-drift.py` from that tree before and
  after each merge. From Day 21 the host runs no git command against a `.git` a session can
  write (N53), and with the sessions in the container that script runs in the box (C21.4).
- The reviewer reads a branch and a pull request written by the session it judges, shares the
  container's Claude Code folder with it, and on the worst of three runs gave the right verdict
  on 4 of its 10 known cases (`specs/agent-cases/reviewer.json`).
- A required check runs its script from the pull request's own copy, so a pull request can
  change the gate that judges it; only the path check, on the human-only list, stands against it.

Phase 6 adds two of its own:

- A protected file listed in advance is merged on the checks and the reviewer alone. Where the
  file is itself a gate, a pull request can weaken that gate and no person is asked: the list is
  the maintainer's acceptance of that, file by file.
- The maintainer agent reads text the stuck session wrote, and a session could write it to steer
  the answer. The closed list, no tools and no merge bound what that can reach: at worst a
  session goes on that should have stopped, and its pull request still meets CI and the reviewer.

The second identity above, with a required approval, closes the first two. The security-ops
auditor's verdict was "Unsafe for more autonomy": acceptable as it ran, at level 1 or a watched
level 2, on a pilot repository with nothing to steal.

## Unverified

Shown by the Day 8 trial on 2.1.322 (`docs/trial/day-08.md`, "Unverified"): the kit's hooks act
in `claude -p` in `auto` mode, in a subagent too; a hook's exit-2 refusal reaches
`permission_denials`; a step session ends after one pull request; `token-usage.py` counts
headless transcripts; the fine-grained token is enough for the checks, the runs, the push and the
PR; `--session-id` works with `claude -p`; `--settings` hooks still merge after the CLI update.
Still not shown:

- How a headless session reports the usage limit, and what state a `--max-budget-usd` stop
  leaves the branch in. Neither happened in the trial, nor in Day 14's count run and level 2 day
  ("usage limit: not met"). Day 9 builds the wait on it.
- That resuming is cheaper than a new session for a fix, that `--resume` takes the
  `--session-id`, that `--settings` hooks merge on a resumed session, and whether a resumed
  session's transcript is counted twice. No step in the trial needed a fix.
- That killing the process tree on Windows (`taskkill /T /F`) ends the session's subagents and
  the commands they started. The killed session had started none. The halt hook is there in
  case it does not.
- What `auto` mode refuses over a whole step: nothing in the three sessions that ended; the
  killed session's refusals are not known (Day 9 logs them).
- Which credential `git push` used: the git config sends it through `gh auth git-credential`.
  On Day 14 the driver made its first merge (bearing #154) with `gh` on the host; the run log
  does not record which credential that `gh` used.
- That a session follows rules passed with `--append-system-prompt-file` as it follows
  `CLAUDE.md` (the trial's sessions followed them; nothing compared). That `--agents` with
  `--agent` starts the reviewer from a brief outside the project is checked on 2.1.322 by
  C12.21, a live test run by hand, not in CI; in the container it started the reviewer of
  bearing #153 and #154 on Day 14, each with its comment on the pull request.
- Whether Remote Control on the phone shows a headless session. The plan relies on GitHub's
  app only.

Shown by Day 14's record (`docs/trial/day-14.md`): the container's sessions committed, pushed
and opened their pull requests with the fine-grained token, whole steps, not one-word replies;
`token-usage.py` counts the container's transcripts (C14.2); and the image's Claude Code ran every
session with `--output-format stream-json --verbose`, each ending in the `result` whose cost the
run log holds.

Shown by Day 18's record (`docs/trial/day-18.md`): a `STOP` issue ended a real container
session, the session and its container both gone; an escape (bearing's D23.4) took the driver
back one level, and it ran at level 1 from the next step; a phase-end audit ran in the container
and the driver parked with its report; a spec audit that found nothing parked. Still not shown,
from that record's "Unverified", and no Day of this plan runs them (H18.3):

- Of level 3 on a real run: a chain's comment, a chained step before the run's issue exists,
  `--dry-run` with a chain record, `status`'s count of two phases without a repeat. The chain
  itself ran twice on woordjes and twice on trading-workflow; the rest was not read from those runs.
- A halt during an audit; a `STOP` that stops an audit, and the kill off Windows.
- Whether `status` shows a running audit under `in progress:`: no `status` output was saved.

Shown by Day 24's record (`docs/trial/day-24.md`): with `listen` running at the PC, an `/on`
from Telegram started the driver; a park's buttons closed it and started the driver again;
`/status` and `/note` were answered and mirrored during a run; three `/merge` merged bearing
#194, #198 and #199, each `merged` line `"by": "telegram"`; a `/stop` ended a real container
session and halted the driver. Still not shown:

- A Day run from the phone with nobody at the PC: the main session watched the run and told the
  maintainer each moment. Phase 5 is for this.
- A `/stop` that halts before the next session starts (H24.6), and one sent during the wait
  for the usage limit (H23.1): no trial's record shows that wait.
- `/stop`, `/status`, `/note` or `/merge` sent while the driver is off: the day sent only `/on`
  and the buttons then.
- The count toward level 2 after three `/merge`: not read from `status` after the day.
- Where the minutes between two steps go: the gaps were seen, not measured per step.
