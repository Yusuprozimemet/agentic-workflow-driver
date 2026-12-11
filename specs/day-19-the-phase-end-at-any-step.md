# Day 19 — A phase's end at any step

**Phase:** 4 · **Depends on:** Day 18 · **Expected PRs:** 3 (the spec change, Track A, the close)

## Goal
The driver parks a phase's end, and runs its plan-auditor first, at the new phase's first step
of any kind: a track's step or the close of that phase's first Day as much as its spec step, so
a spec merged ahead on its own `day-NN/spec-*` branch no longer skips the park and the audit
(H18.2; `plan.md`, "When the driver parks" and "Course correction after Phase 3"; N46).

## Why
In the Day 18 trial the specs of bearing's Days 25 and 26 had merged ahead on their own
branches (#161, #162), so the next step at each of those phases' starts was a track. Today only
a spec step carries a phase's end (`driver/steps.py:87-90`: `phase_end` returns None for any
step with a track or a prefix not ending `/spec`), so the ends of Phases 16 and 17 parked nothing
and ran no audit, and those Days' closes filed the missing audits as escapes (D25.1, D26.1). At
level 2 that is a merge run across a phase boundary with no park.

## In scope
- **`phase_end` drops its spec-only test (Track A).** In `driver/steps.py`, the guard
  `if step.kind != "step" or step.track is not None or not step.prefix.endswith("/spec"):`
  becomes `if step.kind != "step":`, and the docstring says a phase's end is carried by every
  step of the new phase's first Day. The rest of the function is unchanged: the first Day of
  `order` carries no end, a Day in the same phase as the Day before it in `order` carries none,
  and a Day whose phase, or the phase of the Day before it, is missing parks
  "Day NN or the day before it names no phase".
- **One answer for every step of that Day.** The park's reason names the phases and the Day,
  not the step: "the end of Phase 0: Day 03 starts Phase 1" for the spec step, Track A, Track B
  and the close alike. So one closed `parked` issue of that title, or one level 3 `chain` record
  of that line, answers the end for every step of the Day (`driver/decide.py:58-61`;
  `driver/once.py:584-589`; `driver/runlog.py:101-113`), and the audit runs once
  (`driver/once.py:476-487` and `driver/audit.py:25` key on the line, not on the step).
  `decide.py`, `once.py`, `audit.py`, `loop.py` and `runlog.py` do not change.
- **What else this makes true (said here, not hidden).** A track's step or a close of a Day
  that names no phase, or whose Day before it in `order` names none, or that is not in `order`,
  now parks "Day NN or the day before it names no phase", where today it starts. The kit's JSON
  gives every Day with a spec a phase and a place in `order`, so on a project the kit built this
  park comes only from a Day with no spec, whose step is "write its day spec" and parks anyway
  (C19.2). One test leaned on the old reading: `driver/tests/test_encoding.py`'s
  `test_drift_output_not_utf8` (C04.1, `specs/day-04-one-step.md:190-197`) dry-runs "Day 02 Track B: C02.4–C02.6" on a drift whose
  `order` is `[1]` (`driver/tests/test_dry_run.py:48-54`'s `drift_of`), and with the change it
  prints "park: Day 02 or the day before it names no phase" and exits 1. Decided by the
  maintainer on 2026-12-10: Track A gives the drift of `not_utf8_project()`
  (`test_encoding.py:43-46`) `order` `[1, 2]` and Day 2 in Phase 0, overridden inside
  `test_encoding.py`, since `drift_of` sits in the frozen `test_dry_run.py` (C19.6). It feeds
  both of C04.1's tests, `test_drift_output_not_utf8` and `test_preflight_output_not_utf8`, and
  C04.1's behaviour is unchanged. The whole of `driver/tests/` run
  with the guard dropped in a scratch tree on `ff390e2` failed in these two files only (Ran 524
  tests; `test_steps.py`'s subtest below and this test).
- **The tests (Track A).** `driver/tests/test_steps.py`'s subtest in
  `PhaseEndTest.test_same_phase_first_day_and_later_steps_do_not` (lines 126-130) asserts the
  old rule, that a track and a close of Phase 1's first Day give None: Track A deletes those five
  lines and nothing else in the file. The new tests go in a new file,
  `driver/tests/test_phase_end_any_step.py`, since `test_decide.py`, `test_once_parks.py` and
  `test_phase_audit.py`'s neighbours are frozen (C19.5, C19.6) or hold other Days' criteria.
- **The freezes, lifted for three files only.** C17.15 and C18.1 freeze `driver/steps.py`, and
  C18.1 freezes `driver/tests/test_steps.py` and `driver/tests/test_encoding.py`. C19.5 and C19.6
  replace them, freezing everything they freeze but those three files, since `7cf5924` as
  before. They are proved and ticked in this
  spec-change PR, so the freeze on the rest holds while Track A runs
  (`tooling/gates/invariants.py` reads a ticked hold only).

## Out of scope
- **A phase whose whole first Day merged with the driver off** (its spec, tracks and close, all
  by hand). The driver sees only the step after it, the second Day's, whose Day before it in
  `order` is in the same phase, so no end parks and no audit runs. Telling it apart would need
  the driver to remember the last phase it saw, which it does not keep (`plan.md`, "Recovery":
  no state but the run log). The maintainer's: a set-up that merges a new phase's first Day by
  hand runs the plan-auditor by hand (H19.1).
- **"Write its day spec" carries no end** (struck from N46 at the Phase 4 audit, #355). The
  kit's JSON names no phase for a Day with no spec, so that step parks for its spec anyway
  ("Day NN has no spec: writing it is the maintainer's", `driver/steps.py:37-43`); once the spec
  merges, the next step carries the end. C19.2 holds that it gives None.
- **"Track X was announced in #n and has no branch"** is a park of its own before the phase's
  end is read (`driver/decide.py:56-57`); it carries no end. Once the maintainer answers it, the
  step after it does. A stopping point, "Every day is done." and a wait carry none either (C19.2).
- **The host's git and the path check** — Day 20 (N47, N48).
- **A real run.** The driver starts no session on the trial's project before Day 20 has closed
  (N52); this Day is proved on the fakes.

## Tracks

| Track | Owner | Work |
|---|---|---|
| A | implementer | `driver/steps.py`'s guard, the five lines of `test_steps.py`, `test_encoding.py`'s drift, `driver/tests/test_phase_end_any_step.py`: C19.1 to C19.4 |

C19.5, C19.6 and C19.7 hold today's code and are proved and ticked in this spec-change PR, their
breaks recorded in `specs/breaks/day-19.json` with `break.py --record` (D15.33). C19.2 holds
today's code too, but its test is new: Track A writes it, sees it green on `main`, and breaks it.
Every `new` criterion names its break, and Track A records it with `break.py --record`. The new tests
compare through one `assertEqual` on a tuple or dict of fixed values, so a break's report holds
no uuid, temporary path or long body.

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [x] C19.1 **new** — `steps.phase_end` gives a phase's end at every step of the new phase's
      first Day. With `order` 1, 2, 3 and Days 1, 2, 3 in Phases 0, 0, 1, each of
      `Day 03: read the spec against the code, then the spec-change PR`, `Day 03 Track B: x`,
      `Day 03 Track A1: x` and `Day 03: the closing PR` gives "the end of Phase 0: Day 03 starts
      Phase 1". With `order` 1, 3, 2 and Days 1, 2, 3 in Phases 0, 1, 1, Day 3's track and close
      give it and Day 2's give None. With Days 1, 2, 3 in Phases 0, 1, 1 and `order` 1, 2, 3,
      Day 3's spec step, track and close give None; Day 1's track and close give None (the first
      Day of `order`). When Day 3, or the Day before it in `order`, has no phase (None, or no
      `phase` key), or Day 3 is not in `order`, its track and its close give "Day 03 or the day
      before it names no phase". Phase 0 is a phase: 0 is not missing.
      Red today: `python -m unittest driver.tests.test_phase_end_any_step.PhaseEndAnyStepTest.test_every_step_of_the_first_day`
      fails, `AssertionError`: the track's and the close's ends are None.
      Test: `PhaseEndAnyStepTest.test_every_step_of_the_first_day`,
      `PhaseEndAnyStepTest.test_no_phase_parks_any_step` (with Days 1, 2, 3 all in Phase 0, its
      other half: Day 3's track and close give None). The halves of C01.3 that stay as they
      are, on the spec step, are C19.7's.
      Replaces: C01.3 — was: only a Day's spec step gives a phase's end; "a track's step or the
      close of a phase's first day give no phase's end". C19.7 holds the rest of C01.3.
      Its break, in Track A: in `driver/steps.py`, find `    if step.kind != "step":` and replace
      it with `    if step.kind != "step" or step.track is not None:` → the track's end is None.
      Plan: N46 "A phase's end is carried by the new phase's first step of any kind: a track or a close as much as its spec step"; P33 "The driver parks when the next step is a stopping point, the end of a phase"; P59 "each day's `phase`, since the sentence never names a phase's end"
      Evidence: `PhaseEndAnyStepTest.test_every_step_of_the_first_day` and `PhaseEndAnyStepTest.test_no_phase_parks_any_step` pass on `main` at `a0ee0fb` (#358); seen red at Track A's start with the spec's reason.
      broken: a track's step carries no phase's end again (C19.1) → AssertionError: 'E..E .E.. .....' != 'EEEE EE.. .....'
- [x] C19.2 **hold** — The steps that park, or wait, for a reason of their own carry no phase's
      end: with `order` 1, 2, 3 and Days 1, 2, 3 in Phases 0, 0, 1, `steps.phase_end` gives None
      for `Day 03: write its day spec (plan.md lists it, specs/ has none)`,
      `Day 03 is done: stop and evaluate before going on (plan.md)`, `Every day is done.`,
      `Day 03 Track B: announced in #7, no branch names it` and `Waiting on #4 (day-03/track-a-x)`.
      True today: `phase_end` returns None for any step whose kind is not `"step"`
      (`driver/steps.py:90`); Track A keeps that test. Its test is new, in Track A's new file,
      so it is seen green on `main` before the change (`seen-red.py` would report it green: a
      hold, not a `new`) and broken in Track A.
      Test: `PhaseEndAnyStepTest.test_parks_and_waits_carry_none`.
      Its break, in Track A: in `driver/steps.py`, find `    if step.kind != "step":` and
      replace it with `    if step.kind == "wait" or step.day is None:` → "write its day spec"
      and the stopping point give the phase's end.
      Plan: N46 "A phase's end is carried by the new phase's first step of any kind"
      Evidence: `PhaseEndAnyStepTest.test_parks_and_waits_carry_none` passes on `main` at `a0ee0fb` (#358), and passed on `main` before Track A's change (a hold).
      broken: the stopping point and write-its-spec carry a phase's end (C19.2) → AssertionError: 'pE pE p. pE w.' != 'p. p. p. p. w.'
- [x] C19.3 **new** — `decide()` reads a track's or a close's phase end as it reads a spec
      step's. With the drift of C19.1 (`order` 1, 2, 3; Phases 0, 0, 1), a clean project on
      `main` equal to `origin/main` and no open pull request, for each of `Day 03 Track B: x` and
      `Day 03: the closing PR`: with no `answered`, the line is
      "park: the end of Phase 0: Day 03 starts Phase 1"; with `answered` holding that line, it is
      "start: " and the sentence; with that answer and a branch of the step on the remote
      (`day-03/track-b-x`, `day-03/close-the-day`), "park: a branch of this step exists: " and
      the branch; with `answered` holding "park: the end of Phase 1: Day 04 starts Phase 2"
      only, the phase's park.
      Red today: `python -m unittest driver.tests.test_phase_end_any_step.PhaseEndAnyStepTest.test_decide_reads_any_step`
      fails, `AssertionError`: the unanswered track gives "start: Day 03 Track B: x".
      Test: `PhaseEndAnyStepTest.test_decide_reads_any_step`.
      Its break, in Track A: in `driver/decide.py`, find
      `    if reason and f"park: {reason}" not in answered:` and replace it with
      `    if reason:` → the answered track parks.
      Plan: N46 "so a spec merged ahead on its own branch does not skip the park and the audit"
      Evidence: `PhaseEndAnyStepTest.test_decide_reads_any_step` passes on `main` at `a0ee0fb` (#358); seen red at Track A's start with the spec's reason.
      broken: decide parks an answered phase end (C19.3) → AssertionError: 'eeee eeee' != 'esbe esbe'
- [x] C19.4 **new** — `run-steps.py --once` at a phase's end on a track's step runs the audit
      once, then parks; answered, it starts the track. The project is `phase_drift()`
      (`driver/tests/test_once_parks.py:49`) with its next step `Day 03 Track A: x`, the
      plan-auditor's brief committed and pushed, and a fake `claude` replying
      `test_phase_audit.REPORT`:
      (a) one `claude` session, `--agent plan-auditor`, its stdin
      `test_phase_audit.PROMPT` ("At the end of Phase 0, before Day 03 starts Phase 1: ..."),
      stdout's last line "park: the end of Phase 0: Day 03 starts Phase 1", exit 1, and one
      `parked` issue of that title;
      (b) the same project with the fake `gh` giving a closed `parked` issue of that title: one
      `claude` session, with no `--agent`, its stdin not the audit's prompt, and no `start` line of
      `"prefix": "audit"` in the run log;
      (c) the same project with no such issue and a run log holding one `chain` record,
      `"line": "chain: the end of Phase 0: Day 03 starts Phase 1"`: as (b).
      Red today: `python -m unittest driver.tests.test_phase_end_any_step.PhaseEndAnyStepOnceTest.test_track_step_audits_then_parks`
      fails, `AssertionError`: in (a) the one session is the track's (no `--agent`), and no park.
      Test: `PhaseEndAnyStepOnceTest.test_track_step_audits_then_parks`.
      Its break, in Track A: in `driver/once.py`, find
      `        answered = answered | runlog.chained(args.state)` and replace it with
      `        answered = answered` → in (c) the session is the audit's and the run parks.
      Plan: N46 "so a spec merged ahead on its own branch does not skip the park and the audit"; P25 "At the end of a phase the plan-auditor runs on both phases by itself, and the driver parks with the report until level 3"
      Evidence: `PhaseEndAnyStepOnceTest.test_track_step_audits_then_parks` passes on `main` at `a0ee0fb` (#358); seen red at Track A's start with the spec's reason.
      broken: --once ignores the chain record at a track's step (C19.4) → AssertionError: Tuples differ: ((1, True, True, True, 1, 1), (1, False, False, 0), (1, True, True, 1)) != ((1, True, True, True, 1, 1), (1, False, False, 0), (1, False, False, 0))
- [x] C19.5 **hold** — These files stay unchanged since `7cf5924`: `driver/__init__.py`,
      `driver/box.py`, `driver/decide.py`, `driver/github.py`, `driver/home.py`,
      `driver/issues.py`, `driver/livecheck.py`, `driver/lock.py`, `driver/preflight.py`,
      `driver/review.py`, `driver/settings.py`, `driver/stream.py`, `driver/tree.py`,
      `driver/hooks`, `driver/docker`, `driver/tests/test_once.py`,
      `driver/tests/test_box_session.py`, `driver/tests/test_status.py`,
      `driver/tests/test_status_trial.py`, `driver/tests/test_trial_record.py`,
      `driver/tests/test_trial_ten.py`, `docs/trial/day-08.md`, `docs/trial/day-10.md` and
      `docs/trial/run.jsonl`. `tooling/test_token_usage.py` keeps the lines it has at `7cf5924`,
      all but its `HERE = ` line, wherever it lives, `tooling/` or `tooling/tests/`.
      Test: Verify's first `git diff` and its `HERE = ` line.
      Replaces: C17.15 — was: the same files and `driver/steps.py`, unchanged since `7cf5924`.
      Its break, in this spec-change PR: in `driver/__init__.py`, find `decides its next step`
      and replace it with `decides its step` → the diff prints the changed line.
      Plan: none — a freeze keeps other Days' criteria in force; it serves no commitment of its own
      Evidence: Verify's first `git -c core.safecrlf=false diff --exit-code 7cf5924` line prints nothing, and its `HERE = ` line exits 0, on `main` at `ff390e2` (proved in this spec-change PR).
      broken: a driver file outside the edited ones (C19.5) → +"""The driver: reads a project's state and decides its step (plan.md)."""
- [x] C19.6 **hold** — The forty-two files of C18.1 but `driver/steps.py`,
      `driver/tests/test_steps.py` and `driver/tests/test_encoding.py` stay unchanged since
      `7cf5924`: `driver/decide.py`, `driver/home.py` and the thirty-seven test files under
      `driver/tests/` that Verify's second line names. Verify's second `git diff` prints nothing.
      Test: Verify's second `git diff`.
      Replaces: C18.1 — was: the forty-two files C13.15 froze, `driver/steps.py`,
      `driver/tests/test_steps.py` and `driver/tests/test_encoding.py` among them, unchanged since
      `7cf5924`.
      Its break, in this spec-change PR: in `driver/tests/test_on.py`, find
      `f"Next step: {DASHED}", f"Next step: {SECOND}"]),` and replace it with the same text and
      `#` → the diff prints the changed line.
      Plan: none — a freeze keeps other Days' criteria in force; it serves no commitment of its own
      Evidence: Verify's second `git -c core.safecrlf=false diff --exit-code 7cf5924` line prints nothing on `main` at `ff390e2` (proved in this spec-change PR).
      broken: a byte added to driver/tests/test_on.py (C19.6) → )
- [x] C19.7 **hold** — The spec step's phase end, and the cases C01.3 held, are unchanged: the
      spec step of the new phase's first Day gives "the end of Phase 0: Day 03 starts Phase 1"
      in `order` 1, 2, 3 and 1, 3, 2; a Day in the same phase as the Day before it, and the first
      Day of `order`, give None; a missing phase gives "Day 03 or the day before it names no
      phase"; Phase 0 is a phase, not a missing one.
      Test: `PhaseEndTest.test_first_step_of_a_new_phase_parks`,
      `PhaseEndTest.test_same_phase_first_day_and_later_steps_do_not`,
      `PhaseEndTest.test_missing_phase_parks` (Track A deletes the subtest at
      `driver/tests/test_steps.py:126-130` and nothing else in them).
      Its break, in this spec-change PR: in `driver/steps.py`, find
      `if phase is None or before_phase is None:` and replace it with
      `if not phase or not before_phase:` → the Phase 0 case parks "names no phase" (Day 1's
      break of C01.3, at its new path).
      Plan: P33 "The driver parks when the next step is a stopping point, the end of a phase"; P59 "each day's `phase`, since the sentence never names a phase's end"
      Evidence: `python -m unittest` of the three `PhaseEndTest` tests passes on `main` at `ff390e2`, Ran 3 tests, OK (proved in this spec-change PR).
      broken: phase_end treats Phase 0 as missing (C19.7) → AssertionError: 'Day 03 or the day before it names no phase' is not None

## Verify
```bash
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/__init__.py driver/box.py driver/decide.py driver/github.py driver/home.py driver/issues.py driver/livecheck.py driver/lock.py driver/preflight.py driver/review.py driver/settings.py driver/stream.py driver/tree.py driver/hooks driver/docker driver/tests/test_once.py driver/tests/test_box_session.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_trial_record.py driver/tests/test_trial_ten.py docs/trial/day-08.md docs/trial/day-10.md docs/trial/run.jsonl
python -c "import subprocess,sys,os; p=[f for f in ('tooling/test_token_usage.py','tooling/tests/test_token_usage.py') if os.path.exists(f)]; k=lambda s:[l.rstrip('\r') for l in s.splitlines() if not l.startswith('HERE = ')]; old=subprocess.check_output(['git','show','7cf5924:tooling/test_token_usage.py'],text=True,encoding='utf-8'); sys.exit(0 if len(p)==1 and k(old)==k(open(p[0],encoding='utf-8').read()) else 1)"
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/tests/test_once_outcome.py driver/tests/test_once_run.py driver/tests/test_runlog.py driver/tests/test_runlog_end.py driver/tests/test_once_halt.py driver/tests/test_halt_race.py driver/tests/test_once_stop.py driver/tests/test_session_bound.py driver/tests/test_box_command.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_level_2_sentence.py driver/tests/test_on.py driver/tests/test_contract.py driver/tests/test_decide.py driver/tests/test_dry_run.py driver/tests/test_tree.py driver/tests/test_config.py driver/tests/test_halt.py driver/tests/test_halt_report.py driver/tests/test_home.py driver/tests/test_hooks.py driver/tests/test_off.py driver/tests/test_once_park_issues.py driver/tests/test_once_parks.py driver/tests/test_preflight.py driver/tests/test_recovery_table.py driver/tests/test_lock_takeover.py driver/decide.py driver/home.py driver/tests/test_failures.py driver/tests/test_runlog_fix.py driver/tests/test_wait.py driver/tests/test_kit_copy.py driver/tests/test_lock.py driver/tests/test_live_cli.py driver/tests/test_live_once.py driver/tests/test_usage_limit.py driver/tests/test_issues.py
python -m unittest driver.tests.test_steps driver.tests.test_phase_end_any_step driver.tests.test_encoding
```

## Notes
- The level 3 chain at a track's step is read, not run: `driver/loop.py:646-659` writes the
  `chain` record from the park's line and lets the next `ready()` read it as the answer, as at a
  spec step; C19.4 (c) runs the reading half (`runlog.chained` in `once.ready`), and
  `PhaseChainTest` (C17.11) the writing half on a spec step. My choice, not asked: a chain
  driven end to end from a track's step would need `test_phase_chain.py`'s whole fixture for one
  more sentence.
- **Assumed** — the kit's `spec-drift.py --out` builds `days` from spec files only, and takes a
  Day's `phase` from its spec's `**Phase:** N` line, else None: a Day with no spec is absent from
  `days`, so `phases.get` gives None (read by the spec-auditor in bearing's
  `scripts/spec-drift.py:1034-1055` at `c29e381`, not run). So "every Day with a spec has a
  phase" holds only where each spec carries its `**Phase:**` line, as the kit's template does.
- `on`'s audit at a track's step is read, not run: `driver/loop.py:636` keys on the park's
  line, as `--once` does (`driver/once.py:476`); C19.4 runs `--once` only, and C17.4's
  `PhaseAuditTest.test_audit_session_starts` runs `on` on a spec step.
- **Departure** — no Track 0. C19.2's test is new and holds before and after the change, which
  CLAUDE.md puts in a Track 0 that lands first. It is one pure function's test in the file
  Track A creates; Track A runs it on `main` before the change (green, a hold) and records its
  break on its own code. A pull request for that one test was judged more than it is worth; my
  choice, not asked. C19.7's tests exist today and are proved in this spec-change PR.
- **Defect** D19.1 — found: auditor · at: audit · cause: spec · made: Day 19 · catchable: self ·
  C19.1 was `new` but named the three `PhaseEndTest` tests, green on `main`, which
  `track-red.py` would fail at Track A; they are now C19.7, a hold (fixed in this spec-change PR).
- **Defect** D19.2 — found: auditor · at: audit · cause: spec · made: Day 19 · catchable: self ·
  `test_drift_output_not_utf8` was called C04.2's test; it is C04.1's, and its drift feeds C04.1's
  other test too (fixed in this spec-change PR).
- **Defect** D19.3 — found: auditor · at: audit · cause: spec · made: Day 19 · catchable: self ·
  the Assumed line sent the check to bearing's `spec-drift.json`, which holds no Day without a
  spec; it now cites the kit's source (fixed in this spec-change PR).
- **Defect** D19.4 — found: track-reviewer · at: Track A brief · cause: process · made: Day 19 · catchable: track-reviewer · C19.4 (a)'s expected tuple compared the last stdout line itself, which on `main` holds a session uuid, against the brief's own rule of no uuid in a compared value; it now compares a bool (fixed in the brief before the implementer started).
- **Defect** D19.5 — found: track-reviewer · at: Track A diff · cause: process · made: Day 19 · catchable: track-reviewer · the brief's no-phase cases left out the Day before it with no `phase` key, which C19.1 names; the test now covers it (fixed in #358).
- **Defect** D19.6 — found: track-reviewer · at: Track A diff · cause: process · made: Day 19 · catchable: self · the PR body's draft explained the tests' one-letter codes but did not list them as a departure from the brief and the spec's "tuple or dict"; now under "Where to look" (fixed in #358).
- **Hand-off** H19.1 → the maintainer: a phase whose whole first Day merges with the driver off
  carries no end the driver can see (Out of scope); that set-up runs the plan-auditor by hand.
