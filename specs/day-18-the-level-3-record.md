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

The trial did not reach level 3 (Notes, "Departure, 2026-12-08"): an escape lowered the level to
1 before its first level 2 phase ended, and nothing raised it. C18.4, C18.5, C18.9 and C18.11 record what
the run did instead; the level 3 Day N43 asks for is a hand-off to the plan-change PR after step 6.

## Before this day (the maintainer's)
Track D cannot start until these are done. Each goes in the record's Set-up (C18.11).

- **The verdict line in bearing (H17.1).** Bearing's `.claude/agents/plan-auditor.md` takes the
  kit's paragraph from `bddfbb7` (the report's last line is exactly `verdict: no plan change` or
  `verdict: plan change`). At `7f8ec5d` it has only `Verdict: <one line: consistent / N findings,
  K block the phase>`, so every phase-end audit there reads `verdict: none` and parks, and level 3
  never chains.
- **The kit's `spec-drift.py` in bearing (H16.1).** At `7f8ec5d` bearing's `spec-drift.py` writes
  no `found` on its Defect lines, so `on` at level 2 or 3 refuses bearing ("spec-drift.py's JSON
  has no days[i].defects[j].found", `driver/loop.py`'s `level_2_refusals` and `read_escapes`)
  until bearing takes the kit's `spec-drift.py` (`70fe106`).
- **Bearing's plan past its Day 24.** Bearing's `plan.md` ends at Phase 16 (Day 24), and its
  phases are one Day each. The run needs at least Phases 17 and 18 (Days 25 and 26), with their
  specs merged before the driver reaches them: a phase end chains only into a phase whose first
  Day's spec has merged (P53), and a Day with no spec parks at "write its day spec".
- **Merge with the driver off.** The bearing pull requests above, and any by hand during the run.
  While `on` runs, the driver waits on an open pull request it did not open and writes its
  `merged` line itself (`decide`'s "Waiting on"), which would put the maintainer's merge in a
  phase's span; and the driver halts when its own repository changes (`driver/home.py`'s
  `check`), so this repository's pull requests (Track A) merge and are pulled with the driver off.
- **Track A first.** Track A merges, and this repository's `main` is pulled, before the first
  `on`; the trial's nights then run on one driver commit, which the Set-up names, and each
  night's `on` output is kept.
- **The stop (P20).** On the run's first step, under `python run-steps.py on` at level 2 (not
  `--once`, whose `start` line carries no `level`, so the phase would not count, N40), stop the
  step session with a `STOP` issue, and keep the output of `docker ps -a --filter
  name=driver-<session>` taken after the halt (the session and its container both gone).
- **The order of the run.** The run log at `state/run.jsonl` has 133 lines; the last is the park
  "park: the end of Phase 14: Day 23 starts Phase 15" (2026-11-22T00:18:44Z, issue #155, still
  open), and bearing's Day 23 spec has since merged (#156). Close #155; `driver.json` already
  has `"level": 2` and `"review": true`. Run `on` through Phase 15 (Day 23) and Phase 16 (Day
  24). Phase 16's end parks with its audit's report, as level 2 does whatever the verdict (P25);
  a phase end parked at level 2 is not chained later. When `status` reads `level 3: 2 of 2
  phases in a row at ...`, set `"level": 3` and run `on` through Phase 17 (Day 25): its end,
  with `verdict: no plan change`, chains into Phase 18 (Day 26), which the driver runs to its
  close.
- **If a level 2 phase does not count** (an escape lowers the level, P54; or a merge by hand):
  after a lowering to 1, raise the level back to 2 (`run-steps.py raise`, which writes a raise
  line: `"event": "level"`, `"by": "maintainer"` and no `from`, `driver/switches.py`'s `lift`), then run another level 2 phase, with the next Day's plan and spec merged, until
  `status` reads 2 of 2. A lowering is a `switches.jsonl` line with a `from`, and the record
  names it and each raise (C18.7).
- **If an audit names a plan change, or gives no verdict** (decided 2026-12-07): it parks. Fix
  bearing's plan as its report says, with the driver off, and go on at level 3 to the next phase
  end, with the next Days' specs merged. The record names every audit and its verdict (C18.6).
- **The run log is kept**, as Day 14's was: the copies start at line 133 of `state/run.jsonl` (the
  park above, so the first level 2 phase's span begins after a phase end in the copy) and at
  line 16 of `state/switches.jsonl`.

## In scope

Decided by the maintainer on 2026-12-07, where `plan.md` and the hand-offs leave it open:
- H17.1 is the maintainer's, before the run (above).
- H17.2: a hold here replaces C13.15, naming the files where they are now (C18.1), as C17.15
  replaced C16.19.
- H17.3: the audit's row label only (Track A). The running line and graph 11 stay out of scope.
- An audit that names a plan change does not end the trial: the run goes on to the next phase end.

- **Day 13's freeze, moved (spec change; H17.2).** C13.15's Verify diffs at `5d4f1b5` (40 paths)
  and `83cf2f2` (2 paths) name `tests/…` and the driver's modules at the root, paths the
  2026-12-03 move took to `driver/tests/` and `driver/`, where they differ from `5d4f1b5` in
  their root and imports. C18.1 freezes the same forty-two files at their new paths since
  `7cf5924`, the base C17.15 uses; all forty-two are unchanged since then. `driver/rules/session.md`,
  which C13.15 let change by one line, is not in it: C14.19 and then C17.2 replaced that line's
  criterion. C18.1 and C18.2 are ticked in this spec-change PR, with their evidence, so the
  freeze holds while Tracks A and D run (`tooling/gates/invariants.py` reads a ticked hold only).
- **An audit's row in `status` (Track A; H17.3).** In the `steps:` block a `start` line whose
  `prefix` is `"audit"` prints `phase-end audit before <step>` where today `<step>`, the next
  step's sentence, stands alone, so the row no longer reads as that spec step's own outcome.
  The rest of the row is unchanged (the end's `audit: Phase <a>, verdict: <v>`, cost, refusals,
  session). A step's row and a review's row are unchanged (C18.2). Only `driver/status.py`'s
  `_steps` changes; its test is a new file, `driver/tests/test_status_audit_row.py`, since
  `test_status.py` and `test_status_trial.py` are frozen (C17.15, C18.1).
- **The record (Track D; N43, P53, P55, N28, N35, P20, H17.4).** `docs/trial/day-18.md` and four
  copies, lines as written: `docs/trial/run-18.jsonl` (`state/run.jsonl` from line 133),
  `docs/trial/switches-18.jsonl` (`state/switches.jsonl` from line 16),
  `docs/trial/refusals-18.jsonl` (`state/refusals/hooks.jsonl`, the trial's dates; empty if it
  has none) and `docs/trial/chain-18.md`, the report of the trial's one phase-end audit (Phase
  15's; the run wrote no `chain` record, C18.5): the last assistant text of its transcript, `state/claude/projects/-work/<session>.jsonl`, uncut.
  The driver removes `state/chain-<session>.md` once its comment posts (`driver/loop.py`), the
  comment is cut at 60,000 characters, and `state/sessions/<session>.events.jsonl` holds no
  report text (`driver/stream.py` writes `at` and `kind` only, for a result). The copies end at the run's last line, its park
  `park: every day is done` (line 242 of `state/run.jsonl`; `state/switches.jsonl` to line 34, its last line before
  that park);
  a line written later is not copied. The record
  has these sections, in this order: Set-up, The stop, Level 2, Level 3, Phases, Audits,
  Merges, Parks, Refusals, The reviewer, Cost, Unverified, Evidence. Its test is
  `driver/tests/test_trial_eighteen.py` (`TrialEighteenTest`). It reads only the record and the
  copies, and calls `runlog`'s and `status`'s functions with no `gh`, so CI can run it. Each of
  its assertions fails with a fixed message that names the criterion and holds no session id,
  head, time or path (break.py refuses those): the breaks below name the message. The copies
  are data: Track D's PR may pass 400 lines, with an `Oversized:` line naming them.

## Out of scope

- At the end of the last phase, the three end-of-phase auditors running by themselves (P25's
  second sentence): Day 18's stop decides whether a Phase 4 driver runs them (Day 17, Out of
  scope). Step 6 after this close runs them by hand.
- A running audit in `status`'s `in progress:` line: `_kind("audit")` still gives no kind, so it
  shows as a session with no step (Day 17, Out of scope). The record says whether a night
  showed one (C18.12).
- Graph 11 (`tooling/counts/driver-runs.py`) keying every audit session of a run log as one
  `audit` step with no PR or park, counted open. The record quotes what `driver-runs.py` counts
  on the copy (C18.12); a fix is a dashboard/ pull request after the close.
- `spec-drift.py` reading the kit's merges (H17.6): the maintainer's.
- The two light area pull requests of H17.5 (`tooling/test_token_usage.py`'s move, the file map
  graph's deletion): outside this Day (the open-Day rule).
- `plan.md`'s Unverified items the record answers, and what `plan.md` leaves to "Day 18's stop"
  (whether a Telegram `/merge` counts as the maintainer's merge, `plan.md` line 760; the
  post-merge replay's count, line 902; the stop's reading, line 779): step 6 and the
  plan-change PR after it, not this Day.

## Tracks

| Track | Owner | Work |
|---|---|---|
| A | | The audit's row label in `driver/status.py`: C18.3 |
| D | | After the maintainer's runs, and after A merges: the record, its copies and its test: C18.4–C18.12 |

C18.1 and C18.2 hold today's code and are proved and ticked in this spec-change PR, their breaks
recorded in `specs/breaks/day-18.json` with `break.py --record` (D15.33). Track A merges before
the trial's first `on` (Before this day). Track D quotes `status`'s rows with Track A's label,
and starts after the run's last park (`park: every day is done`; no phase chained, Notes,
"Departure, 2026-12-08"). Every `new` criterion names its
break, and each track records it with `break.py --record`; Track D's finds name the record's
text, which its brief fixes. Test files, new and edited:
- A: `StatusAuditRowTest` in `driver/tests/test_status_audit_row.py` (new).
- D: `TrialEighteenTest` in `driver/tests/test_trial_eighteen.py` (new).

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [x] C18.1 **hold** — The forty-two files C13.15 froze stay unchanged since `7cf5924`, at their
      paths now: `driver/decide.py`, `driver/steps.py`, `driver/home.py` and thirty-nine test
      files under `driver/tests/`, those Verify's first line names. Verify's `7cf5924` diff
      prints nothing.
      Test: Verify's `git diff`.
      Replaces: C13.15 — was: the same files under `tests/` and at the root, unchanged since
      `5d4f1b5` and `83cf2f2`, paths the 2026-12-03 move took to `driver/` (H17.2).
      Its break, in this spec-change PR: in `driver/tests/test_on.py`, find
      `f"Next step: {DASHED}", f"Next step: {SECOND}"]),`, replace it with the same text and `#`.
      Plan: N31 "The result event stays the record"
      Evidence: Verify's `git -c core.safecrlf=false diff --exit-code 7cf5924` line prints nothing on `main` at `9f8bc1e` (proved in this spec-change PR).
      broken: a byte added to driver/tests/test_on.py (C18.1) → )
- [x] C18.2 **hold** — A step's row and a review's row in `status`'s `steps:` block are as today:
      `python -m unittest driver.tests.test_status driver.tests.test_status_review
      driver.tests.test_phase_audit` passes.
      Its break, in this spec-change PR: in `driver/status.py`, find `return f"review of
      #{pulls[-1]}"`, replace `return f"review #{pulls[-1]}"`.
      Plan: none — the wording of `status`'s rows (H17.3); what they count is P55's, unchanged.
      Evidence: `python -m unittest driver.tests.test_status driver.tests.test_status_review driver.tests.test_phase_audit` passes on `main` at `9f8bc1e`, Ran 21 tests, OK (proved in this spec-change PR).
      broken: the review row's label (C18.2) → AssertionError: 'review #7' != 'review of #7'
- [x] C18.3 **new** — An audit's row in `status`'s `steps:` block names it as an audit. On a log
      holding a step's `start` and `end` ("Day 05 Track A: x", session `s1`), an audit's `start`
      (`"step": "Day 06: read the spec against the code, then the spec-change PR"`, `"prefix":
      "audit"`, session `a1`) with its `end` (`"outcome": "audit: Phase 5, verdict: no plan
      change"`, `"cost_usd": 0.5`), and a second audit's `start` with no `end` (session `a2`),
      `_steps` gives the step's row as today,
      ``  <at> phase-end audit before Day 06: read the spec against the code, then the spec-change PR: audit: Phase 5, verdict: no plan change, $0.50, refusals 0, session `a1` ``
      and ``  <at> phase-end audit before Day 06: read the spec against the code, then the spec-change PR: no end, $0.00, refusals 0, session `a2` ``.
      Red today: the audit's rows start `  <at> Day 06: read the spec against the code, then the spec-change PR: `.
      Test: `StatusAuditRowTest.test_audit_row_named`, `StatusAuditRowTest.test_audit_with_no_end`.
      Its break: in `driver/status.py`'s `_steps`, the audit's label put back to `start.get("step")`.
      Plan: none — the wording of one row (H17.3).
      Evidence: `StatusAuditRowTest.test_audit_row_named`, `StatusAuditRowTest.test_audit_with_no_end` pass on `main` at `da25d3e` (#349).
      seen red: python -m unittest driver.tests.test_status_audit_row on main → AssertionError: the audit with no end has no phase-end audit label
      broken: the audit's row label put back to the step's sentence (C18.3) → AssertionError: the audit with no end has no phase-end audit label
- [x] C18.4 **new** — The trial ran at level 2 until an escape lowered it to 1, and no step ran
      at level 3. The test builds a temporary state
      folder from the copies (`run-18.jsonl` as `run.jsonl`, `switches-18.jsonl` as
      `switches.jsonl`, `refusals-18.jsonl` as `refusals/hooks.jsonl`), never `docs/trial`, and
      calls `runlog.read` and `status`'s functions on it. `runlog.read` gives no reason. Every
      `start` line has an `end` line, or a later park "the run log names session `<id>` for this
      step, with no end", or a `halt` line of `switches-18.jsonl` names its session. Every
      `merged` and `closed` line's `pr` is named by an earlier `wait` line. No `start` line
      carries `"level": 3`. `switches-18.jsonl` holds exactly one lowering (a line with a
      `from`: `"from": 2`, `"level": 1`, `"escapes": ["D23.4"]`) and no raise (an `"event":
      "level"` line with no `from`) after it. Every step `start` (no `prefix` `review` or
      `audit`) before the lowering's `at` carries `"level": 2`, and every one after it carries no
      `level` (`driver/loop.py` writes no level at 1). `status.level_3_run` on the copy gives 0,
      and the Level 2 section quotes `status`'s `level 3:` line on the copy, names Phase 15 (Day
      23) as the one phase run at level 2, and says why it does not count: the lowering falls in
      its span. The Level 3 section says no step ran at level 3, and why: the lowering, no raise
      (D18.21), and no audit at the ends of Phases 16 and 17 (D18.20). Every `merged` line with
      `"by": "driver"` comes after a `review` line for its `pr` with `"blockers": 0`.
      Red today: `docs/trial/run-18.jsonl` does not exist.
      Test: `TrialEighteenTest.test_run_log_is_the_trial`.
      Its break: in `docs/trial/switches-18.jsonl`, find `"escapes": ["D23.4"], "from": 2}`,
      replace `"escapes": ["D23.4"]}`, so the line becomes a raise and the copy holds no lowering
      → "C18.4: not exactly one lowering" (the test counts the lowerings before it checks for a
      raise and before `level_3_run`, which the break takes to 1).
      Plan: N40 "counted by `status`"; P54 "The driver goes back one level on an escape"
      Evidence: `TrialEighteenTest.test_run_log_is_the_trial` passes on `main` at `da25d3e` (#351).
      seen red: python -m unittest driver.tests.test_trial_eighteen.TrialEighteenTest.test_run_log_is_the_trial on main → AssertionError: docs/trial/run-18.jsonl does not exist
      broken: the lowering made a raise in the switch log copy (C18.4) → AssertionError: C18.4: not exactly one lowering
- [x] C18.5 **new** — The driver started no phase, and the record says why. The copy holds no
      `chain` record and exactly one audit `start` (`"prefix": "audit"`); that audit's `end`
      outcome is `audit: Phase 15, verdict: no plan change`, and the copy's next line is the park
      `park: the end of Phase 15: Day 24 starts Phase 16` (below level 3 a phase end parks
      whatever the verdict, P25). The last non-empty line of `docs/trial/chain-18.md`, that
      audit's report, stripped, is `verdict: no plan change`. The record's Phases section names
      each phase the run reached, Phases 15 to 18 (Days 23 to 26), with the level its steps ran
      at and how its end came out: parked after its audit (15), no audit because its next Day's
      spec step had merged before the run (16 and 17, C01.3, D18.20), or `park: every day is
      done` (18).
      Red today: `docs/trial/chain-18.md` does not exist.
      Test: `TrialEighteenTest.test_no_phase_started`, `TrialEighteenTest.test_every_phase_named`.
      Its break: the report's last line changed to `verdict: plan change` → "C18.5: the audit's
      report does not end with no plan change".
      Plan: P25 "the driver parks with the report until level 3"; N43 "every phase the driver started"
      Evidence: `TrialEighteenTest.test_no_phase_started`, `TrialEighteenTest.test_every_phase_named` pass on `main` at `da25d3e` (#351).
      seen red: python -m unittest driver.tests.test_trial_eighteen.TrialEighteenTest.test_no_phase_started on main → AssertionError: docs/trial/chain-18.md does not exist
      seen red: python -m unittest driver.tests.test_trial_eighteen.TrialEighteenTest.test_every_phase_named on main → AssertionError: docs/trial/day-18.md does not exist
      broken: the audit's report ending plan change (C18.5) → AssertionError: C18.5: the audit's report does not end with no plan change
- [x] C18.6 **new** — The record's Audits section names every audit `start` of the copy: its
      time, its session and its `end`'s outcome, or "no end"; and, for each phase end, how many
      audits ran on it (more than one when a park issue failed to open and the next `on` ran
      the audit again, Day 17's Out of scope). It quotes `status`'s `phase-end audits:`,
      `phases chained:` and `audits with no findings:` lines as they come out on the copy, or
      says the line is not printed (`status` prints none at 0), and the `steps:` rows of the
      audits, with Track A's label.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_every_audit_named`.
      Its break: one audit's session removed from the Audits section → "C18.6: an audit start
      not named".
      Plan: P25 "the driver parks with the report until level 3"; P37 "the run log counts how often"
      Evidence: `TrialEighteenTest.test_every_audit_named` passes on `main` at `da25d3e` (#351).
      seen red: python -m unittest driver.tests.test_trial_eighteen.TrialEighteenTest.test_every_audit_named on main → AssertionError: docs/trial/day-18.md does not exist
      broken: the audit's session removed from Audits (C18.6) → AssertionError: C18.6: an audit start not named
- [x] C18.7 **new** — The record names every merge the driver made (Merges: each `"by": "driver"`
      line's pull request, time and head), every merge it did not make (`merged by hand: #<n>`,
      for each `merged` line with no `by`), every park (Parks: its time and line, and `status`'s
      "parks by reason" lines on the copy; and each `halt` line of `switches-18.jsonl`, the
      STOP's too, by its `at` and `why`; `test_every_park_named` reads the Parks section only, and
      fails "C18.7: a halt not named" on one left out, its break the 21:04:25Z halt removed from
      Parks), every refusal (Refusals: each `refused` entry's tool
      and input, each line of `refusals-18.jsonl`, and the `refusals.json` rows on the
      `dashboard-data` branch for the trial's dates, quoted), every lowering (each
      `switches-18.jsonl` line with a `from`, or "no lowering") and every raise (each `"event":
      "level"` line with no `from`, or "no raise"). The sections come in the order
      In scope gives.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_every_merge_named`, `TrialEighteenTest.test_every_park_named`,
      `TrialEighteenTest.test_every_refusal_named`, `TrialEighteenTest.test_sections_in_order`.
      Its break: one driver merge's pull request removed from Merges → "C18.7: a driver merge
      not named".
      Plan: N43 "every merge it made, every park and every refusal"; N28 "this repository's refusals.json on the dashboard-data branch"; P54 "The driver goes back one level on an escape"
      Evidence: `TrialEighteenTest.test_every_merge_named`, `TrialEighteenTest.test_every_park_named`, `TrialEighteenTest.test_every_refusal_named`, `TrialEighteenTest.test_sections_in_order` pass on `main` at `da25d3e` (#351).
      seen red: python -m unittest driver.tests.test_trial_eighteen.TrialEighteenTest.test_every_merge_named on main → AssertionError: docs/trial/day-18.md does not exist
      broken: #174's driver merge unnamed in Merges (C18.7) → AssertionError: C18.7: a driver merge not named
      broken: the maintainer's halt removed from Parks (C18.7) → AssertionError: C18.7: a halt not named
- [x] C18.8 **new** — The reviewer section names each `review` line of the copy: its pull request,
      its head, its blocker count, and the reviewer's PR comment's URL from `gh pr view <n>
      --repo Yusuprozimemet/bearing --json comments` (the comment whose body starts "review of
      `<head>` (session `<session>`)"), or "no comment" with the reason.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_every_review_named`.
      Its break: one review's pull request removed from the section → "C18.8: a review not
      named".
      Plan: N35 "The reviewer's findings go in one comment on the pull request"
      Evidence: `TrialEighteenTest.test_every_review_named` passes on `main` at `da25d3e` (#351).
      seen red: python -m unittest driver.tests.test_trial_eighteen.TrialEighteenTest.test_every_review_named on main → AssertionError: docs/trial/day-18.md does not exist
      broken: #181's review unnamed in The reviewer (C18.8) → AssertionError: C18.8: a review not named
- [x] C18.9 **new** — The Cost section holds `status`'s `cost:` line and `_reviewer`'s line as they
      come out on the copy (the test calls them), and `status._cost` on the copy's lines before
      the Set-up's "lowered at:" and at or after it, as `level 2 alone:` and `level 1 alone:`
      lines. Beside
      them it quotes the baseline, $1.86 per merged pull request, and Day 14's `level 2 alone:
      $2.77, merged pull requests 2, $1.38 each (baseline $1.86)` (the test finds that line in
      `docs/trial/day-14.md`). It quotes the "after" side of `python tooling/token-usage.py
      --compare --transcripts <an empty folder> --repo ../bearing --container
      state/claude/projects --split <the local date of the trial's first level 2 start>`, and
      its replies per merged pull request beside 34.4. `--split` takes a date, so that side
      holds the trial's level 2 and level 1 together; the "before" side, from 2026-11-02, holds
      the Day 8 and Day 14 trials, and is not quoted.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_cost_follows_the_copy`.
      Its break: the `cost:` line's dollars changed by one cent → "C18.9: cost line differs
      from status".
      Plan: P55 "An unattended run should not raise $1.86 per merged pull request or 34.4 replies per merged pull request, with the reviewer session counted in"
      Evidence: `TrialEighteenTest.test_cost_follows_the_copy` passes on `main` at `da25d3e` (#351).
      seen red: python -m unittest driver.tests.test_trial_eighteen.TrialEighteenTest.test_cost_follows_the_copy on main → AssertionError: docs/trial/day-18.md does not exist
      broken: the cost line's dollars one cent off (C18.9) → AssertionError: C18.9: cost line differs from status
- [x] C18.10 **new** — The stop. The record's The stop section names the `STOP` issue's number,
      the `halt` line of `switches-18.jsonl` that names the stopped session, that session's
      `start` line in the copy, and the copy's lines for it after the halt (none, or a park);
      and quotes `docker ps -a --filter name=driver-<session>`, run after the halt, printing its
      header and no container. The stopped `start` carries `"level": 2`.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_stop_named`.
      Its break: the stopped session's id changed in the record → "C18.10: the halted session
      not named".
      Plan: P20 "an issue whose title starts with `STOP`"
      Evidence: `TrialEighteenTest.test_stop_named` passes on `main` at `da25d3e` (#351).
      seen red: python -m unittest driver.tests.test_trial_eighteen.TrialEighteenTest.test_stop_named on main → AssertionError: docs/trial/day-18.md does not exist
      broken: the halted session's id changed in The stop (C18.10) → AssertionError: C18.10: the halted session not named
- [x] C18.11 **new** — The Set-up names: the driver's `main` the nights ran on; bearing's commit
      that took the verdict line, with `git show <sha>:.claude/agents/plan-auditor.md | grep -n
      "verdict: no plan change"` quoted, and the one that took the kit's `spec-drift.py`
      (H16.1); bearing's plan's last Day before and after the extension; `driver.json`'s keys at
      each level; "level 2 from:", the `at` of the first step `start` with `"level": 2`, and
      "lowered at:", the `at` of `switches-18.jsonl`'s lowering. The Evidence section names the
      closing pull request of the level 2 phase (bearing #175, Day 23, merged by the driver) and
      of the run's last phase (bearing #187, Day 26), each with
      its evidence run: `gh run view <id> --repo Yusuprozimemet/bearing --exit-status`, exit 0,
      quoted, and the command that makes each other section's quotes.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_set_up_follows_the_copy`.
      Its break: "lowered at:" moved one second → "C18.11: lowered at is not the lowering's
      time".
      Plan: none — the record's set-up and evidence; N43's level 3 Day was not reached (Notes,
      "Departure, 2026-12-08").
      Evidence: `TrialEighteenTest.test_set_up_follows_the_copy` passes on `main` at `da25d3e` (#351).
      seen red: python -m unittest driver.tests.test_trial_eighteen.TrialEighteenTest.test_set_up_follows_the_copy on main → AssertionError: docs/trial/day-18.md does not exist
      broken: lowered at moved one second (C18.11) → AssertionError: C18.11: lowered at is not the lowering's time
- [x] C18.12 **new** — Unverified names each path H17.4 left untested, each with the copy's line
      that ran it or "not run in the trial": a real session's `PARK: the audit found nothing`;
      `on` reaching a phase end after a step of the same run (`loop.py`'s `record` branch); a
      halt during an audit (`audit.py`'s `halted_after`); a STOP's `-9` off Linux; a chained
      step that parks or ends before any run's issue opens; the chain comment posted right away
      and from `open_record`; `--dry-run` with a chain record; the comment's `timed out` and
      `exited <code>` wording; `level_3_run`'s de-duplication of a park and a chain of one phase
      end; and the `line == step.line` guard. It says whether `status`'s `in progress:` line
      showed a running audit (Out of scope), and quotes what `python tooling/counts/driver-runs.py
      --state <the copy's temporary folder> --out <a scratch file>` counts for the trial's
      audits, run before Track D's PR.
      Red today: `docs/trial/day-18.md` does not exist.
      Test: `TrialEighteenTest.test_unverified_names_each_path`.
      Its break: one path's line removed → "C18.12: an H17.4 path not named".
      Plan: none — what the trial did not reach; a test of each is a later Day's.
      Evidence: `TrialEighteenTest.test_unverified_names_each_path` passes on `main` at `da25d3e` (#351).
      seen red: python -m unittest driver.tests.test_trial_eighteen.TrialEighteenTest.test_unverified_names_each_path on main → AssertionError: docs/trial/day-18.md does not exist
      broken: the halted_after path's line renamed in Unverified (C18.12) → AssertionError: C18.12: an H17.4 path not named

## Verify
```bash
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/tests/test_once_outcome.py driver/tests/test_once_run.py driver/tests/test_runlog.py driver/tests/test_runlog_end.py driver/tests/test_once_halt.py driver/tests/test_halt_race.py driver/tests/test_once_stop.py driver/tests/test_session_bound.py driver/tests/test_box_command.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_level_2_sentence.py driver/tests/test_on.py driver/tests/test_contract.py driver/tests/test_decide.py driver/tests/test_dry_run.py driver/tests/test_steps.py driver/tests/test_tree.py driver/tests/test_config.py driver/tests/test_encoding.py driver/tests/test_halt.py driver/tests/test_halt_report.py driver/tests/test_home.py driver/tests/test_hooks.py driver/tests/test_off.py driver/tests/test_once_park_issues.py driver/tests/test_once_parks.py driver/tests/test_preflight.py driver/tests/test_recovery_table.py driver/tests/test_lock_takeover.py driver/decide.py driver/steps.py driver/home.py driver/tests/test_failures.py driver/tests/test_runlog_fix.py driver/tests/test_wait.py driver/tests/test_kit_copy.py driver/tests/test_lock.py driver/tests/test_live_cli.py driver/tests/test_live_once.py driver/tests/test_usage_limit.py driver/tests/test_issues.py
python -m unittest driver.tests.test_status driver.tests.test_status_review driver.tests.test_phase_audit
python -m unittest driver.tests.test_status_audit_row
python -m unittest driver.tests.test_trial_eighteen
```

## Notes
- The chain cannot come at Phase 16's end. That end parks at level 2 (P25), and a closed park
  answers the phase end (`driver/once.py`), so no chain follows it. So level 3 runs Phase 17 and
  chains at its end: bearing needs Days 25 and 26, not only "past its Day 24" (`plan.md`, Day
  18). My choice, not asked; so is stopping the session at level 2.
- **Assumed** — `status.level_3_run` gives Phase 15 its span from the line after Phase 14's end
  park, line 133 of `state/run.jsonl` and the copy's first line: the spec-auditor ran it on line
  133 and a stand-in Phase 15 (a stopped level 2 start, its no-end park, a driver merge, an
  audit, the end park) and Phase 16 → 2, the phase given as an int or a string.
- **Assumed** — a closed phase-end park from before Day 17 (#155, line 133) runs no audit at the
  next `on`: `driver/once.py`'s check and `OnceParksTest.test_phase_end_answered` | the
  maintainer's first `on` shows it; the Audits section says so.
- **Assumed** — `gh issue view` and `gh pr view` with `--json comments` give each comment's
  `url` (gh 2.93.0, PR #154's comment, the spec-auditor); `docker ps -a --filter name=<none>`
  prints its header only (Docker 29.9.3, the spec-auditor); `gh run view <id> --exit-status`
  exits 0 on a successful run | not run: the maintainer, at Track D.
- **Assumed** — an audit session's last assistant text in its transcript,
  `state/claude/projects/-work/<session>.jsonl`, is its final reply, the report: the
  spec-auditor checked one existing session there | not run on a real audit: Track D reads it,
  and says so if it does not.
- **Defect** D18.1 — found: auditor · at: audit · cause: process · made: Day 18 · catchable: self ·
  C18.1 named 16 of the 42 files C13.15 froze: the writer read C13.15's Verify line through a
  400-character cut and took the cut for the whole line (fixed in this spec-change PR).
- **Defect** D18.2 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  Before this day missed H16.1, bearing's `spec-drift.py` with no `found`, which makes `on`
  refuse bearing at level 2 and 3 (fixed in this spec-change PR).
- **Defect** D18.3 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  Track A was to be "built while the trial runs", but the driver halts when its own repository
  changes (`driver/home.py`); Track A now merges before the first `on` (fixed in this
  spec-change PR).
- **Defect** D18.4 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  `chain-18.md` was to copy `state/chain-<session>.md`, which `driver/loop.py` removes once its
  comment posts; it now copies the audit's result event (fixed in this spec-change PR).
- **Defect** D18.5 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  C18.12 quoted graph 11 from the page built after Track D's own merge, which Track D's PR
  cannot hold; it now quotes `driver-runs.py` run on the copy (fixed in this spec-change PR).
- **Defect** D18.6 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  five breaks changed a session id, head or time, which the test would print and break.py
  refuses; each now names a fixed failure message (fixed in this spec-change PR).
- **Defect** D18.7 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  the stop did not say `on`: under `--once` its `start` line has no `level`, and Phase 15 would
  not count (fixed in this spec-change PR).
- **Defect** D18.8 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  "driver off" gave a wrong reason (a hand merge with the driver off writes no `merged` line);
  the reasons are the wait on an open pull request and the driver's own home (fixed in this
  spec-change PR).
- **Defect** D18.9 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  C18.4 failed on a legitimate lowering (a level 2 start after level 3), and the run order had no
  step for a level 2 phase that does not count (fixed in this spec-change PR).
- **Defect** D18.10 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  C18.9 read `--split` as splitting level 2 from level 3; it takes a date (fixed in this
  spec-change PR).
- **Defect** D18.11 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  C18.12 named 4 of H17.4's untested paths (fixed in this spec-change PR).
- **Defect** D18.12 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  the Level 2, Level 3 and Evidence sections had no content any criterion named (fixed in this
  spec-change PR: C18.4, C18.11).
- **Defect** D18.13 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  C18.1 unticked would leave 13 of its first 16 files frozen by nothing between this PR's merge
  and the close, C13.15 being replaced; C18.1 and C18.2 are ticked here (fixed in this
  spec-change PR).
- **Defect** D18.14 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  Day 17's "Day 18 counts it" (a second audit of one phase end) had no criterion (fixed in this
  spec-change PR: C18.6).
- **Defect** D18.15 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  C18.3's fixture started an audit on "write its day spec", a step `phase_end` never audits;
  `Plan:` lines of C18.2 and C18.3 named P55, which their wording does not serve (fixed in this
  spec-change PR).
- **Defect** D18.16 — found: auditor · at: audit · cause: spec · made: Day 18 · catchable: self ·
  the first Assumed line said Phase 15's span runs "from the copy's first line"; line 133 is
  itself Phase 14's end, so the span starts after it (fixed in this spec-change PR).
- **Defect** D18.17 — found: auditor · at: recheck · cause: spec · made: Day 18 · catchable: auditor ·
  the first fix took `chain-18.md` from the session's events file, which holds no report text
  (`driver/stream.py`); it now takes the transcript's last assistant text (fixed in this
  spec-change PR).
- **Defect** D18.18 — found: auditor · at: recheck · cause: spec · made: Day 18 · catchable: auditor ·
  C18.4's break (the first level 3 start set to 2) would not trip its own test, since
  `level_3_run` still counts back from Phase 16's park; it now drops one driver merge's `by`
  (fixed in this spec-change PR).
- **Defect** D18.19 — found: auditor · at: recheck · cause: spec · made: Day 18 · catchable: auditor ·
  C18.4's first fix still failed on a lowering to 1, whose starts carry no `level`, and the run
  order named no raise back to 2 (fixed in this spec-change PR).
- **Departure, 2026-12-08** — the trial ended without level 3. `state/run.jsonl` lines 133–242
  and `state/switches.jsonl` lines 16–34: Phase 15 (Day 23) ran at level 2, and the driver merged
  bearing #174 and #175 after reviews with 0 blockers; Day 23's escape D23.4 lowered the level to
  1 at 18:05:07Z, inside Phase 15's span, so `status.level_3_run` gives 0; Phase 15's one
  audit said `verdict: no plan change` and parked; Days 24 to 26 ran at level 1 (the maintainer
  merged #181 to #187); the ends of Phases 16 and 17 ran no audit; the run parked `park: every
  day is done` at 22:42:42Z. No `start` carries level 3 and no `chain` record was written, so
  C18.4, C18.5 and the level 3 parts of C18.9 and C18.11 could not be met as written. The
  maintainer chose, at Track D's start, to record what the run did rather than run more of it:
  this spec change rewrites those four to the copy, and P53's chain on a real run and N43's
  level 3 Day go as a hand-off to the plan-change PR after step 6. The title is left as written,
  the Day's promise; this Note and the Goal's last line say it was not kept. Both closing pull requests the record names have a green evidence run
  on bearing (#175: 48124752046; #187: 48178206303).
- **Defect** D18.20 — found: self · cause: process · made: Day 18 · catchable: auditor ·
  the set-up's bearing #161 and #162 merged Days 25's and 26's specs on `day-NN/spec-*`
  branches, so bearing's spec-drift counted both spec steps done, and the ends of Phases 16
  and 17 had no step left to park at (C01.3, `steps.phase_end`); neither ran an audit. Seen at
  21:04Z, after Day 25 Track A started: the maintainer's halt, line 30 of `state/switches.jsonl`
  (no session), and #183 merged by hand with the driver off; the record's Parks section names
  that halt (C18.7).
- **Defect** D18.22 — found: auditor · at: recheck · cause: spec · made: Day 18 · catchable: self ·
  this spec change's first draft let C18.4's break report another message by assertion order,
  dropped N43 "every phase the driver started" from C18.5, sent N43's level 3 Day to "step 6"
  (not an owner), said the lowering came after Phase 15, and ended the switches copy "at the
  park" on an `escapes` line (fixed in this spec-change PR).
- **Defect** D18.23 — found: auditor · at: recheck · cause: spec · made: Day 18 · catchable: self ·
  D18.20 said the record names the maintainer's halt at 21:04Z, but no criterion asked for a
  halt with no session; C18.7 now names every halt, and a third recheck had its test read the
  Parks section only, so The stop's copy of the STOP halt cannot pass for it (fixed in this
  spec-change PR).
- **Defect** D18.21 — found: self · cause: process · made: Day 18 · catchable: self ·
  after D23.4's lowering the run went on at level 1; Before this day's "If a level 2 phase does
  not count" (raise back to 2, run another level 2 phase) was not followed, so no second level 2
  phase and no level 3 could follow.
- **Defect** D18.24 — found: track-reviewer · at: Track D brief · cause: process · made: Day 18 · catchable: self · the brief said the driver's merges of #174 and #175 had no head in the copy; both have one (my summary of the copy dropped the `head` field; fixed in the brief).
- **Defect** D18.25 — found: track-reviewer · at: Track D brief · cause: process · made: Day 18 · catchable: track-reviewer · the brief's C18.6 check could pass with the audit's line gutted, since the audit's `steps:` row in the same section holds the same time, session and outcome; the test matches the whole line (fixed in #351).
- **Defect** D18.26 — found: track-reviewer · at: Track D brief · cause: process · made: Day 18 · catchable: track-reviewer · the brief gave no command for the breaks; on the whole module the C18.4 break reports C18.11's message last, since `break.py` reports a run's last assertion; each break runs on its own test (fixed in #351).
- **Defect** D18.27 — found: track-reviewer · at: Track D brief · cause: process · made: Day 18 · catchable: track-reviewer · the brief did not say which file each test reads first, so most tests would have been red on a missing copy instead of the spec's "day-18.md does not exist" (fixed in the brief).
- **Defect** D18.28 — found: track-reviewer · at: Track D brief · cause: process · made: Day 18 · catchable: track-reviewer · the brief's Cost lines contradicted Day 14's shape: `_reviewer`'s line carries its own prefix (fixed in the brief).
- **Defect** D18.29 — found: track-reviewer · at: Track D brief · cause: process · made: Day 18 · catchable: track-reviewer · the brief's reviewer line could not match `COMMENT`'s `comment <URL>` (fixed in the brief).
- **Defect** D18.30 — found: review · at: Track D diff · cause: implementation · made: Day 18 · catchable: track-reviewer · the implementer wrote that bearing #155's closing before the run was not recorded; `gh issue view 155` gives 2026-12-08T15:06:57Z, before the first start, and the record says so (fixed in #351).
- **Defect** D18.31 — found: track-reviewer · at: Track D diff · cause: process · made: Day 18 · catchable: self · the PR body showed one seen-red run for three Red todays (`--expect` matches anywhere in the output); one run per Red today now, and `test_every_phase_named`'s red on `day-18.md` is recorded as a departure (fixed in #351).
- **Defect** D18.32 — found: track-reviewer · at: Track D diff · cause: process · made: Day 18 · catchable: self · the PR body claimed no assertion message holds a path; `_text`'s does, by the spec's Red today wording; the exception is stated (fixed in #351).
- **Defect** D18.33 — found: track-reviewer · at: Track D diff · cause: implementation · made: Day 18 · catchable: track-reviewer · nothing checked that the record says why Phase 15 does not count; a `- why it does not count:` line and its check were added, seen failing with the line changed (fixed in #351).
- **Defect** D18.34 — found: track-reviewer · at: Track D diff · cause: implementation · made: Day 18 · catchable: track-reviewer · the check that the hook log lacks the audit's refusal passed only through the paragraph's wrapping; the record gives it its own `- not in the hook log:` line and the test reads that line, seen failing with it changed (fixed in #351).
- **Defect** D18.35 — found: track-reviewer · at: Track D diff · cause: implementation · made: Day 18 · catchable: track-reviewer · `after the halt` matched by `startswith`, so `line 4` would accept `line 40`; matched exactly now, seen failing on `line 40` (fixed in #351).
- **Defect** D18.36 — found: CI · at: Track D PR · cause: process · made: Day 18 · catchable: self · the breaks were first recorded with this machine's Python path as their command, so CI's Linux replay could not start them; re-recorded with `python` (fixed in #351, cd01de3). `pre-push.py` leaves the replay to CI off Linux.
- **Defect** D18.37 — found: track-reviewer · at: Track A brief · cause: process · made: Day 18 · catchable: track-reviewer · the brief's tests used `assertEqual` on the rows, whose failure line unittest shortens to `[N chars]`, which `seen-red.py` and `break.py` refuse; `assertTrue` with a short fixed message instead (fixed in the brief).
- **Defect** D18.38 — found: track-reviewer · at: Track A brief · cause: process · made: Day 18 · catchable: track-reviewer · the brief's `--expect` text sat inside the expected rows too, so it matched any red (fixed in the brief).
- **Defect** D18.39 — found: track-reviewer · at: Track A diff · cause: spec · made: Day 18 · catchable: auditor · C18.3's Red today names the audit row's text, which the test's fixed message does not print, so `seen-red.py --expect` could not see that reason; it was seen by printing `status._steps` on `main` (rows began `  2026-11-08T11:00:00Z Day 06: read the spec …`, no label) and recorded as a departure in #349.
- **Defect** D18.40 — found: self · at: Track A diff · cause: process · made: Day 18 · catchable: self · I ran C18.3's break before the track-reviewer's read of the diff, the reverse of `CLAUDE.md`'s order; its read changed no code, so the recorded break (blob `5348bde`) stands and was not rerun.
- **Departure** (#349) — the implementer added a length check (`len(lines) == 4`) before indexing in `test_audit_with_no_end`, not in the brief; it passes on `main`, so the red still comes from the label.
- **Departure** (#351) — `test_every_phase_named`, C18.5's second test, is red on `main` because `docs/trial/day-18.md` does not exist (it reads the record first), not on the spec's `chain-18.md`, which is the Red today of C18.5's first test. Its seen red line under C18.5 says so.
- **Known limit** (#349) — each `StatusAuditRowTest` message names the label, but it prints for any difference in the compared rows (outcome, cost, session, or the step's row), so a later failure may name the wrong cause; the rows are still compared exactly.
- **Known limit** (#351) — `TrialEighteenTest` rebuilds the `level 3:` line from `status.level_3_run` and `status.LEVEL_3_RUN` in `_report`'s wording (no function builds it); if `_report`'s wording changes, the test does not see it. The facts quoted from GitHub and bearing (comment URLs, evidence runs, bearing commits, the token-usage line, the `dashboard-data` rows) were gathered once by hand; the test checks their shape, not their values. No `status` output was saved during the run, so whether its `in progress:` line showed the running audit is not known (C18.12).
- **Hand-off** H18.1 → the plan-change PR after step 6 (the maintainer's): `plan.md`'s level 3 Day (N43, "every phase the driver started") and P53's chain on a real run were not reached (Departure, 2026-12-08); the plan says what replaces them, or names the Day that runs level 3 again.
- **Hand-off** H18.2 → the plan-change PR after step 6: a project's spec PR merged on a `day-NN/spec-*` branch before the run counts that Day's spec step done, so a phase whose next Day's spec has merged ends with no step left to carry its end, and no audit runs (C01.3, `steps.phase_end`; D18.20). Either the set-up never pre-merges a spec across a phase end, or the driver parks a phase's end at the new phase's first step of any kind, which changes C01.3.
- **Hand-off** H18.3 → the Day that next runs level 3: the paths C18.12's Unverified names as "not run in the trial" (H17.4's list) are still untested on a real run.
- **Hand-off** H18.4 → the maintainer: the trial ran with `"waived_checks": ["A track's breaks replay"]` in `driver.json`, since bearing has no such workflow (the narrow-gate case); bearing takes the kit's replay workflow, or the waiver stays named in each record.
