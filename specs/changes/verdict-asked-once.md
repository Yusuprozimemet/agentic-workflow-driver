# A phase-end audit with no verdict line is asked for it once

## What changes
When the phase-end audit's report does not end in one of the two exact verdict lines, the driver
resumes that session once and asks for the line alone. An exact line in the answer is the audit's
verdict: it is in the report's first line, and at level 3 `verdict: no plan change` starts the next
phase. Without one the phase's end parks as today, and the park's issue says that the driver asked
and what came back. Before, the first report alone decided, and a report whose verdict line was
followed by anything read `none`.

## Why
#374, 399-6. Bearing's #192 (2026-12-20) holds a report with `verdict: no plan change`, wrapped in a
code fence: its last line is the closing fence, so the driver read `none`. #374 says the report had
no exact line; it had one, not last. Harmless at level 1; at level 3 the phases would not have
chained. The prompt already says "end with the verdict line" (`driver/audit.py:84`) and the brief
says the same, so more words in either are not the fix.

## In scope
- **When it asks.** In `audit.run`, only when the session ended with a report, not in an error, the
  project's git state is unchanged and `verdict()` reads `none`. `verdict()` itself does not change:
  a fence or any other wording still reads `none` (C17.6), in the answer too.
- **How.** The session's own command with `--resume` in place of `--session-id`, as `driver/fixes.py:27`
  does, through `once.run_session` with the same issue number and record, so a `STOP`, the poll and
  `--session-minutes` (a bound of its own) work as in the first session. The prompt, one line on
  stdin: ``Your report's last line is not a verdict line. Reply with that line alone, no code fence and nothing after it: `verdict: no plan change` or `verdict: plan change`.``
- **What the park's issue and the chain's comment hold.** `head()`'s line with the final verdict,
  the line `asked once more for the verdict line: <what>`, a blank line, then the first report, cut as
  today. `<what>` is the exact verdict line, or `no verdict line`, or `the session ended without a
  result`, `the session ended in an error`, `the session ran past <n> minutes`.
- **The run log.** No second `start`, and two `end` lines for the one session:
  `audit: Phase <a>, no verdict line: asked once more`, with the first run's cost and refusals,
  written before the ask, so that a stop or a crash in it does not lose them; then
  `audit: Phase <a>, verdict: <v>` with the second's. The resumed session writes its own `pid` line,
  so it reads as live after the first end line (`driver/runlog.py:318`), as a fix's session does.
  `status` adds costs over a session's end lines (`driver/status.py:390`), and its
  `phase-end audits:` line leaves the first out: today it would count that audit twice
  (`driver/status.py:470`).
- **`plan.md`**, "What the driver needs from the kit": the plan-auditor row's last cell says a report
  with any other last line is asked for the line once, and parks only when the answer has none.

## Out of scope
- **399-8, the false `EXE002` findings.** Not the same behaviour, and no fix of it fits a short spec:
  see Notes.
- **L1, the listener's limits.** Several behaviours, one of them undecided: see Notes.
- The answer is not compared with the report: the same session gives both, and the report is in the
  park's issue or the chain's comment, where a person can read it.
- A `STOP` or a halt file during the ask leaves no verdict end line, as in the first session today, and
  a crash of the driver in it leaves the phase's end to the next `on`, which audits again.
- The ask has the command's `--max-budget-usd` again, so one audit may cost up to two budgets.
- An empty report is asked too, and the issue then holds an empty report. An answer of more than one
  line counts when its last line is exact, since `verdict()` reads only that.
- A usage limit reached in the ask reads as an error or no result and parks, as in the first session.
- The reviewer's report, which has a format of its own.

## Acceptance criteria
Tick each box in the code's PR once its evidence is in the PR body; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").
- [x] S-verdict-asked-once.1 **new** — `--once` at a phase's end, a report wrapped in a code fence, and
      an answer `verdict: no plan change`: `claude` is called twice, the second time with `--resume <id>`
      for `--session-id <id>`, every other argument the same, and the prompt above on stdin. The park's
      line is the phase end's, and its issue holds `plan-auditor: session <id>, verdict: no plan change`,
      the line `asked once more for the verdict line: verdict: no plan change` and the first report.
      The run log holds one `audit` start and the two end lines above, in that order, each with its own
      run's cost.
      Test: `VerdictAskedTest.test_a_fenced_report_is_asked_once` (`driver/tests/test_verdict_asked.py`).
      Red today: `claude` is called once, and the head reads `verdict: none`.
      Its break: the ask removed → one call.
      broken: the ask removed → AssertionError: differs: 0, 1, 2, 4, 5, 7
      Plan: N42 "The plan-auditor's report ends with one verdict line"
- [x] S-verdict-asked-once.2 **new** — `on` at level 3, the same report: the answer
      `verdict: no plan change` writes one `chain` record and opens no park; the answer
      `verdict: plan change` parks and writes none.
      Test: `VerdictAskedChainTest.test_the_answer_chains` (`driver/tests/test_verdict_asked.py`).
      Red today: the first case parks and writes no `chain` record. The second case's park is true today.
      Its break: the report's head written with the first verdict → no `chain` record.
      broken: the head written with the first verdict → AssertionError: differs: chains, no plan change, park issues, no plan change
      Plan: P53 "starts the next phase when the plan-auditor names no plan change"
- [x] S-verdict-asked-once.3 **new** — An answer with no exact verdict line (a fenced one), one with no
      result, one in an error and one past `--session-minutes` each park at the phase's end, exit 1,
      after exactly two calls of `claude` (the past-bound case with `--session-minutes 0.1` and an answer
      that sleeps 30 s, since the bound is the first session's too); the issue holds the head with `verdict: none`, the asked
      line with that case's `<what>`, and the first report. The last end line is
      `audit: Phase <a>, verdict: none`.
      Test: `VerdictAskedTest.test_an_answer_without_the_line_parks`.
      Red today: one call, and no asked line in the issue.
      Its break: the asked line left out of the report → no asked line in the issue.
      broken: the asked line left out of the report → AssertionError: differs: 4
      Plan: P25 "parks with the report"
- [x] S-verdict-asked-once.4 **new** — An answering session that leaves an untracked file parks
      `park: the plan-auditor changed `git status` (session `<id>`)`, and at level 3 does not chain,
      its answer `verdict: no plan change` notwithstanding. The last end line is
      `audit: Phase <a>, verdict: none` and the issue holds no report, as for a first session today.
      Test: `VerdictAskedChainTest.test_a_change_in_the_answer_parks`.
      Red today: there is no second session, so the park's line is the phase end's.
      Its break: the project not compared after the ask → a `chain` record.
      broken: the project not compared after the ask → AssertionError: differs: 0, 2, 3, 4
      Plan: P25 "parks with the report"
- [x] S-verdict-asked-once.5 **new** — On a run log with one asked audit that ended `no plan change`,
      `status` prints `phase-end audits: 1 (1 no plan change, 0 plan change, 0 no verdict)`.
      Test: `VerdictAskedTest.test_status_counts_an_asked_audit_once`.
      Red today: `phase-end audits: 2 (1 no plan change, 0 plan change, 0 no verdict)`.
      Its break: the first end line counted → 2.
      broken: the first end line counted → AssertionError: differs: 0
      Plan: N42 "The plan-auditor's report ends with one verdict line"
- [x] S-verdict-asked-once.6 **hold** — `claude` is called once, and the issue has no asked line, when the
      report ends in either exact line, and when the first session ends without a result, in an error
      or past `--session-minutes`, or changes the project.
      Test: `VerdictAskedTest.test_nothing_else_is_asked`.
      Its breaks: the driver asks whatever the verdict → two calls for an exact line; the driver asks
      after a session that ended in an error → two calls for that one.
      broken: the driver asks whatever the verdict → AssertionError: differs: 0, 1
      broken: the driver asks after a session in an error → AssertionError: differs: 0, 1
      Plan: P25 "parks with the report"

## Verify
```bash
python tooling/gates/test-parallel.py "test_verdict_asked.py"
python tooling/gates/test-parallel.py "test_phase_*.py"
python tooling/gates/test-parallel.py "test_stop_leaves.py"
python tooling/gates/test-parallel.py "test_status*.py"
```

## Notes
- **This pull request is the spec alone**, at the maintainer's request (2026-12-24): a departure from
  "Spec and code land together" (`specs/README.md`, "Short specs"). It is on a `specs/` branch, since
  the Evidence replay takes the merge of `change/verdict-asked-once` as the code's.
- **399-8 is split off.** The three fixes #374 names, each against today's code:
  a line in `driver/rules/session.md` breaks C17.2, which holds that file's text and which
  `SessionRulesTest.test_after_pr_line` compares line by line, so it needs a `Replaces:` line, and a
  short spec may not have one; the mount's file mode is not the driver's to set, as `box.py` gives
  `docker run` a bind mount and the 777 is how Docker shows a Windows folder; a ruff setting belongs to
  the project, since ruff has no environment variable that ignores a rule. The lightest is that
  setting in bearing's `pyproject.toml`, `ignore = ["EXE002"]` under `[tool.ruff.lint]`: no driver
  change and no spec here.
- **L1 is split off.** It is three limits, not one behaviour. A second `/on` in the next read
  (`driver/listen.py:117`) could be a short spec of its own: C24.11 speaks only of the same read. A
  `/stop` sent before the started run holds the lock is dropped as C24.4 says it must be, and Day 25's
  Notes keep that ("the maintainer sends it again"): changing it takes a `Replaces:` line, or a rule
  for runs started with `--telegram-on` only, and the maintainer's word. A queued `on:<n>` press has no
  date to drop it by, and C24.12's and C24.14's tests queue their presses before the listener starts:
  what replaces that is the maintainer's to decide first.
- **Assumed**, from a live run on 2026-12-24 (Claude Code 2.1.322, Haiku 5.5, no container): `claude -p
  --resume <id>` with the same `--agents` and `--agent` as the first run answers in the same session,
  here with the bare verdict line. Not settled there: whether a resumed run's `total_cost_usd` leaves
  out the first run's; the driver already adds them so for fixes.
- For the code's PR: Day 17's breaks find `what = review.changed(before, review.snapshot(project))`,
  `number = record.get("issue")` and `return VERDICTS.get(filled[-1], "none")` in `driver/audit.py`;
  each must stay there exactly once. So must, in `driver/status.py`'s `_audits`, Day 25's
  `and not (isinstance(r.get("outcome"), str) and r["outcome"].startswith("halt: "))` and Day 17's
  `x, y, z = (verdicts.count(v) for v in`: the new exclusion is a condition of its own.
- For the code's PR: `audit.run` (88 lines) and `driver/status.py` (652) are at the size limits
  `tooling/gates/code-size.json` records. The ask goes in a function of its own, neither grows.
- For the code's PR: `fake_audit.py` reads the id after `--session-id` and gives one reply to every
  call; it needs `--resume` and a second reply, and the level 3 tests a fake docker answer for
  `--resume`. Until then C17.12's `none` cases pass on an ask that "ended without a result".
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · the size limits the change
  meets, and two finds of recorded breaks beside it, were unsaid.
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · the Notes said a short spec
  could hold L1's lost `/stop`, which C24.4 holds as it is.
- **Defect** — found: auditor · cause: spec · made: none · catchable: auditor · the first end line was
  written after the ask, so a stop or a crash in the ask lost the first run's cost.
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · a changed project's end line
  and issue, the past-bound case's bound, the empty report and the second budget were unsaid.
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · the hold's one break reached
  one of its halves, and Verify left out the other readers of the audit's end lines.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the hold's error
  and changed-project replies were to hold a report with an exact line, so its second break would
  have asked nothing.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief gave
  `seen-red.py` the spec's prose to look for, which no test prints.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief let
  `.1` fail on today's code from an `IndexError`, not for the spec's reason.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief gave
  `.4` no way to have the fake docker's second answer write a file.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief's
  order in `.4` would have hidden the level 3 half behind the `--once` half.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · no
  test stopped or halted the ask, nor held that the first end line is written before it;
  `test_a_stop_or_a_halt_in_the_ask` does.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · the
  hold's past-bound case counted a call within 0.6 seconds, which a loaded machine can miss; the
  bound is now 0.1 minutes.
