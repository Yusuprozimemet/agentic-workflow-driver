# Day 17 — The phase-end audit: the plan-auditor at a phase's end, its verdict line, and level 3's chain

**Phase:** 3 · **Depends on:** Day 16 · **Expected PRs:** 7 (the spec change, Track 0 in the kit, Tracks A, B1, B2, C, the close)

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
  `agentic-workflow-kit`, before Track B1 starts. Bearing taking it is the maintainer's, before
  Day 18 (H17.1, to be written at the close).
- Day 17 replaces C16.19 and C14.9 only. The freeze that replaces C16.19 holds
  `tooling/test_token_usage.py`'s content, all but its `HERE = ` line, wherever it lives; the
  move to `tooling/tests/` (which changes that one line), and the file map graph's deletion, are
  light area pull requests after this Day's close.
- After the spec-auditor (2026-12-05): `status`'s new lines print only when their count is not 0,
  so `driver/tests/test_status.py` stays frozen; Track B is split into B1 and B2 by size.
- Found by the recheck, not asked: C17.2 must also replace C14.19, which holds
  `driver/rules/session.md` to its text plus two lines; the new rule is a third. A departure
  from "C16.19 and C14.9 only", forced by the rule the maintainer chose (P37), said in the PR.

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
- The day's audit's fixed reason is today's outcome row for a `PARK:` line
  (`driver/once.py:64-66`, C04.10): a result ending exactly `PARK: the audit found nothing`
  already parks `park: the session parked: the audit found nothing (session `<id>`)`, a line
  `tooling/counts/driver-runs.py` counts as the maintainer's. No new outcome row, so C04.10 and
  graph 11's count stay as they are; what is new is the rule that makes the session write it,
  and `status`'s count of it.
- `plan.md` item 9 says the plan-auditor runs "in the container". The driver runs it the way it
  runs the reviewer: in the container when the config names one, on the host otherwise (a
  departure, recorded here and in the PR).

**The day's audit that found nothing (Track A; P37).**
- `driver/rules/session.md` gains one line, right after C14.19's after-PR line (the one that
  begins "- After you open the step's pull request"):
  `- On a spec step, when your audit of the spec against the code found nothing to fix, open no pull request and end the last reply with exactly "PARK: the audit found nothing".`
  It holds none of `test_once.test_rules_file`'s four phrases ("nobody watches", "PARK: <",
  "never merge", "Hand-off"), so that frozen test passes unedited.
  `test_session_rules.SessionRulesTest.test_after_pr_line` gains the line in its expectation
  (`Replaces: C14.19`), and Track A retires Day 14's recorded break on that test ("the session
  rules without the after-PR line", `specs/breaks/day-14.json`, recorded `(8, [4])`) with
  `break.py --retire specs/breaks/day-14.json --what "the session rules without the after-PR line" --at a2d2677`
  (its file's old path `rules/session.md` is not at `main`, so it is pinned at Day 14's close), as
  Day 14's Track E retired Day 13's, and records C17.2's own.
- `status`'s new line is added by `_report()`, after `lines += _parks(records)` (`driver/status.py:69`); the parks
  block's own return (`driver/status.py:402`, the find of Day 07's recorded break on
  `test_status.StatusTest.test_full_report`) stays as it is.
- The park's issue body is `park_body()`'s, as for every session park; its next-step line names
  the same spec step: closing the park lets the driver go on, and `spec-drift.py` names that step
  until a spec PR merges, so the audit runs again. A maintainer who agrees the spec needs no
  change opens and merges the spec PR themselves.
- The park is a step's failure for `runlog.failures` (every `park:` end is): a second
  found-nothing park on the same step parks `park: the step failed twice`, as any second park
  does. Not changed on Day 17; the maintainer reads the run log's two parks.
- `status` prints, after its `parks by reason` block, one line, only when `<n>` is not 0:
  `audits with no findings: <n> of a Day's spec` — `<n>` the run log's `park` records whose
  `line` starts `park: the session parked: the audit found nothing`.

**The phase-end audit (Tracks B1 and B2; P25, N42).**
- B1: a new module `driver/audit.py`. `run(args, home, project, config, record, reason)` starts
  one session, the way `review.run` does (`driver/review.py:119-191`): a new uuid; the agent from
  `<state>/audit-agents.json`, one agent `plan-auditor` whose prompt is the project's
  `.claude/agents/plan-auditor.md` with its front matter (the lines between the first two `---`)
  left out, tools `Read`, `Grep`, `Glob`, `Bash`; the reviewer's read-only settings
  (`settings.review`, `driver/settings.py:60`); the container when the config names one; no
  `--append-system-prompt-file`. Its prompt:
  `At the end of Phase <a>, before Day <NN> starts Phase <b>: audit Phase <a> as it ended and Phase <b>, as your brief says. Change nothing, and end with the verdict line.`
  Tests import `driver.audit` inside each test, not at the module's top, so on the base each
  test fails rather than the module failing to load.
- B1: `runlog.start` writes its start with `prefix` `"audit"` and no `level` or `phase`; its end
  line's `outcome` is `audit: Phase <a>, verdict: <no plan change | plan change | none>`.
- B1: the verdict is the result's last non-empty line, stripped: exactly `verdict: no plan change`
  or `verdict: plan change`; anything else, a code fence included, is `none`.
- B1: HEAD, the refs, the stash's top and `git status` are read before and after with
  `review.snapshot` and compared with `review.changed` (`driver/review.py:70-95`): a change parks
  `park: the plan-auditor changed <what> (session `<id>`)` and no verdict is read.
- B1: when the run reaches a phase-end park (`ready()`'s `park: the end of Phase ...`, not
  answered, `driver/once.py:553-559`), `--once` and `on` both run the audit before the park's
  issue opens, and the issue's body is `park_body()`'s text, then a line `plan-auditor: session `<id>`,
  verdict: <v>`, then the report: the result's text, cut at 60,000 characters with a last line
  `report cut: <n> more characters in the session's transcript`. `--dry-run` starts no audit and
  prints the park as today. The park's line and title stay `park: the end of Phase <a>: Day <NN> starts Phase <b>`
  in every case below, so closing its issue answers the phase end and `status.PHASE_END` counts
  it; what went wrong is in the body's `plan-auditor:` line.
- B1: an audit that gives no report (the session ends without a result, in an error, past
  `--session-minutes`) still parks at the phase's end; the body's `plan-auditor:` line says
  `no report: <why>`. A `STOP` during the audit halts as the reviewer's does, and no park issue
  opens. A project with no `.claude/agents/plan-auditor.md` starts no session and parks at the
  phase's end with `plan-auditor: no report: the project has no plan-auditor brief`. An audit that
  changed the tree parks with its own line above, not the phase end's.
- B1: the `audit` end line's verdict is `none` for an audit that changed the tree or gave no
  report, one past `--session-minutes` included: the audit writes its own `audit:` end, not
  `once.past_bound`'s `park: the session ran past` line; an audit halted by `STOP` writes no end
  and is counted in no total; a project with no brief starts no session and writes no `audit` start or end.
- B2: `status` prints, after the audits-with-no-findings line, only when `<m>` is not 0:
  `phase-end audits: <m> (<x> no plan change, <y> plan change, <z> no verdict)`: `<m>` the
  `audit` end lines, `<x>`, `<y>` and `<z>` those whose outcome ends `verdict: no plan change`,
  `verdict: plan change` and `verdict: none`, each matched exactly.
- B2: `status.level_3_run` leaves `audit` starts out of a span's step starts, as it leaves
  `review` starts out (`driver/status.py:523`): from B1's merge every real phase-end span holds
  one, so without it level 3 would be refused on every real log.
- B2: this repository's `.claude/agents/plan-auditor.md` gains the same verdict line as the kit's.

**Level 3 chains phases (Track C; P53).**
- With the level in force 3 (so `on` has counted the entry, `driver/loop.py:559-570`) and a
  verdict of `no plan change`, `on` starts the step instead of parking: it writes a run log record
  `{"event": "chain", "line": "chain: the end of Phase <a>: Day <NN> starts Phase <b>", "session": "<the audit's>", "at": <stamp>}`,
  keeps the report in `<state>/chain-<session>.md`, and once the run's issue exists (`once.begin`
  opens it) posts one comment on it: the `chain:` line, then the report cut at 60,000 characters
  as the park's body is. The file is deleted once the comment posts. A comment that fails does not
  stop the run, as the reviewer's (plan.md, item 7), and leaves the file.
- A `chain` record whose line is this phase end's answers it, as a closed park issue does: `--once`
  and `on` look for one before running the audit, so a phase end chained once runs no second audit
  and writes no second record, even when the chained spec step parks and a later `on` comes back
  to the same step.
- At level 3 a verdict of `plan change` or `none` parks as at level 2. At level 1 or 2 every
  verdict parks (P25: "until level 3"). A level 3 lowered to 2 by an escape (Day 16) parks.
  `--once` never chains: it runs no level 2 or 3 work today, and parks.
- `status.level_3_run` treats a `chain` record as a phase's end, as it treats a phase-end park
  (`driver/status.py:486-530`).
- `status` prints `phases chained: <n>`, the run log's `chain` records, after the phase-end
  audits line, only when `<n>` is not 0.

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
- The audit in the container: no test starts a container; Track B1's live check on bearing runs
  it the way bearing's config says.
- A live audit in `status`'s running line: `_kind("audit")` gives no kind, so a running audit
  shows as a session with no step. Day 18 reads it if a night shows one.
- The readonly hook's refusal text says "the reviewer only reads" for the plan-auditor too.
- `tooling/counts/driver-runs.py` keys a step by `prefix or sentence` (lines 98-111), so all audit
  sessions of a run log fall into one step keyed `audit` in graph 11, with no PR or park, counted
  open, as all reviews fall into one `review` step today.
  Accepted for Day 17; Day 18 reads graph 11 after the first phase end on bearing.

## Tracks

| Track | Owner | Work |
|---|---|---|
| 0 | | C17.1 (in `agentic-workflow-kit`) |
| A | | C17.2, C17.3 |
| B1 | | C17.4–C17.7 |
| B2 | | C17.8–C17.10 |
| C | | C17.11–C17.14 |

Track 0 lands before Track B1, whose made-up reports copy its line. B2 counts what B1 writes, and
C reads B1's verdict, so A, B1, B2 and C run in that order. C17.15 and C17.16 hold today's code
and are proved in this spec-change PR. Every `new` criterion names its break, and each track
records it with `break.py --record` (D15.33). The new tests compare through `same`
(`driver/tests/test_review_loop.py:78`), a tuple's fields by place, so a break's report is fixed
text with no uuid, temporary path or long body in it (break.py refuses unittest's `[N chars]`).

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [ ] C17.1 **new** — The kit's `.claude/agents/plan-auditor.md`, on the kit's `main`, says
      in its Report section that the report's last line is exactly `verdict: no plan change`
      or `verdict: plan change`, and its Report block ends with that line.
      Red today: at the kit's `70fe106`, `grep -c "^verdict: " .claude/agents/plan-auditor.md`
      prints 0.
      Test: `gh api repos/Yusuprozimemet/agentic-workflow-kit/contents/.claude/agents/plan-auditor.md?ref=<the merge commit>`, decoded, has a line `verdict: no plan change | plan change` as the Report block's last line.
      Its break, in Track 0: the verdict line removed on the kit's branch → the decoded file has no `verdict: ` line.
      Plan: N42 "The plan-auditor's report ends with one verdict line"
- [ ] C17.2 **new** — `driver/rules/session.md` holds, word for word, the rule that a spec step
      whose audit found nothing opens no pull request and ends the last reply with exactly
      `PARK: the audit found nothing`; and a session that ends so parks
      `park: the session parked: the audit found nothing (session `<id>`)`, exit 1, with
      `park_body()`'s body naming the same spec step as the next step.
      Red today: `grep -c "PARK: the audit found nothing" driver/rules/session.md` prints 0.
      Test: `DayAuditTest.test_session_rule`, `SessionRulesTest.test_after_pr_line`.
      Its break, in Track A: the rule's line removed from `driver/rules/session.md` → the test finds no rule.
      Replaces: C14.19 — was: `rules/session.md` is its text at `5d4f1b5` with C13.14's install
      line and C14.19's after-PR line, and nothing else changes. Now: those, and C17.2's line right
      after the after-PR line; `test_after_pr_line` changes by that line only, and Day 14's break
      on it is retired.
      Plan: P37 "When the day's audit found nothing and so no spec-change PR opens, the driver parks"
- [ ] C17.3 **new** — `status` prints `audits with no findings: <n> of a Day's spec` after its
      parks block, `<n>` the run log's park lines starting `park: the session parked: the audit found nothing`;
      on a log with two such parks and one other `park: the session parked:` line it prints 2,
      and on a log with none it prints no such line.
      Red today: `status` prints no line starting `audits with no findings`.
      Test: `DayAuditTest.test_status_counts_found_nothing`.
      Its break, in Track A: the count's prefix cut to `park: the session parked:` → it prints 3.
      Plan: P37 "and the run log counts how often"
- [ ] C17.4 **new** — At a phase's end, `on` and `--once` start one plan-auditor session before
      the park's issue opens: a fake `claude` receives `--agents <state>/audit-agents.json`
      holding one agent `plan-auditor` whose prompt is the project's brief less its front
      matter, `--agent plan-auditor`, the reviewer's settings, no `--append-system-prompt-file`,
      and the prompt C17's In scope gives; the run log holds a `start` with `prefix` `audit`
      and an end `audit: Phase <a>, verdict: <v>`. `--dry-run` starts none.
      Red today: at a phase's end no session starts; the fake `claude` is never called.
      Test: `PhaseAuditTest.test_audit_session_starts`.
      Its break, in Track B1: the call to `audit.run` removed → the fake `claude` is never called.
      Plan: P25 "At the end of a phase the plan-auditor runs on both phases by itself"
- [ ] C17.5 **new** — The phase-end park's line and title stay `park: the end of Phase <a>: Day <NN> starts Phase <b>`,
      and its issue body holds the `plan-auditor:` line and the report, cut at 60,000 characters
      with the `report cut:` line.
      Red today: the body is `park_body()`'s alone (`driver/issues.py:270-299`).
      Test: `PhaseAuditTest.test_park_body_holds_report`.
      Its break, in Track B1: the report left out of the body → the body has no `plan-auditor:` line.
      Plan: P25 "the driver parks with the report until level 3"
- [ ] C17.6 **new** — The verdict is the last non-empty line, stripped, and only the two exact
      texts count: a report ending in a code fence, in `Verdict: consistent`, or with
      `verdict: no plan change` not last reads `none`.
      Red today: there is no verdict reader (`grep -rn "no plan change" driver/` prints nothing).
      Test: `PhaseAuditTest.test_verdict_reader`.
      Its break, in Track B1: the verdict read from any line that starts `verdict: ` → the not-last case reads `no plan change`.
      Plan: N42 "`verdict: no plan change` or `verdict: plan change`"
- [ ] C17.7 **new** — An audit session that moves HEAD, a ref, the stash or `git status` parks
      `park: the plan-auditor changed <what> (session `<id>`)`; one that ends with no result, in
      an error or past `--session-minutes` parks at the phase's end with `plan-auditor: no report: <why>`
      in the body, and a past-bound audit's last end line is exactly `audit: Phase <a>, verdict: none`
      with no run log line holding `park: the session ran past`; a `STOP` during it halts with no
      park issue, the audit session has no end line, and the switch log's `halt` record names it; a project with no brief parks at
      the phase's end with `plan-auditor: no report: the project has no plan-auditor brief` and
      no session started; and `test_once_parks.OnceParksTest.test_phase_end_answered` passes
      unedited.
      Red today: no line names the plan-auditor in `driver/` (`grep -rn "plan-auditor" driver/*.py` prints nothing).
      Test: `PhaseAuditTest.test_audit_failures_park`.
      Its break, in Track B1: the snapshot comparison skipped → the changed case parks at the phase's end, not `the plan-auditor changed`.
      Plan: P25 "the driver parks with the report until level 3"
- [ ] C17.8 **new** — `status` prints
      `phase-end audits: <m> (<x> no plan change, <y> plan change, <z> no verdict)` from the run
      log's `audit` end lines: on a log with one of each it prints `phase-end audits: 3 (1 no plan change, 1 plan change, 1 no verdict)`;
      on a log with none it prints no such line.
      Red today: no line starts `phase-end audits`.
      Test: `PhaseAuditStatusTest.test_status_counts_audits`.
      Its break, in Track B2: `plan change` counted by `in` rather than exact → it prints `(1 no plan change, 2 plan change, 1 no verdict)`.
      Plan: P37 "and the run log counts how often"
- [ ] C17.9 **new** — `status.level_3_run` leaves `audit` starts out of a span's step starts: on a
      log of phase-end parks after Phases 1, 2 and 3, each span one level 2 step of its phase and
      each park after an `audit` start with no level, it returns the same count as on the same log
      without the audit starts, and that count is not 0.
      Red today: with the audit starts it returns 0.
      Test: `PhaseAuditStatusTest.test_level_3_run_skips_audits`.
      Its break, in Track B2: the `audit` exclusion removed → it returns 0.
      Plan: N40 "counted by `status`"
- [ ] C17.10 **new** — This repository's `.claude/agents/plan-auditor.md` ends its Report block
      with the same verdict line as the kit's.
      Red today: `grep -c "^verdict: " .claude/agents/plan-auditor.md` prints 0.
      Test: `PhaseAuditStatusTest.test_own_brief_verdict_line` reads the brief through `audit.py`'s
      own front-matter reader and checks the Report block's last line.
      Its break, in Track B2: the verdict line removed from the brief → the Report block ends with `Not checked, and why:`.
      Plan: N42 "read by a person in manual mode and by the driver at level 3"
- [ ] C17.11 **new** — With the level in force 3 and the entry counted, a phase-end audit whose
      verdict is `no plan change` starts the step: no park issue opens, the run log holds one
      `chain` record, and the run's issue gets one comment, the `chain:` line then the report.
      A failed comment does not stop the run. A second `on` that comes back to the same step
      (the chained spec step parked and was answered) starts no second audit and writes no
      second `chain` record.
      Red today: at level 3 the run parks `park: the end of Phase ...` and opens its issue.
      Test: `PhaseChainTest.test_no_plan_change_chains`.
      Its break, in Track C: the look for an earlier `chain` record removed → the second `on` writes a second record.
      Plan: P53 "starts the next phase when the plan-auditor names no plan change"
- [ ] C17.12 **hold** — Every phase end parks but one: at level 3, a verdict of `plan change` or
      `none` parks; at level 1, at level 2, at a level 3 lowered to 2 by an escape, and under
      `--once`, each of `no plan change`, `plan change` and `none` parks. True today: every phase
      end parks (`driver/decide.py:58-61`).
      Test: `PhaseChainTest.test_other_phase_ends_park`.
      Its break, in Track C: the chain taken on any verdict at level 3 → the `plan change` case
      opens no park issue.
      Plan: P53 "when the plan-auditor names no plan change in its report's verdict line"; P25 "until level 3"
- [ ] C17.13 **new** — `status.level_3_run` counts a `chain` record as a phase's end: on a log
      of a phase-end park after Phase 1, another after Phase 2, a chain after Phase 3 and a park
      after Phase 4, each span one level 2 step of its phase and each end after an `audit` start,
      it returns 4.
      Red today: it returns 0 (run on `7cf5924` without the audit starts: the span after Phase 2's
      park holds Phase 3's and Phase 4's steps, so no span counts).
      Test: `PhaseChainTest.test_level_3_run_counts_chains`.
      Its break, in Track C: the `chain` record not read as an end → it returns 0.
      Plan: N40 "counted by `status`"; P53 "it is entered only after two phases in a row at level 2"
- [ ] C17.14 **new** — `status` prints `phases chained: <n>` from the run log's `chain` records:
      2 on a log with two, and no such line on a log with none.
      Red today: no such line.
      Test: `PhaseChainTest.test_status_counts_chains`.
      Its break, in Track C: the line printed only when `<n>` is over 2 → no line on the log with two.
      Plan: N43 "the record names every phase the driver started"
- [ ] C17.15 **hold** — These files stay unchanged since `7cf5924`: `driver/__init__.py`,
      `driver/box.py`, `driver/decide.py`, `driver/github.py`, `driver/home.py`,
      `driver/issues.py`, `driver/livecheck.py`, `driver/lock.py`, `driver/preflight.py`,
      `driver/review.py`, `driver/settings.py`, `driver/steps.py`, `driver/stream.py`,
      `driver/tree.py`, `driver/hooks`, `driver/docker`, `driver/tests/test_once.py`,
      `driver/tests/test_box_session.py`, `driver/tests/test_status.py`,
      `driver/tests/test_status_trial.py`, `driver/tests/test_trial_record.py`,
      `driver/tests/test_trial_ten.py`, `docs/trial/day-08.md`, `docs/trial/day-10.md` and
      `docs/trial/run.jsonl`. `tooling/test_token_usage.py` keeps the lines it has at `7cf5924`,
      all but its `HERE = ` line, wherever it lives, `tooling/` or `tooling/tests/`.
      Test: Verify's `git diff` and its `HERE = ` line.
      Replaces: C16.19 — was: the same files at their paths before the 2026-12-03 move, and
      `scripts/test_token_usage.py`, unchanged since `97688d5`. The move (#333–#340) changed 14 of
      them: `driver/box.py`, `driver/livecheck.py`, `driver/review.py`, `driver/settings.py`,
      the hooks (guard, halt, probe, readonly) and the six frozen tests (their root and imports,
      `2bd68bb`), so C16.19's diff no longer prints nothing.
      Plan: none — the freeze keeps Days 7 to 16's code out of this Day's diff; it serves no Day 17 commitment.
      Its break, in this spec-change PR: find `decides its next step` in `driver/__init__.py`,
      replace `decides its step`.
- [ ] C17.16 **hold** — The page still builds and draws the cell first under its chapter:
      `python -m unittest dashboard.tests.test_dashboard_page` passes.
      Replaces: C14.9 — was: the page draws its graphs, the file map with `howBlob` included, by
      `scripts/test_dashboard_page.py` and `tests/test_dashboard_files.py`. The file map moved to
      the back page in #320, and its deletion waits for this replacement.
      Plan: none — the dashboard's views are not commitments of `plan.md`.
      Its break, in this spec-change PR: in `dashboard/page/index.html`, find
      `<template id="cell-tpl">`, replace `<template id="cell-gone">`.

## Verify
```bash
python -m unittest driver.tests.test_day_audit driver.tests.test_phase_audit driver.tests.test_phase_chain driver.tests.test_status driver.tests.test_status_trial driver.tests.test_once_parks driver.tests.test_session_rules
python -m unittest dashboard.tests.test_dashboard_page
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/__init__.py driver/box.py driver/decide.py driver/github.py driver/home.py driver/issues.py driver/livecheck.py driver/lock.py driver/preflight.py driver/review.py driver/settings.py driver/steps.py driver/stream.py driver/tree.py driver/hooks driver/docker driver/tests/test_once.py driver/tests/test_box_session.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_trial_record.py driver/tests/test_trial_ten.py docs/trial/day-08.md docs/trial/day-10.md docs/trial/run.jsonl
python -c "import subprocess,sys,os; p=[f for f in ('tooling/test_token_usage.py','tooling/tests/test_token_usage.py') if os.path.exists(f)]; k=lambda s:[l.rstrip('\r') for l in s.splitlines() if not l.startswith('HERE = ')]; old=subprocess.check_output(['git','show','7cf5924:tooling/test_token_usage.py'],text=True,encoding='utf-8'); sys.exit(0 if len(p)==1 and k(old)==k(open(p[0],encoding='utf-8').read()) else 1)"
```

## Notes
- The plan-auditor's session costs a step's budget (`--max-budget-usd`), once per phase end on
  bearing (one Day per phase): small beside a Day's sessions, counted in `status`'s cost lines
  as a step's are.
- C13.15, still in force, says `rules/session.md` "changes only by C13.14's line" (Day 14 read it
  as C13.14's and C14.19's): from Track A it also holds C17.2's. No `Replaces: C13.15`: its diffs
  name no `rules/` path, as Day 14 found (D14.35). `driver/tests/test_once_parks.py` and
  `driver/tests/test_status.py`, which C13.15 freezes, pass unedited (C17.7; the status lines
  print only when not 0).
- C13.15's own Verify diffs at `5d4f1b5` name the paths before the 2026-12-03 move
  (`tests/test_once_parks.py`, ...), and the moved files differ there in their root and imports:
  stale for the same reason as C16.19. Not replaced on Day 17 (the maintainer chose C16.19 and
  C14.9); the close writes it as an H17 line owned by Day 18, for a spec change of Day 13's, beside the Day 10 one owed for
  breaks C10.2, C10.5 and C10.9.
- **Assumed** — `--agents <file>` with `--agent <name>` gives a `claude -p` session that agent's
  prompt and tools, as the reviewer's session has had since Day 12 (`driver/review.py:150`):
  not run again for the plan-auditor: Track B1's live check runs one audit on bearing's tree
  before its PR.
- **Assumed** — bearing's `.claude/agents/plan-auditor.md` has front matter between two `---`
  lines (lines 1 and 5) and its Report block today ends at line 83, `Not checked, and why: <short list>`:
  the spec-auditor read it at bearing `7f8ec5d` (2026-12-05); the kit's copy is the same.
- **Assumed** — `gh api .../contents/<path>?ref=<sha>` returns the file base64-encoded under
  `content` for a public repository: run by the spec-auditor at the kit's `70fe106`
  (2026-12-05), `encoding` `base64`.
- **Assumed** — GitHub refuses an issue body or comment over 65,536 characters; the 60,000 cut
  leaves room for the lines above the report: not run, GitHub's documented limit.
- **Defect** D17.1 — found: auditor · cause: spec · made: Day 17 · every `Test:` named a whole module, which CI's track-red matches to no test id, so all 11 new criteria would fail "Track tests seen red" (fixed in this PR: a `Class.test_method` each, and tests import `driver.audit` inside the test).
- **Defect** D17.2 — found: auditor · cause: spec · made: Day 17 · `status`'s always-printed new lines broke three tests of `driver/tests/test_status.py`, which C13.15 and C17.15 freeze (fixed in this PR: the lines print only when not 0, the maintainer's choice).
- **Defect** D17.3 — found: auditor · cause: spec · made: Day 17 · Track A's new rule changes `test_session_rules`' count, unsaid (fixed in this PR: named in In scope, Verify runs it).
- **Defect** D17.4 — found: auditor · cause: spec · made: Day 17 · the no-brief and changed-tree parks had their own lines, so closing them never answered the phase end and a project with no brief would park at every `on`; the no-brief line also broke `test_once_parks`' phase-end test, which C13.15 freezes (fixed in this PR: the phase end's line in both no-report cases, the reason in the body, C17.7 checks that test unedited).
- **Defect** D17.5 — found: auditor · cause: spec · made: Day 17 · the Verify hash line used `--no-filters`, so it hashed the CRLF checkout and exited 1 on Windows today (fixed in this PR: a line-by-line comparison, the `HERE = ` line left out).
- **Defect** D17.6 — found: auditor · cause: spec · made: Day 17 · "passes unedited wherever it lives" was false: `tooling/test_token_usage.py` finds `token-usage.py` beside itself (fixed in this PR: the content frozen all but its `HERE = ` line, the maintainer's choice).
- **Defect** D17.7 — found: auditor · cause: spec · made: Day 17 · the new `park: the day's audit found nothing` line would have been counted a fault by `tooling/counts/driver-runs.py` and changed C04.10's row unsaid (fixed in this PR: the day's audit keeps today's `park: the session parked:` line, which both already read).
- **Defect** D17.8 — found: auditor · cause: spec · made: Day 17 · "every new criterion names its break" was false, 3 of 15 named one, all holds: D15.33 again (fixed in this PR: a break for each).
- **Defect** D17.9 — found: auditor · cause: spec · made: Day 17 · nothing said a chain answers the phase end, so a chained spec step that parked would bring a second audit and a second `chain` record; and the run's issue may not exist when the chain comments (fixed in this PR: the `chain` record answers it, the comment posts once `once.begin` opens the issue, C17.11).
- **Defect** D17.10 — found: auditor · cause: spec · made: Day 17 · C17.12's log held no `audit` start, so "leaves audit starts out" was untested, and from Track B's merge level 3 would be refused on every real log until Track C (fixed in this PR: the exclusion moved to Track B2 as C17.9, audit starts in C17.13's log).
- **Defect** D17.11 — found: auditor · cause: spec · made: Day 17 · the spec missed the second found-nothing park becoming `the step failed twice`, STOP during the audit, `--once` under level 3, the chain comment's cut, the Report block's real last line in bearing, the move's 14 changed files (it said 4), `review.run`'s line range, and Track B's size (fixed in this PR: each said, B split into B1 and B2).
- **Defect** D17.12 — found: auditor · cause: spec · made: Day 17 · C17.16 (C17.15 in the draft) kept "the file map on the back page", re-freezing what the post-close deletion removes (fixed in this PR: dropped).
- **Defect** D17.13 — found: auditor · cause: spec · made: Day 17 · the recheck of D17.1–D17.12's fixes: C17.2 changed `rules/session.md` and `test_after_pr_line`, which C14.19 holds, with no `Replaces: C14.19`, and Day 14's recorded break on that test would stop replaying in CI (fixed in this PR: `Replaces: C14.19`, the break retired in Track A).
- **Defect** D17.14 — found: auditor · cause: spec · made: Day 17 · the recheck: nothing said how the new tests compare, so their break reports would hold uuids, temporary paths or a 60,000-character body (fixed in this PR: through `same`).
- **Defect** D17.15 — found: auditor · cause: spec · made: Day 17 · the recheck: C17.2 said "word for word" but gave no line, so its test would check whatever the implementer wrote; and Track A's status line could land on Day 07's recorded break's find (fixed in this PR: the exact line and place; the line added in `_report()`).
- **Defect** D17.16 — found: auditor · cause: spec · made: Day 17 · the recheck: the `audit` end line of a changed-tree or no-report audit was unsaid, so C17.8's `no verdict` count was undefined, and `driver-runs.py`'s reading of audit starts was unnamed (fixed in this PR: `verdict: none`, exact matches, an Out of scope line).
- **Defect** D17.17 — found: auditor · cause: spec · made: Day 17 · the second recheck: Track A's retire as written is refused (the break's file is at its old path), the past-bound and STOP audits' end lines were unsaid, the driver-runs.py line misread how it keys steps, C17.2's Test did not run `test_after_pr_line`, and C13.15's stale diffs were unsaid (fixed in this PR: `--at a2d2677`, both cases said, the line corrected, the test named, the hand-off in the Notes).
- **Defect** D17.18 — found: auditor · cause: spec · made: Day 17 · the third recheck: the past-bound audit's `audit:` end and the STOP'd audit's missing end were said in In scope but tested by no criterion, so an audit routed through `once.past_bound` would pass C17.7 (fixed in this PR: both in C17.7's test). Taken in the auditor's wording, not sent for a fourth recheck.
- `plan-links.py` prints "146 criteria" before and after this spec: that is the Days 1 to 10 backfill and never moves. The count that moves is its Plan: lines (124 on `main`, 140 with this spec).
