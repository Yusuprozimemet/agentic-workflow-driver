# Day 17 — The phase-end audit: the plan-auditor at a phase's end, its verdict line, and level 3's chain

**Phase:** 3 · **Depends on:** Day 16 · **Expected PRs:** 6 (the spec change, Track 0 in the kit, Tracks A, B, C, the close)

## Goal
At a phase's end the driver runs the project's plan-auditor in a session of its own, read-only,
and parks with its report on the `parked` issue; at level 3, a report whose last line is
`verdict: no plan change` starts the next phase instead. A day's audit that found nothing ends
with a fixed `PARK:` line, and `status` counts both kinds of audit. The kit's plan-auditor ends
its report with that verdict line (`plan.md`, What to build, item 9; Phase 3's Day 17; P25, P37,
P53, N42; H12.4, H15.3).

## In scope

Decided by the maintainer on 2026-12-05, where `plan.md` and the hand-offs leave it open:
- P37 covers both audits. A day's audit (the spec step's spec-auditor) that found nothing ends
  its session with one fixed line, and the driver parks with a fixed reason that `status`
  counts. The phase-end audit parks at level 1 and 2 whatever its report says (P25).
- The verdict line lands first in the kit: Track 0 is a `tooling/` pull request in
  `agentic-workflow-kit`, before Track B starts. Bearing taking it is the maintainer's, before
  Day 18 (H17.1, to be written at the close).
- Day 17 replaces C16.19 and C14.9 only. The freeze that replaces C16.19 leaves
  `tooling/test_token_usage.py` free to move and holds its content instead; the move, and the
  file map graph's deletion, are light area pull requests after this Day's close.

Read by the writer, not asked (say so in the spec-change PR):
- "Ends with one verdict line" (N42) is the report's last non-empty line. "Comes first, in the
  kit" (Phase 3's Day 17) is read as the order of the work: the kit's line before the driver
  reads it. The brief's first line, `Verdict: <consistent / N findings, ...>`, stays.
- "That phase's specs have merged" (P53) is the first Day of the new phase having its spec on
  `main`: `decide()` reaches a phase's end only at that Day's spec step (`driver/steps.py:87-104`,
  `phase_end` returns a reason only for a `/spec` step), and a later Day with no spec parks at
  its own "write its day spec" step (`driver/steps.py:36-43`), so no unwritten spec is ever run.
- "An audit with no findings" at a phase's end is counted by its verdict: the brief has no
  machine-readable "no findings", and a report with findings may still say `no plan change`.

**The day's audit that found nothing (Track A; P37).**
- `driver/rules/session.md` gains one rule: on a spec step ("read the spec against the code,
  then the spec-change PR"), when the audit found nothing to fix, open no pull request and end
  the last reply with exactly `PARK: the audit found nothing`.
- `once.outcome()` reads a last line of exactly that text as
  `park: the day's audit found nothing (session `<id>`)`, exit 1, in place of today's
  `park: the session parked: the audit found nothing (session `<id>`)` (`driver/once.py:64-66`).
  Any other `PARK:` text is read as today.
- `status` prints, after its `parks by reason` block, one line:
  `audits with no findings: <n> of a Day's spec` — `<n>` the run log's `park` records whose
  `line` starts `park: the day's audit found nothing`. Track B extends the line.
- Closing that park lets the driver go on, and the next step is the same spec step
  (`spec-drift.py` names it until a spec PR merges): the audit runs again. A maintainer who
  agrees the spec needs no change opens and merges the spec PR themselves. Said in the park's
  body: `the next step stays this spec step until a spec PR merges`.

**The phase-end audit (Track B; P25, N42).**
- A new module `driver/audit.py`. `run(args, home, project, config, record, reason)` starts one
  session, the way `review.run` does (`driver/review.py:119-198`): a new uuid; the agent from
  `<state>/audit-agents.json`, one agent `plan-auditor` whose prompt is the project's
  `.claude/agents/plan-auditor.md` with its front matter (the lines between the first two `---`)
  left out, tools `Read`, `Grep`, `Glob`, `Bash`; the reviewer's read-only settings
  (`settings.review`, `driver/settings.py:60`); the container when the config names one; no
  `--append-system-prompt-file`. Its prompt:
  `At the end of Phase <a>, before Day <NN> starts Phase <b>: audit Phase <a> as it ended and Phase <b>, as your brief says. Change nothing, and end with the verdict line.`
- `runlog.start` writes its start with `prefix` `"audit"` and no `level` or `phase`; its end
  line's `outcome` is `audit: Phase <a>, verdict: <no plan change | plan change | none>`.
- The verdict is the result's last non-empty line, stripped: exactly `verdict: no plan change`
  or `verdict: plan change`; anything else, a code fence included, is `none`.
- HEAD, the refs, the stash's top and `git status` are read before and after with
  `review.snapshot` and compared with `review.changed` (`driver/review.py:70-95`): a change parks
  `park: the plan-auditor changed <what> (session `<id>`)` and no verdict is read.
- When the run reaches a phase-end park (`ready()`'s `park: the end of Phase ...`, not answered,
  `driver/once.py:553-559`), `--once` and `on` both run the audit before the park's issue opens,
  and the issue's body is `park_body()`'s text, then a line `plan-auditor: session `<id>`,
  verdict: <v>`, then the report: the result's text, cut at 60,000 characters with a last line
  `report cut: <n> more characters in the session's transcript`. `--dry-run` starts no audit and
  prints the park as today.
- An audit that gives no report (the session ends without a result, in an error, past
  `--session-minutes`, or stopped by `STOP`) still parks at the phase's end; the body's
  `plan-auditor:` line says `no report: <why>`. A `STOP` halts as the reviewer's does.
- A project with no `.claude/agents/plan-auditor.md` parks
  `park: the end of Phase <a>: the project has no plan-auditor brief` and starts no session.
- `status` extends Track A's line: `audits with no findings: <n> of a Day's spec; phase-end audits: <m> (<x> no plan change, <y> plan change, <z> no verdict)`,
  counted from the `audit` end lines.
- This repository's `.claude/agents/plan-auditor.md` gains the same verdict line as the kit's.

**Level 3 chains phases (Track C; P53).**
- With the level in force 3 (so `on` has counted the entry, `driver/loop.py:559-570`) and a
  verdict of `no plan change`, the driver starts the step instead of parking: it writes a run
  log record `{"event": "chain", "line": "chain: the end of Phase <a>: Day <NN> starts Phase <b>", "session": "<the audit's>", "at": <stamp>}`
  and posts the report, under the `chain:` line, as one comment on the run's issue. A comment
  that fails does not stop the run, as the reviewer's (plan.md, item 7).
- At level 3 a verdict of `plan change` or `none` parks as at level 2. At level 1 or 2 every
  verdict parks (P25: "until level 3"). A level 3 lowered to 2 by an escape (Day 16) parks.
- `status.level_3_run` treats a `chain` record as a phase's end, as it treats a phase-end park
  (`driver/status.py:486-530`), and leaves `audit` starts out of a span's step starts, as it
  leaves `review` starts out (`driver/status.py:523`).
- `status` prints `phases chained: <n>`, the run log's `chain` records, after the audits line.
- `--once` never chains: it runs no level 2 or 3 work today, and parks.

## Out of scope
- At the end of the last phase, the three end-of-phase auditors running by themselves (P25's
  second sentence) — Day 18's stop decides whether a Phase 4 driver runs them.
- A phase whose first Day has no spec: it parks at "write its day spec" as today; writing specs
  stays with the maintainer (Phase 3, Course correction after Phase 2).
- Bearing's copy of the plan-auditor's brief taking the verdict line — the maintainer, before
  Day 18 (H17.1).
- A park issue that failed to open runs the audit again at the next `on`: a second session's
  cost, no wrong step. Not worth a record of its own now; Day 18 counts it if it happens.
- Moving `tooling/test_token_usage.py` to `tooling/tests/` and deleting the file map graph —
  light area pull requests after the close.

## Tracks

| Track | Owner | Work |
|---|---|---|
| 0 | | C17.1 (in `agentic-workflow-kit`) |
| A | | C17.2, C17.3 |
| B | | C17.4–C17.9 |
| C | | C17.10–C17.13 |

Track 0 lands before Track B, whose made-up reports copy its line. B extends A's status line,
and C reads B's verdict, so A, B and C run in that order. C17.14 and C17.15 hold today's code and
are proved in this spec-change PR. Every `new` criterion names its break, and each track records
it with `break.py --record` (D15.33).

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [ ] C17.1 **new** — The kit's `.claude/agents/plan-auditor.md`, on the kit's `main`, says
      in its Report section that the report's last line is exactly `verdict: no plan change`
      or `verdict: plan change`, and its Report block ends with that line.
      Red today: at the kit's `70fe106`, `grep -c "^verdict: " .claude/agents/plan-auditor.md`
      prints 0.
      Test: `gh api repos/Yusuprozimemet/agentic-workflow-kit/contents/.claude/agents/plan-auditor.md?ref=<the merge commit>`, decoded, has a line `verdict: no plan change | plan change` as the Report block's last line.
      Plan: N42 "The plan-auditor's report ends with one verdict line"
- [ ] C17.2 **new** — A spec step whose session ends with exactly
      `PARK: the audit found nothing` parks as `park: the day's audit found nothing (session `<id>`)`,
      exit 1; any other `PARK:` text still parks as `park: the session parked: <text> (session `<id>`)`;
      and `driver/rules/session.md` holds the rule word for word.
      Red today: `once.outcome` returns `('park: the session parked: the audit found nothing (session `s1`)', 1)`.
      Test: `driver.tests.test_day_audit`.
      Plan: P37 "When the day's audit found nothing and so no spec-change PR opens, the driver parks"
- [ ] C17.3 **new** — `status` prints `audits with no findings: <n> of a Day's spec` after its
      parks block, `<n>` counted from the run log's park lines; 0 when there are none. With Track B
      the line goes on as C17.8 says.
      Red today: `status` prints no line starting `audits with no findings`.
      Test: `driver.tests.test_day_audit`.
      Plan: P37 "and the run log counts how often"
- [ ] C17.4 **new** — At a phase's end, `on` and `--once` start one plan-auditor session before
      the park's issue opens: a fake `claude` receives `--agents <state>/audit-agents.json`
      holding one agent `plan-auditor` whose prompt is the project's brief less its front
      matter, `--agent plan-auditor`, the reviewer's settings, no `--append-system-prompt-file`,
      and the prompt C17's In scope gives; the run log holds a `start` with `prefix` `audit`
      and an end `audit: Phase <a>, verdict: <v>`. `--dry-run` starts none.
      Red today: at a phase's end no session starts; the fake `claude` is never called.
      Test: `driver.tests.test_phase_audit`.
      Plan: P25 "At the end of a phase the plan-auditor runs on both phases by itself"
- [ ] C17.5 **new** — The phase-end park's issue body holds the `plan-auditor:` line and the
      report, cut at 60,000 characters with the `report cut:` line.
      Red today: the body is `park_body()`'s alone (`driver/issues.py:270-299`).
      Test: `driver.tests.test_phase_audit`.
      Plan: P25 "the driver parks with the report until level 3"
- [ ] C17.6 **new** — The verdict is the last non-empty line, stripped, and only the two exact
      texts count: a report ending in a code fence, in `Verdict: consistent`, or with the line
      not last reads `none`.
      Red today: there is no verdict reader (`grep -rn "no plan change" driver/` prints nothing).
      Test: `driver.tests.test_phase_audit`.
      Plan: N42 "`verdict: no plan change` or `verdict: plan change`"
- [ ] C17.7 **new** — An audit session that moves HEAD, a ref, the stash or `git status` parks
      `park: the plan-auditor changed <what> (session `<id>`)`; one that ends with no result, in
      an error or past `--session-minutes` parks at the phase's end with `no report: <why>`; a
      project with no brief parks `park: the end of Phase <a>: the project has no plan-auditor brief`
      with no session started.
      Red today: none of these lines exists in `driver/`.
      Test: `driver.tests.test_phase_audit`.
      Plan: P25 "the driver parks with the report until level 3"
- [ ] C17.8 **new** — `status` prints
      `audits with no findings: <n> of a Day's spec; phase-end audits: <m> (<x> no plan change, <y> plan change, <z> no verdict)`
      from the run log's park and `audit` end lines.
      Red today: Track A's line ends after `of a Day's spec`.
      Test: `driver.tests.test_phase_audit`.
      Plan: P37 "and the run log counts how often"
- [ ] C17.9 **new** — This repository's `.claude/agents/plan-auditor.md` ends its Report block
      with the same verdict line as the kit's.
      Red today: `grep -c "^verdict: " .claude/agents/plan-auditor.md` prints 0.
      Test: `driver.tests.test_phase_audit` reads the brief through `audit.py`'s own front-matter
      reader and checks the Report block's last line.
      Plan: N42 "read by a person in manual mode and by the driver at level 3"
- [ ] C17.10 **new** — With the level in force 3 and the entry counted, a phase-end audit whose
      verdict is `no plan change` starts the step: no park issue opens, the run log holds the
      `chain` record, and the run's issue gets one comment, the `chain:` line then the report.
      A failed comment does not stop the run.
      Red today: at level 3 the run parks `park: the end of Phase ...` and opens its issue.
      Test: `driver.tests.test_phase_chain`.
      Plan: P53 "starts the next phase when the plan-auditor names no plan change"
- [ ] C17.11 **hold** — Every phase end parks but one: at level 3, a verdict of `plan change` or
      `none` parks; at level 1, at level 2 and at a level 3 lowered to 2 by an escape, each of
      `no plan change`, `plan change` and `none` parks. True today: every phase end parks
      (`driver/decide.py:58-61`).
      Test: `driver.tests.test_phase_chain`.
      Its break, in Track C: the chain taken on any verdict at level 3 → the `plan change` case
      opens no park issue.
      Plan: P53 "when the plan-auditor names no plan change in its report's verdict line"; P25 "until level 3"
- [ ] C17.12 **new** — `status.level_3_run` counts a `chain` record as a phase's end and leaves
      `audit` starts out: on a log of a phase-end park after Phase 1, another after Phase 2, a
      chain after Phase 3 and a park after Phase 4, each span one level 2 step of its phase, it
      returns 4.
      Red today: it returns 0 (run on `7cf5924`: the span after Phase 2's park holds Phase 3's
      and Phase 4's steps, so no span counts).
      Test: `driver.tests.test_phase_chain`.
      Plan: N40 "counted by `status`"; P53 "it is entered only after two phases in a row at level 2"
- [ ] C17.13 **new** — `status` prints `phases chained: <n>` from the run log's `chain` records,
      0 when there are none.
      Red today: no such line.
      Test: `driver.tests.test_phase_chain`.
      Plan: N43 "the record names every phase the driver started"
- [ ] C17.14 **hold** — These files stay unchanged since `7cf5924`: `driver/__init__.py`,
      `driver/box.py`, `driver/decide.py`, `driver/github.py`, `driver/home.py`,
      `driver/issues.py`, `driver/livecheck.py`, `driver/lock.py`, `driver/preflight.py`,
      `driver/review.py`, `driver/settings.py`, `driver/steps.py`, `driver/stream.py`,
      `driver/tree.py`, `driver/hooks`, `driver/docker`, `driver/tests/test_once.py`,
      `driver/tests/test_box_session.py`, `driver/tests/test_status.py`,
      `driver/tests/test_status_trial.py`, `driver/tests/test_trial_record.py`,
      `driver/tests/test_trial_ten.py`, `docs/trial/day-08.md`, `docs/trial/day-10.md` and
      `docs/trial/run.jsonl`. `tooling/test_token_usage.py` keeps the content it has at
      `7cf5924` wherever it lives, `tooling/` or `tooling/tests/`, and passes unedited.
      Test: Verify's `git diff` and its `git hash-object` line.
      Replaces: C16.19 — was: the same files at their paths before the 2026-12-03 move, and
      `scripts/test_token_usage.py`, unchanged since `97688d5`. Four of them (`driver/box.py`,
      `driver/livecheck.py`, `driver/review.py`, `driver/settings.py`) took their new paths'
      words in #333–#338, so C16.19's diff no longer prints nothing.
      Plan: none — the freeze keeps Days 7 to 16's code out of this Day's diff; it serves no Day 17 commitment.
      Its break, in this spec-change PR: find `decides its next step` in `driver/__init__.py`.
- [ ] C17.15 **hold** — The page still builds and draws the cell first under its chapter, with
      the file map on the back page: `python -m unittest dashboard.tests.test_dashboard_page`
      passes.
      Replaces: C14.9 — was: the page draws its graphs, the file map with `howBlob` included, by
      `scripts/test_dashboard_page.py` and `tests/test_dashboard_files.py`. The file map moved to
      the back page in #320, and its deletion waits for this replacement.
      Plan: none — the dashboard's views are not commitments of `plan.md`.
      Its break, in this spec-change PR: the cell's template removed from
      `dashboard/page/index.html`.

## Verify
```bash
python -m unittest driver.tests.test_day_audit driver.tests.test_phase_audit driver.tests.test_phase_chain driver.tests.test_status driver.tests.test_status_trial
python -m unittest dashboard.tests.test_dashboard_page
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/__init__.py driver/box.py driver/decide.py driver/github.py driver/home.py driver/issues.py driver/livecheck.py driver/lock.py driver/preflight.py driver/review.py driver/settings.py driver/steps.py driver/stream.py driver/tree.py driver/hooks driver/docker driver/tests/test_once.py driver/tests/test_box_session.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_trial_record.py driver/tests/test_trial_ten.py docs/trial/day-08.md docs/trial/day-10.md docs/trial/run.jsonl
python -c "import subprocess,sys,os; p=[f for f in ('tooling/test_token_usage.py','tooling/tests/test_token_usage.py') if os.path.exists(f)]; want=subprocess.check_output(['git','rev-parse','7cf5924:tooling/test_token_usage.py'],text=True).strip(); got=subprocess.check_output(['git','hash-object','--no-filters',p[0]],text=True).strip(); sys.exit(0 if len(p)==1 and got==want else 1)"
```

## Notes
- The plan-auditor's session costs a step's budget (`--max-budget-usd`), once per phase end on
  bearing (one Day per phase): small beside a Day's sessions, counted in `status`'s cost lines
  as a step's are.
- **Assumed** — `--agents <file>` with `--agent <name>` gives a `claude -p` session that agent's
  prompt and tools, as the reviewer's session has had since Day 12 (`driver/review.py:150`):
  not run again for the plan-auditor: Track B's live check runs one audit on bearing's tree
  before its PR.
- **Assumed** — bearing's `.claude/agents/plan-auditor.md` has front matter between two `---`
  lines and its Report block today ends at `Hand-offs: <table ...>`: `sed -n 1,8p` and
  `sed -n 69,80p` at bearing `7f8ec5d` | not run for the front matter: Track B, before its brief.
- **Assumed** — `gh api .../contents/<path>?ref=<sha>` returns the file base64-encoded under
  `content` for a public repository: not run: Track 0, before C17.1's evidence.
