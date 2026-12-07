# Day 18 — The level 3 trial's record: two phases at level 2, a phase end the driver chained, what it started, merged, parked and refused

**Phase:** 3 · **Depends on:** Day 17 · **Expected PRs:** 4 (the spec change, Track A, Track D, the close)

## Goal
The driver starts a phase of another project without the maintainer, and this repository holds
the record. The trial's project runs two phases in a row at level 2, until `status` reads level
3's count full; then at level 3 a phase end whose plan-auditor names no plan change starts the
next phase, and that phase's Day closes with its evidence replay green. The record names every
phase the driver started, every audit, every merge it made, every park and every refusal, and
gives the cost beside the baseline ($1.86 per merged pull request) and beside level 2 (Day 14's
record). `status` labels an audit's row as an audit (H17.3), and Day 13's freeze names its files
where they live now (H17.2). Day 18 is Phase 3's last Day and a stopping point: after its close,
step 6 runs the plan-auditor on the whole plan and the three end-of-phase auditors (`plan.md`,
Phase 3, "Stopping points"; N43, N44).

## Before this day (the maintainer's)
Track D cannot start until these are done. Each goes in the record's Set-up (C18.11).

- **The verdict line in bearing (H17.1).** Bearing's `.claude/agents/plan-auditor.md` takes the
  kit's paragraph from `bddfbb7` (the report's last line is exactly `verdict: no plan change` or
  `verdict: plan change`). At `7f8ec5d` it has only `Verdict: <one line: consistent / N findings,
  K block the phase>`, so every phase-end audit there reads `verdict: none` and parks, and level 3
  never chains. Merge it with the driver off.
- **Bearing's plan past its Day 24.** Bearing's `plan.md` ends at Phase 16 (Day 24), and its
  phases are one Day each. The run needs at least Phases 17 and 18 (Days 25 and 26), with their
  specs merged before the driver reaches them: a phase end chains only into a phase whose first
  Day's spec has merged (P53), and a Day with no spec parks at "write its day spec". Merge plan
  and spec pull requests with the driver off: a merge the driver did not make, inside a phase's
  span, keeps that phase from counting (N40, `status.level_3_run`).
- **The stop (P20).** Before the first level 2 run, stop one real step session with a `STOP`
  issue, and keep the output of `docker ps -a --filter name=driver-<session>` taken after the
  halt (the session and its container both gone). Stop it at level 2, on the run's first step,
  so no step at level 1 falls in the first level 2 phase's span.
- **The order of the run.** The run log at `state/run.jsonl` has 133 lines; the last is the park
  "park: the end of Phase 14: Day 23 starts Phase 15" (2026-11-22T00:18:44Z), and bearing's Day
  23 spec has since merged (#156). Close that park's issue, set `"level": 2` and `"review": true`
  in `driver.json`, and run `on` through Phase 15 (Day 23) and Phase 16 (Day 24). Phase 16's end
  parks with its audit's report, as level 2 does whatever the verdict (P25); a phase end parked
  at level 2 is not chained later. When `status` reads `level 3: 2 of 2 phases in a row at ...`,
  set `"level": 3` and run `on` through Phase 17 (Day 25): its end, with `verdict: no plan
  change`, chains into Phase 18 (Day 26), which the driver runs to its close.
- **If an audit names a plan change, or gives no verdict** (decided 2026-12-07): it parks. Fix
  bearing's plan as its report says, with the driver off, and go on at level 3 to the next phase
  end, with the next Days' specs merged. A park at level 3 keeps level 3 (P54 lowers only on an
  escape). The record names every audit and its verdict (C18.6).
- **The run log is kept**, as Day 14's was: the copies start at line 133 of `state/run.jsonl` (the
  park above, so the first level 2 phase's span begins in the copy) and at line 16 of
  `state/switches.jsonl`.

## In scope

Decided by the maintainer on 2026-12-07, where `plan.md` and the hand-offs leave it open:
- H17.1 is the maintainer's, before the run (above).
- H17.2: a hold here replaces C13.15, naming the files where they are now (C18.1), as C17.15
  replaced C16.19.
- H17.3: the audit's row label only (Track A). The running line and graph 11 stay out of scope.
- An audit that names a plan change does not end the trial: the run goes on to the next phase end.

- **Day 13's freeze, moved (spec change; H17.2).** C13.15's Verify diffs at `5d4f1b5` and
  `83cf2f2` name `tests/…`, paths the 2026-12-03 move took to `driver/tests/`, where the files
  differ from `5d4f1b5` in their root and imports. C18.1 freezes the same sixteen files at their
  new paths since `7cf5924`, the base C17.15 uses. `driver/rules/session.md`, which C13.15 let
  change by one line, is not in it: C14.19 and then C17.2 replaced that line's criterion.
- **An audit's row in `status` (Track A; H17.3, P55).** In the `steps:` block a `start` line
  whose `prefix` is `"audit"` prints `phase-end audit before <step>` where today `<step>`, the
  next step's sentence, stands alone, so the row no longer reads as that spec step's own outcome.
  The rest of the row is unchanged (the end's `audit: Phase <a>, verdict: <v>`, cost, refusals,
  session). A step's row and a review's row are unchanged (C18.2). Only `driver/status.py`'s
  `_steps` changes; its test is a new file, `driver/tests/test_status_audit_row.py`, since
  `test_status.py` and `test_status_trial.py` are frozen (C17.15, C18.1).
- **The record (Track D; N43, P53, P55, N28, N35, P20, H17.4).** `docs/trial/day-18.md` and four
  copies, lines as written: `docs/trial/run-18.jsonl` (`state/run.jsonl` from line 133),
  `docs/trial/switches-18.jsonl` (`state/switches.jsonl` from line 16),
  `docs/trial/refusals-18.jsonl` (`state/refusals/hooks.jsonl`, the trial's dates; empty if it
  has none) and `docs/trial/chain-18.md` (`state/chain-<session>.md` of the first `chain`
  record). The copies end at the line that records the merge of the chained phase's closing pull
  request; a line written later is not copied. The record has these sections, in this order:
  Set-up, The stop, Level 2, Level 3, Phases, Audits, Merges, Parks, Refusals, The reviewer,
  Cost, Unverified, Evidence. Its test is `driver/tests/test_trial_eighteen.py`
  (`TrialEighteenTest`). It reads only the record and the copies, and calls `runlog`'s and
  `status`'s functions with no `gh`, so CI can run it. The copies are data: Track D's PR may pass
  400 lines, with an `Oversized:` line naming them.

## Out of scope

- At the end of the last phase, the three end-of-phase auditors running by themselves (P25's
  second sentence): Day 18's stop decides whether a Phase 4 driver runs them (Day 17, Out of
  scope). Step 6 after this close runs them by hand.
- A running audit in `status`'s `in progress:` line: `_kind("audit")` still gives no kind, so it
  shows as a session with no step (Day 17, Out of scope). The record says whether a night
  showed one (C18.12).
- Graph 11 (`tooling/counts/driver-runs.py`) keying every audit session of a run log as one
  `audit` step with no PR or park, counted open. The record quotes what graph 11 shows for the
  trial (C18.12); a fix is a dashboard/ pull request after the close.
- `spec-drift.py` reading the kit's merges (H17.6): the maintainer's.
- The two light area pull requests of H17.5 (`tooling/test_token_usage.py`'s move, the file map
  graph's deletion): after Day 17's close, outside this Day (the open-Day rule).
- `plan.md`'s Unverified items the record answers: the plan-change PR after the stop edits them,
  not this Day.

## Tracks

| Track | Owner | Work |
|---|---|---|
| A | | The audit's row label in `driver/status.py`: C18.3 |
| D | | After the maintainer's runs, and after A merges: the record, its copies and its test: C18.4–C18.12 |

C18.1 and C18.2 hold today's code and are proved in this spec-change PR, their breaks recorded
in `specs/breaks/day-18.json` with `break.py --record` (D15.33). Track A depends on no run and
is built while the trial runs. Track D quotes `status`'s rows with Track A's label, and waits for
the chained phase's close and its evidence run. Every `new` criterion names its break, and each
track records it with `break.py --record`. Test files, new and edited:
- A: `StatusAuditRowTest` in `driver/tests/test_status_audit_row.py` (new).
- D: `TrialEighteenTest` in `driver/tests/test_trial_eighteen.py` (new).

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [ ] C18.1 **hold** — These files stay unchanged since `7cf5924`: `driver/tests/test_once_outcome.py`,
      `driver/tests/test_once_run.py`, `driver/tests/test_runlog.py`,
      `driver/tests/test_runlog_end.py`, `driver/tests/test_once_halt.py`,
      `driver/tests/test_halt_race.py`, `driver/tests/test_once_stop.py`,
      `driver/tests/test_session_bound.py`, `driver/tests/test_box_command.py`,
      `driver/tests/test_status.py`, `driver/tests/test_status_trial.py`,
      `driver/tests/test_level_2_sentence.py`, `driver/tests/test_on.py`,
      `driver/tests/test_contract.py`, `driver/tests/test_usage_limit.py` and
      `driver/tests/test_issues.py`: Verify's `7cf5924` diff prints nothing.
      Test: Verify's `git diff`.
      Replaces: C13.15 — was: the same files under `tests/`, unchanged since `5d4f1b5` and
      `83cf2f2`, paths the 2026-12-03 move took to `driver/tests/` (H17.2).
      Its break, in this spec-change PR: in `driver/tests/test_on.py`, a byte added at its end.
      Plan: N31 "The result event stays the record"
- [ ] C18.2 **hold** — A step's row and a review's row in `status`'s `steps:` block are as today:
      `python -m unittest driver.tests.test_status driver.tests.test_status_review
      driver.tests.test_phase_audit` passes.
      Its break, in this spec-change PR: in `driver/status.py`, find `return f"review of
      #{pulls[-1]}"`, replace `return f"review #{pulls[-1]}"`.
      Plan: P55 "parks by reason and refusals"
- [ ] C18.3 **new** — An audit's row in `status`'s `steps:` block names it as an audit. On a log
      holding a step's `start` and `end` ("Day 05 Track A: x", session `s1`), an audit's `start`
      (`"step": "Day 06: write its day spec"`, `"prefix": "audit"`, session `a1`) with its `end`
      (`"outcome": "audit: Phase 5, verdict: no plan change"`, `"cost_usd": 0.5`), and a second
      audit's `start` with no `end` (session `a2`), `_steps` gives the rows
      `  <at> Day 05 Track A: x: <outcome>, …` as today,
      ``  <at> phase-end audit before Day 06: write its day spec: audit: Phase 5, verdict: no plan change, $0.50, refusals 0, session `a1` ``
      and ``  <at> phase-end audit before Day 06: write its day spec: no end, $0.00, refusals 0, session `a2` ``.
      Red today: the audit's rows start `  <at> Day 06: write its day spec: `.
      Test: `StatusAuditRowTest.test_audit_row_named`, `StatusAuditRowTest.test_audit_with_no_end`.
      Plan: P55 "parks by reason and refusals"
      Its break: in `driver/status.py`'s `_steps`, the audit's label put back to `start.get("step")`.
- [ ] C18.4 **new** — The trial ran at level 2, then at level 3. The test builds a temporary state
      folder from the copies (`run-18.jsonl` as `run.jsonl`, `switches-18.jsonl` as
      `switches.jsonl`, `refusals-18.jsonl` as `refusals/hooks.jsonl`), never `docs/trial`, and
      calls `runlog.read` and `status`'s functions on it. `runlog.read` gives no reason. Every
      `start` line has an `end` line, or a later park "the run log names session `<id>` for this
      step, with no end", or a `halt` line of `switches-18.jsonl` names its session. Every
      `merged` and `closed` line's `pr` is named by an earlier `wait` line. Every step `start`
      (no `prefix` `review` or `audit`) carries `"level"` 2 or 3; the copy holds at least one
      with 3, and every one with 2 comes before the first with 3 ("level 3 from:", the Set-up).
      `status.level_3_run` on the copy's lines before "level 3 from:" gives 2. Every `merged`
      line with `"by": "driver"` comes after a `review` line for its `pr` with `"blockers": 0`.
      Red today: `docs/trial/run-18.jsonl` does not exist.
      Test: `TrialEighteenTest.test_run_log_is_a_level_3_trial`.
      Plan: N40 "counted by `status`"; N43 "the level 3 trial's day closed with its evidence replay green"
      Its break: the copy's first `"level": 3` changed to 2.
- [ ] C18.5 **new** — The driver started a phase. The copy holds at least one `chain` record whose
      line is `chain: the end of Phase <a>: Day <NN> starts Phase <b>`, and its session is an
      audit's whose `end` outcome is `audit: Phase <a>, verdict: no plan change`. The first step
      `start` after that record has a `step` that starts `Day <NN>`, with no park line between
      them. `docs/trial/chain-18.md` is that audit's report: its last line is `verdict: no plan
      change`. The record's Phases section names, for each `chain` record, its line, its session,
      its time and the URL of its comment on the run's issue
      (`https://github.com/Yusuprozimemet/bearing/issues/<n>#issuecomment-<digits>`, from
      `gh issue view <n> --repo Yusuprozimemet/bearing --json comments`), or "no comment" with
      the reason.
      Red today: `docs/trial/chain-18.md` does not exist.
      Test: `TrialEighteenTest.test_phase_started`, `TrialEighteenTest.test_every_chain_named`.
      Plan: P53 "the driver starts the next phase when the plan-auditor names no plan change in its report's verdict line and that phase's specs have merged"; N43 "every phase the driver started"
      Its break: the chain report's last line changed to `verdict: plan change`.
- [ ] C18.6 **new** — The record's Audits section names every audit `start` of the copy: its
      time, its session and its `end`'s outcome, or "no end". It quotes `status`'s
      `phase-end audits:`, `phases chained:` and `audits with no findings:` lines as they come
      out on the copy, or says the line is not printed (`status` prints none at 0), and the
      `steps:` rows of the audits, with Track A's label.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_every_audit_named`.
      Plan: P25 "the driver parks with the report until level 3"; P37 "the run log counts how often"
      Its break: one audit's session removed from the record.
- [ ] C18.7 **new** — The record names every merge the driver made (Merges: each `"by": "driver"`
      line's pull request, time and head), every merge it did not make (`merged by hand: #<n>`,
      for each `merged` line with no `by`), every park (Parks: its time and line, and `status`'s
      "parks by reason" lines on the copy), every refusal (Refusals: each `refused` entry's tool
      and input, each line of `refusals-18.jsonl`, and the `refusals.json` rows on the
      `dashboard-data` branch for the trial's dates, quoted), and every lowering (each
      `switches-18.jsonl` line with a `from`, or "no lowering"). The sections come in the order
      In scope gives.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_every_merge_named`, `TrialEighteenTest.test_every_park_named`,
      `TrialEighteenTest.test_every_refusal_named`, `TrialEighteenTest.test_sections_in_order`.
      Plan: N43 "every merge it made, every park and every refusal"; N28 "this repository's refusals.json on the dashboard-data branch"; P54 "The driver goes back one level on an escape"
      Its break: one driver merge's pull request removed from Merges.
- [ ] C18.8 **new** — The reviewer section names each `review` line of the copy: its pull request,
      its head, its blocker count, and the reviewer's PR comment's URL from `gh pr view <n>
      --repo Yusuprozimemet/bearing --json comments` (the comment whose body starts "review of
      `<head>` (session `<session>`)"), or "no comment" with the reason.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_every_review_named`.
      Plan: N35 "The reviewer's findings go in one comment on the pull request"
      Its break: one review's pull request removed from the section.
- [ ] C18.9 **new** — The Cost section holds `status`'s `cost:` line and `_reviewer`'s line as they
      come out on the copy (the test calls them), and `status._cost` on the copy's lines before
      "level 3 from:" and at or after it, as `level 2 alone:` and `level 3 alone:` lines. Beside
      them it quotes the baseline, $1.86 per merged pull request, and Day 14's `level 2 alone:
      $2.77, merged pull requests 2, $1.38 each (baseline $1.86)` (the test finds that line in
      `docs/trial/day-14.md`). It quotes the two sides of `python tooling/token-usage.py
      --compare --transcripts <an empty folder> --repo ../bearing --container
      state/claude/projects --split <the local date of "level 3 from:">`, and for each side the
      replies per merged pull request beside 34.4.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_cost_follows_the_copy`.
      Plan: P55 "An unattended run should not raise $1.86 per merged pull request or 34.4 replies per merged pull request, with the reviewer session counted in"
      Its break: the `cost:` line's dollars changed by one cent.
- [ ] C18.10 **new** — The stop. The record's The stop section names the `STOP` issue's number,
      the `halt` line of `switches-18.jsonl` that names the stopped session, that session's
      `start` line in the copy, and the copy's lines for it after the halt (none, or a park);
      and quotes `docker ps -a --filter name=driver-<session>`, run after the halt, printing no
      container. The stopped `start` carries `"level": 2`.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_stop_named`.
      Plan: P20 "an issue whose title starts with `STOP`"
      Its break: the stopped session's id changed in the record.
- [ ] C18.11 **new** — The Set-up names: the driver's `main`; bearing's commit that took the verdict
      line, with `git show <sha>:.claude/agents/plan-auditor.md | grep -n "verdict: no plan
      change"` quoted; bearing's plan's last Day before and after the extension; `driver.json`'s
      keys at each level; "level 2 from:" and "level 3 from:", each the `at` of the first step
      `start` with that level; and the chained phase's closing pull request with its evidence
      run: `gh run view <id> --repo Yusuprozimemet/bearing --exit-status` exit 0, quoted.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_set_up_follows_the_copy`.
      Plan: N43 "the level 3 trial's day closed with its evidence replay green"
      Its break: "level 3 from:" moved one second.
- [ ] C18.12 **new** — Unverified names each path H17.4 left untested, each with the copy's line
      that ran it or "not run in the trial": a real session's `PARK: the audit found nothing`;
      `on` reaching a phase end after a step of the same run; a halt during an audit; a chain
      record posted on a run's issue that `once.begin` opened later. It says whether `status`'s
      `in progress:` line showed a running audit (Out of scope), and quotes graph 11's step for
      the trial's audits from the page built after Track D's merge, or says why not.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_unverified_names_each_path`.
      Plan: none — what the trial did not reach; a test of each is a later Day's.
      Its break: one path's line removed.

## Verify
```bash
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/tests/test_once_outcome.py driver/tests/test_once_run.py driver/tests/test_runlog.py driver/tests/test_runlog_end.py driver/tests/test_once_halt.py driver/tests/test_halt_race.py driver/tests/test_once_stop.py driver/tests/test_session_bound.py driver/tests/test_box_command.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_level_2_sentence.py driver/tests/test_on.py driver/tests/test_contract.py driver/tests/test_usage_limit.py driver/tests/test_issues.py
python -m unittest driver.tests.test_status driver.tests.test_status_review driver.tests.test_phase_audit
python -m unittest driver.tests.test_status_audit_row
python -m unittest driver.tests.test_trial_eighteen
```

## Notes
- The chain cannot come at Phase 16's end. That end parks at level 2 (P25), and a park closed
  later lets the run go on without a chain record. So level 3 runs Phase 17 and chains at its
  end: bearing needs Days 25 and 26, not only "past its Day 24" (`plan.md`, Day 18).
- The stop at level 2 keeps the count: a step at level 1 inside Phase 15's span would keep that
  phase from counting (N40), and the trial would need a third level 2 phase.
- **Assumed** — `status.level_3_run` counts a phase's span from the copy's first line when no
  phase end comes before it, so a copy starting at line 133 (Phase 14's end park) gives Phase
  15 its span: `driver/status.py`'s comment at `level_3_run` ("from the log's first line") |
  not run on a real log: Track D's test runs it on the copy.
- **Assumed** — the driver reaching a closed phase-end park issue from before Day 17 (line 133)
  runs no audit for it and goes on to Day 23's first track | not run: the maintainer's first
  `on` shows it, and the record's Audits section says so.
