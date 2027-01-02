# Lab notebook

## Results to date

### Day 01 — the dry run names the next action and starts nothing

Closed 2026-11-06 ([spec](../specs/day-01-dry-run.md)). Five PRs merged: the spec change (#1),
one tooling PR for hand-off H01.7 (#2), and Tracks A, B and C (#3, #4, #5).

- **Delivered:** `python run-steps.py --dry-run --project <path>` reads the kit's next-step
  sentence, the project's tree, branches and remote, and prints one action, `start`, `wait` or
  `park`, with exit codes 0, 0 and 1, or exits 2 when the project cannot be read. Its tests run
  it on a fixture project and record every command it runs: only reads, and nothing in the
  project changes.
- **Every `new` check was seen red.** All 7 criteria were `new`, and CI's "Track tests seen red"
  showed each of their 15 tests failing on the code before its track.
- **Breaks:** 6, across C01.3, C01.5, C01.6 and C01.7, although the spec expected none for an
  all-`new` day. Four of them replay. The close's rehearsals caught the other two (D01.17,
  D01.18). One report held a commit hash that changes on every run. The other held a Windows
  interpreter path that CI's Linux run cannot match, and the local rehearsal passed it. C01.1,
  C01.2 and C01.4 rest on seen-red alone.
- **Defects:** 18. The spec-auditor and plan-auditor found 14 in the spec before any code
  (D01.1–D01.14, all `cause: spec`). Of the other 4, Track A found a spec gap (D01.16), and the
  close's evidence rehearsals found two breaks whose reports could not be replayed (D01.17,
  D01.18). The fourth was a test of the kit's own tooling that read the wrong file (D01.15). It was made
  before any day (`made: none`), so it is an escape from the repository's start, not from a
  day. No escapes from Day 01.
- **Hand-offs:** 9 in all. H01.7 landed in #2. Of the 8 open, Day 2 takes H01.3 and H01.9,
  Day 4 takes H01.5, H01.6 and H01.8, Day 5 takes H01.1, Day 6 takes H01.2, and H01.4 goes to
  the maintainer.

### Day 02 — the preflight names every piece of the kit and the CLI the driver misses

Closed 2026-11-06 ([spec](../specs/day-02-preflight.md)). Three PRs merged: the spec change
(#7) and Tracks A and B (#8, #9).

- **Delivered:** `--dry-run` now prints one stderr line for each piece of the kit a project
  lacks, in the spec's order, and exits 2; an `origin` that `git ls-remote` cannot read is a
  refusal, not a missing `main`. `python run-steps.py preflight --project <path>` adds the
  CLI's checks: version 2.1.170 or newer and nine flags in `--help`, running only `--version`
  and `--help`. On the maintainer's CLI, 2.1.170, it printed "preflight: ok".
- **Every `new` check was seen red.** 5 of the 7 criteria were `new`; their 10 tests failed on
  the code before their track (3 in #8, 7 in #9).
- **Breaks:** 2, one for each `hold` criterion (C02.3, C02.7), both in the manifest. Day 01's
  lesson held: C02.3's check names one test, and its report holds no hash or path.
- **Defects:** 11. The spec-auditor found 6 before any code (D02.4–D02.9), and the session
  drafting the spec made one more (D02.1, a live `claude -p` for $0.11). Review found one test
  red for the wrong reason (D02.10). Three are escapes from Day 01: its closing PR left two
  promised edits undone (D02.2, D02.3, fixed in #7), and `run_drift` decodes
  `scripts/spec-drift.py`'s output as strict UTF-8, which an en dash in the Windows codepage
  breaks (D02.11, found by #9's live run, not fixed).
- **Hand-offs:** 4. H02.1 → Day 3, H02.2 → Day 4, H02.3 → Day 6, and H02.4, D02.11's fix, to
  the maintainer.

### Day 03 — the stop: config, lock, halt, clear and the hooks a session cannot pass

Closed 2026-11-07 ([spec](../specs/day-03-the-stop.md)). Nine PRs merged: the plan change
(#11), three spec changes (#12, #17, #19) and Tracks A to E (#13, #14, #15, #16, #18).

- **Delivered:** `driver.json` names the project when `--project` is not given, and each problem
  with it is one line. `driver.lock` writes the driver's pid and start time, and refuses a second
  start. A lock whose process is gone, or whose pid started after the lock, counts as stale.
  Two hooks: `hooks/halt.py` refuses every tool call while the halt file exists, and
  `hooks/guard.py` refuses a merge, a push to `main` and any touch of the driver's folder.
  `driver.settings` writes both hooks into `<state>/settings.json`. `run-steps.py halt` kills the
  driver's process tree and sets the halt, and `clear` removes it unless the driver still runs.
  A live check (C03.8) showed on Claude Code 2.1.170 that the hooks run beside the project's
  own hooks, refuse while the halt is set, and hold on a resumed session.
- **Every `new` check was seen red.** 7 of the 9 criteria were `new`; their 28 tests failed on
  `main`'s code before their track (6 in #13, 7 in #14, 5 in #15, 10 in #16). C03.8 began as
  `new`, but Tracks C and D had already landed its behaviour, so CI's "Track tests seen red"
  failed #18 until #19 made it `hold` (D03.14).
- **Breaks:** 26 recorded, 14 of them in the manifest: 13 from the tracks, and one the close ran
  itself, because no track owned C03.9's diff break (D03.16). Eleven track breaks reported a pid, a
  lock time, this repository's path or a Windows temp path, which no replay can print again: the
  close's rehearsals, local and on CI's Linux, failed them, and they stay as sentences (D03.17), so
  Day 01's lesson did not hold. C03.8's break
  was run by hand on the maintainer's PC and cannot replay in CI.
- **Defects:** 17. The auditors found 11 before any code: four `plan.md` gaps found by the
  plan-auditor and fixed by #11 (D03.1–D03.4), and seven spec errors found by the spec-auditor
  (D03.6–D03.12). The session found 2 itself (D03.5, D03.13), Track E found 2 (D03.14, and
  D03.15: an 8.3 short temp path made Claude Code deny the write), the close found 1
  (D03.16), and its rehearsal 1 (D03.17). None is an escape from an earlier day.
- **Hand-offs:** 10. H03.1, H03.5, H03.6, H03.7, H03.9 and H03.10 → Day 4, H03.2 → Day 5,
  H03.4 → Day 6, H03.3 → Day 7, and H03.8 to the maintainer.

### Day 04 — one step: `--once` checks, writes the run log, starts one session and finds its pull request

Closed 2026-11-07 ([spec](../specs/day-04-one-step.md)). Eight PRs merged for the day: the spec
change (#21) and Tracks A to G (#22, #23, #24, #25, #26, #28, #29); #27, a `tooling/` branch,
merged between E and F.

- **Delivered:** `python run-steps.py --once` runs one step. It refuses, in order, on the halt
  file, a live lock, a change or move in the driver's own repository, a failed preflight (which
  now lists `--permission-mode`), a next step that parks or waits, an evidence run on `main` that
  has not passed, and a run-log `start` with no `end`. Then it writes the settings, a `start`
  line in `<state>/run.jsonl`, and starts one `claude -p` session in the project's real path, the
  prompt on stdin and the rules file beside it. From the session's JSON and the step's open PRs
  it prints one line (opened, parked, failed), writes the `end` line with the cost and the
  denials, and sets the halt if the session changed the driver's repository. The kit's output is
  read with bad bytes replaced, and the driver writes UTF-8 to a pipe. A halt during `--once`
  kills the session's tree, on a stand-in and, live on Claude Code 2.1.170, a real session.
- **Every `new` check was seen red.** 11 of the 14 criteria were `new`; their 32 tests failed on
  `main`'s code before their track (4 in #22, 9 in #23, 4 in #24, 5 in #25, 4 in #26, 6 in #28).
  C04.12 to C04.14 are `hold`.
- **Breaks:** 26 recorded: 25 by the tracks and C04.12's setpgid break, which no machine of the
  maintainer's could run (D04.14) and the close ran on Linux in Docker. Every entry was replayed
  twice there before the close, the way CI's replay compares them: 18 are in the manifest, two
  of them re-recorded because a later track changed the test (D04.11). Six cannot replay: four
  report a uuid or a sha again, as on Day 3 (D04.6, same as D03.17), and two bite on Windows
  only (D04.7, D04.9). C04.13's named break could never fail its test (D04.13); Track G's
  "/T" break, run by hand, replaced it.
- **Defects:** 15. The spec-auditor found 5 before any code (D04.1–D04.5). The tracks found 5:
  Track B 1 (D04.6), the breaks on purpose 2 (D04.8, D04.10), Track G 2 (D04.13, D04.14). The
  close found 5 (D04.7, D04.9, D04.11, D04.12, D04.15), four of them only by replaying the
  breaks on Linux. None is an escape from an earlier day.
- **Hand-offs:** 4. H04.1 → Day 5, H04.2 → Day 6, H04.3 and H04.4 → Day 7.

### Day 05 — parks: the `parked` issue, the run's issue, the phone's `STOP`, `off`, and a halt's report

Closed 2026-11-07 ([spec](../specs/day-05-parks.md)). Eleven PRs merged for the day: two spec
changes (#32, #40), a specs-map branch (#33) and Tracks A1 to F (#34, #35, #36, #37, #38, #39,
#41, #42).

- **Delivered:** the project's GitHub issues are now the driver's line to the maintainer. Every
  park `--once` prints opens a `parked` issue titled with its line, or waits while one is open;
  closing it is the "go on", and for a phase's end or a step failed twice (read from the run
  log) it is the answer that lets the step start. Each `--once` opens or reuses a "Driver run"
  issue, writes `<state>/run.json` around the session, and closes the issue with the outcome's
  line. An open `STOP` issue by the maintainer's account refuses at the start, and `--poll`
  reads it during a session: the halt file is written, the report posted, then the session's
  tree killed. `halt` from the PC reports the step, session, branch, last commit and
  uncommitted paths on the run's issue; `off` closes the run's issues.
- **Every `new` check was seen red.** 11 of the 12 criteria were `new`; their 47 tests failed on
  `main`'s code before their track (3 in #34, 8 in #35, 6 in #36, 7 in #37, 4 in #38, 7 in #39,
  8 in #41, 4 in #42). Three tests C05.8 first named could not be (D05.1): #40 dropped them.
  C05.12 is `hold`.
- **Breaks:** 15 recorded by the tracks, every one replayed twice on Linux in Docker before the
  close. 14 matched and are in the manifest. One bites on Windows only and held a duration
  (D05.10, same as D04.7). Day 4's lesson held: five breaks whose reports would not have replayed
  (an error, a set, a pid) were caught and redone in their own tracks (D05.4, D05.7–D05.9).
  The Docker run itself first failed the STOP test with no break: nothing reaped the killed
  processes (D05.11).
- **Defects:** 12. CI's "Track tests seen red" found 2 (D05.1, D05.3), the tracks' breaks on
  purpose 5 (D05.4, D05.5, D05.7–D05.9), review 1 (D05.6), Track D 1 (D05.2), the close 3
  (D05.10–D05.12). Two are `made: none` (D05.5, Git Bash; D05.11, Docker). None is an escape
  from an earlier day. Two `gh` behaviours the spec said would be checked before #35 merged
  still are not (D05.12).
- **Hand-offs:** 5. Picked up H01.1, H03.2 and H04.1. H05.1 → Day 6, H05.2 and H05.4 → Day 7,
  H05.3 → Day 8, H05.5 to the maintainer.

### Day 06 — the loop: `on`, the checks waited on, a fix resumed twice at most, the merge waited for, `main` pulled

Closed 2026-11-08 ([spec](../specs/day-06-the-loop.md)). Eleven PRs merged for the day: two spec
changes (#61, #71) and Tracks A to H (#62, #64, #66, #67, #70, #72, #73, #74, #75; F is split).

- **Delivered:** `on` runs the day loop across steps under one lock and one run's issue: the tree
  brought to `main`, required checks waited on, a red PR resumed twice at most, the path check, the
  merge and evidence waited for. `STOP`, the halt file and a closed run's issue are read during
  every wait. `live-check` records passed versions, and `--session-minutes` bounds a session.
- **Every `new` check was seen red.** 12 of the 13 criteria were `new`, each failing on `main`'s
  code before its track. #62's first push had one test that passed there, and CI's "Track tests
  seen red" failed it (D06.6). C06.12 is `hold`.
- **Breaks:** 75 recorded by the tracks; the close's first Linux replay matched 66. Five reports held
  Windows-only text and now record CI's, two finds were made unique, two reports held a random
  name and stay sentences. The manifest holds 73.
- **Defects:** 29. The evidence replay found 7 (D06.23–D06.29), the tracks 7, the main session
  or implementer 6, breaks on purpose 3, the close 2, the dashboard 2, seen red 1, and the
  auditors 1. Two are escapes (D06.1 from Day 04, D06.3 from Day 05), two `made: none` (D06.2, D06.4).
- **Not proven against the real `gh`:** from its source, not a run, `--required --json` exits 1
  with no required checks, so C06.4's park there is reached only by the fake (D06.13, H06.3).
- **Hand-offs:** 3. Picked up H01.2, H01.5, H02.3, H03.4, H04.2 and H05.1. H06.1 → Day 8, H06.2
  and H06.3 → Day 7 or Day 8.

### Day 07 — recovery: every start reads the table; `status` and the run log's report

Closed 2026-11-10 ([spec](../specs/day-07-recovery.md)). Ten PRs merged for the day: the spec
change (#79), Track 0 (#85) and Tracks A to H (#88, #89, #95, #100, #101, #104, #106, #107).

- **Delivered:** every start reads "Recovery"'s table in order. A live session is waited on, a
  stale lock is taken over by one start of several, a lost or torn log parks, a crash's session is
  answered by closing its park, and `halt` kills a session with no driver. Only the maintainer's
  own pull requests hold a step. A park's issue names the session, branch, commit and paths; the
  log counts parks and merges; `status` prints the run and its cost and writes nothing.
- **Every `new` check was seen red.** 17 of the 21 criteria were `new`, each failing on `main`'s
  code before its track; the four `hold` criteria landed in Track 0 and were broken there, but for
  two reads that did not exist yet (Tracks D and H). The suite is 301 tests, 233 before the day.
- **Breaks:** 91 recorded by the tracks. Replayed on Linux before the close, 59 matched. 23 report
  a pid, a time or a random session id and stay sentences (D07.34 to D07.38), a quarter of the
  day's breaks: C07.9 keeps none that replays. Three record Linux's report, three replay at their
  track's merge because later tracks changed the code, three near misses record "OK". The
  manifest holds 68.
- **Defects:** 41. The spec-auditor found 15 before any code, the evidence replay 7, breaks on
  purpose 6, the tracks 5, the main session or implementer 5, review 2, the close 1. None is an
  escape from an earlier day. Two tracks went over 400 lines at first and were trimmed (D07.17,
  D07.20); Track G merged at 579 with an `Oversized:` line (D07.33).
- **Not proven beyond the fake `gh` and one machine at a time:** the POSIX list of a session's
  descendants runs only on CI and `taskkill` only on Windows, and one failure of
  `tests/test_issues.py` was not kept (D07.27).
- **Hand-offs:** 3. Picked up H03.3, H04.3, H04.4, H05.2 and H05.4; H06.2 and H06.3 go to Day 8.
  H07.1 → the maintainer (C05.7's and C05.8's breaks no longer apply to `main`), H07.2 and H07.3
  → Day 8.

### Day 08 — the trial: one day of `bearing` at level 1, what parked, what was refused, what it cost

- **What it does now:** the driver ran `bearing`'s Day 13 with the maintainer only merging and answering
  parks, and that day closed with its evidence replay green (run 42932015269). The run log names the tools
  refused, every pull request waited on, and whether one changed before its merge; `status` prints the
  refusals by tool and the count Level 2 is entered on. The record is [`docs/trial/day-08.md`](trial/day-08.md).
- **The trial:** three pull requests merged unchanged (#90, #91, #96), two parks, one refusal (a hook's, from
  a subagent), and 3 of 15 toward Level 2. $2.78 by the sessions' own figures, $0.93 per merged pull request;
  $1.07 and 14.0 replies by list price, beside the baseline's $1.86 and 34.4. One small day of three pull
  requests, so a small sample, and the two dollar figures are not reconciled. From the phone, a `STOP` halted
  the driver in 30 s, and a closed park was followed by the next start in 105 s.
- **Not proven:** C08.15. The trial did not meet the usage limit, so Track F did not open (H08.1). C08.11 to
  C08.14 read the committed record, not the trial's repository.
- **Every `new` check was seen red.** 16 of the 17 criteria are ticked, 10 `new` and 6 `hold`. The suite is
  340 tests, 301 before the day.
- **Breaks:** 30 recorded, all in the manifest. The close's rehearsal refused one, recorded before Track C1
  changed its line, and it was re-run with the same report (D08.82). CI's Linux replay differed from Windows on
  another, whose report the spec now holds as Linux prints it (D08.83).
- **Defects:** 85. The spec-auditor found 66 before any code, in four rounds, breaks on purpose 4, the tracks
  7, self 4, review 1, the close 1, the evidence replay 2. Causes: spec 63, process 18, implementation 4.
  Two escapes, D08.76 from Day 04 and D08.81 from Day 05, both tests that fail on and off with the cause not
  found.
- **Hand-offs:** 5, all to the maintainer. Picked up H05.3, H06.2, H06.3, H07.2 and H07.3; H06.1 goes on as
  H08.1. Day 8 is a stopping point: nothing of Phase 2 is specified until the stop's plan-auditor has read the
  whole plan.

### Day 09 — Phase 1's leftovers: the usage limit waited out, refusals logged by the hooks, the halt race, the level 2 sentence tied

- **What it does now:** a session stopped by the usage limit is waited out and resumed once, and parks if the
  limit stops it again or resets more than `--limit-hours` away; the halt file is read during the wait. The
  driver's own hooks write each refusal to `<state>/refusals/hooks.jsonl`, and `status` and
  `scripts/driver-runs.py` count the ones a killed session never reported. A halt that lands after the session
  ended writes no `end` line and opens no park. A test ties `driver/loop.py`'s park sentence to the level 2
  count.
- **Not run for real:** the usage limit. Its shape comes from five interactive transcripts; no headless session
  has met it, and the fakes stand in for the resume (H09.2, Day 13). The hooks' log was checked headless once
  on 2.1.322: the hook's `session_id` is the driver's `--session-id`, and its refusal reaches
  `permission_denials` (#142).
- **Every `new` check was seen red.** 14 of 14 criteria are ticked, 11 `new` and 3 `hold`. The suite is
  358 tests, 341 before the day.
- **Breaks:** 23 recorded, all in the manifest, each copied from its track PR's `manifest:` line.
- **Flaky tests (D08.76, D08.81):** `test_once_halt.py` and `test_once_stop.py` each passed 10 runs of 10 at
  the close. `test_once_stop.py`'s cause is still not found.
- **Defects:** 32. The auditors found 19 before any code, which the spec-change PR fixed but did not write down;
  the close wrote them (D09.21). The spec-change PR 1, breaks on purpose 4, the tracks 3, seen red 1, self 1,
  review 1, the close 1. Causes: spec 21, implementation 5, process 4, environment 2. No escapes.
- **Hand-offs:** 3: H09.1 to Day 10 (the refusals folder writable by the second account), H09.2 to Day 13 (a
  headless usage limit recorded), H09.3 to the maintainer (a fix's resume meeting the limit, and `STOP` during
  the wait). Picked up H08.1 to H08.5.

### Day 10 — The session's container: the image, sessions started and killed in it, its reach checked before each session, the count from it, the bypass line

- **What it does now:** with `container_image` and `container_secrets` in its config, the driver runs each
  session as `docker run` of `docker/Dockerfile`'s image, with six `--mount`s and nothing else of the PC's:
  the project read-write, the driver's hooks and rules read-only, the state folder read-only but for the
  refusals and Claude Code's own folders. Before each session it checks Docker, the image, the secrets file
  and the image's Claude Code, then runs `hooks/probe.py` in the container and refuses to start if a folder
  it must not write is writable, or one it must write is not. `docker kill` ends a session past its bound,
  on STOP and on `halt`; Recovery waits on a container still running. `status` counts level 2 from
  container sessions only, so the Day 8 trial's 3 now count 0. `setup-check.py` says whether anyone may
  bypass `main`'s rules. Without the two keys nothing changes, and no Docker runs.
- **Run for real:** one step of bearing's Day 14, from the container, opened bearing #101, its head commit
  authored by the image's `GIT_NAME`, the PC's checkout left clean (`docs/trial/day-10.md`, #159).
- **Every `new` check was seen red.** 32 of 32 criteria are ticked, 23 `new` and 9 `hold`. Two `new`
  criteria were tagged wrong and changed to `hold` when "Track tests seen red" failed their tracks (#154,
  #156). The suite is 390 tests (6 skipped: the live tests without an image), 358 before the day.
- **Breaks:** 42 in the manifest, 41 copied from the PRs' `manifest:` lines and one made at the close:
  C10.29, a `hold`, had not been broken (D10.21). The live breaks of C10.7 and C10.14 are written as
  sentences: CI has no image.
- **Flaky test:** `UsageLimitTest.test_far_reset_parks` failed once each in five tracks' full runs
  (D10.18, an escape from Day 09); 50 of 50 under `--repeat 10` at the close.
- **Defects:** 26. The auditors 10, the dashboard 1, seen red 3, breaks on purpose 5, review 1, the tracks
  2, self 2, the close 1, the close's rehearsal 1. Causes: spec 15, implementation 6, process 4, environment 1. Escapes: 2 from
  Day 09 (D10.1, D10.18).
- **Hand-offs:** 2: H10.1 to Day 12 (`live-check` run in the image), H10.2 to Day 13 (the container's
  transcripts counted). Picked up H09.1 and D09.21's bypass line.

### Day 11 — Where am I, while a session runs: the stream, the events, the heartbeat, `status --watch`, the estimate, the comments

- **What it does now:** the driver runs `claude -p` with `--output-format stream-json --verbose` and reads
  the session's stdout line by line on a reader thread. Each event's time and kind go to
  `<state>/sessions/<session>.events.jsonl`, and the outcome is read from the last `result` event; a line that
  does not parse is counted, not fatal. At the start and at each poll the driver rewrites
  `<state>/heartbeat.json`. `status` prints a live session's running time, with an estimate when three or
  more earlier sessions of its kind ended (their median), its last event and how long ago, and its tokens
  so far; `status --watch` prints again at each poll until the session ends. On the run's issue, one comment
  per session is edited in place at each poll, and one more says so when no event has come for
  `stale_minutes` (10 by default): a stale session is reported, not killed. A failed comment changes nothing.
- **Run for real:** two tiny live sessions, no step: one on the PC before Track A (#170) and one in the image
  (#178). Each printed `system init`, a reply, a `rate_limit_event` and a `result` line; without `--verbose`
  the CLI refuses. Two `gh` writes were tried on a scratch issue before Track E1 (#174, closed).
- **Every `new` check was seen red.** 23 of 23 criteria are ticked, 15 `new` and 8 `hold`. One `new`
  criterion named a test Track E1 had already made pass; "Track tests seen red" failed Track E2 on it, and
  spec change #177 moved that case to a `hold`, C11.23 (D11.19). The suite is 413 tests (7 skipped: the live
  tests without an image or a CLI), 390 before the day.
- **Breaks:** 27 in the manifest. 24 are copied from the PRs' `manifest:` lines; #175's is left out, since
  #176 rewrote its find and recorded it again. Three were made at the close: Day 6's and Day 10's bound
  breaks, whose finds Track B rewrote without recording them again (D11.30). C11.21's live break is written
  `broken: none`, with why: CI has no image.
- **Flaky tests:** `UsageLimitTest.test_far_reset_parks` again (D11.29, an escape from Day 09) and Track E1's
  `PhoneTest.test_heartbeat_comment_edited_in_place` (D11.25), both under load: at the close, under
  `--repeat 10` (ten copies at once), each failed 8 of 10, where Day 10's close saw `test_far_reset_parks`
  pass 50 of 50. Track C's `HeartbeatTest.test_heartbeat_beats_through_a_quiet_tool` failed once in the
  close's full run (D11.32).
- **Defects:** 33. The auditors 18, seen red 1, breaks on purpose 3, self 4, the tracks 2, a later track's
  review 1, the close 3, the close's rehearsal 1. Causes: spec 21, implementation 5, process 6, environment 1.
  Escapes: 1 from Day 09
  (D11.29).
- **Hand-offs:** none made, none picked up: H10.1, H09.2 and H10.2 went to Days 13 and 14 by #168. Left to
  the maintainer: `plan.md`'s and P60's wording of the session's output (the spec's Notes), and D11.25.

### Day 12 — The reviewer: its brief, its read-only settings, the before-and-after comparison, its verdict on the PR, a blocker's fix

- **What it does now:** with `"review": true` in `driver.json`, once a step's pull request has green
  checks the driver starts a second `claude -p` session, never the step's: `--agents <state>/agents.json
  --agent reviewer`, the brief `rules/reviewer.md`, with its own settings, in which `hooks/readonly.py`
  refuses a git command that changes a repository and a `gh` command that is not a read. Before and after
  it, the driver reads HEAD, the refs, the stash's top and `git status`; any difference parks the run. The
  reviewer's `found:` lines and its `REVIEW: blocker` or `REVIEW: none` go in one comment on the pull
  request, and a `review` line in the run log. A blocker resumes the step's own session, within the two
  fixes a red check also spends; a blocker left after both parks, and so does a reply the driver cannot
  read. Without `review`, nothing changes. It runs in the image too, as `driver-<uuid>`.
- **Run for real:** a `--agents` file with `--agent probe` replied ORCHID on the PC's 2.1.322 before Track
  E1 (#214); `gh pr comment --body-file -` was tried on #208. Track F's live test ran on the PC and in the
  image (#220) and again at the close: the agent from a file replies ORCHID, a commit asked for is refused by
  the read-only hook and leaves HEAD as it was, and the image's run leaves `git status` clean. `review` is
  still not set in the driver's own `driver.json` (a maintainer action).
- **Every `new` check was seen red.** 23 of 23 criteria are ticked, 20 `new` and 3 `hold`. One `new`
  criterion's first half passed on `main`, where no reviewer runs at all; "Track tests seen red" failed
  Track E1 on it, and spec change #215 made that half C12.23, a `hold` (D12.25). The suite is 449 tests,
  413 at Day 11's close.
- **Breaks:** 26 in the manifest, all recorded by the tracks (`break.py --record`); `break-lines.py`
  finds the spec's 26 `broken:` lines agree with it. Five are earlier Days' breaks whose finds Track E0
  moved into `once.command` and `loop.fix`, recorded again under their names. C12.21's live break is
  `broken: none`, with why: it skips where it is replayed.
- **Flaky tests:** the three Day 11 left, again under load, none fixed: `test_far_reset_parks` (D12.34),
  `test_heartbeat_comment_edited_in_place` (D12.35, in three PRs and once in CI) and
  `test_heartbeat_beats_through_a_quiet_tool` (D12.36).
- **Defects:** 36. The auditor 24, seen red 1, breaks on purpose 3, self 2, the tracks 6. Causes: spec 25,
  implementation 6, process 4, environment 1. Escapes: 4, from Day 06 (D12.28), Day 09 (D12.34) and Day
  11 (D12.35, D12.36).
- **Hand-offs:** picked up H10.1 and passed it to Day 13 as H12.1; made H12.2 (Day 13: does the Level 2
  count end on the reviewer's park) and H12.3 (Day 14: the reviewer as its own kind in `status`).
- **While the Day was open,** five area PRs merged (#206, #210, #216, #217, #219); the last of them is
  the rule that such a PR opens only to unblock the Day's next step.

### Day 13 — The level 2 merge: the switch and its three conditions, the path check, the driver's own repository, `gh pr merge --match-head-commit`

- **What it does now:** with `"level": 2` in `driver.json` (any other value than 1 or 2 is refused), `on`
  starts only when `review` is on, the container keys are set, the run log counts 15 container merges in a
  row, and `main` requires a pull request and its checks with no bypass (`github.protection`, read once at
  the start from the classic protection and the rules). At each merge, after the path check (a pull request
  touching `plan.md`, a human-only file or saying `Oversized:` still parks), the driver reads the count again
  (below 15 the pull request waits for the maintainer, with a `level` line saying why), checks its own folder
  is clean and at the commit it started from (else it halts), and merges with `gh pr merge --merge
  --match-head-commit` on the head the reviewer saw with no blocker; a moved head, or no clean review,
  parks. A failed merge is read again from GitHub: merged after all goes on, else it parks. The run log's
  `merged` line says `"by": "driver"`. The count now ends on the reviewer's "still has a blocker … after two
  fixes" park. `--once` refuses the driver's own repository, by folder or by `origin` URL. The session
  rules gain one line: install the project as its CI does before running its tests. At level 1 nothing
  changes.
- **Run for real:** the maintainer's probe before Track E1, on a scratch repository: `--match-head-commit`
  with a wrong sha is refused ("Head branch was modified"), with the head's sha it merges (#255).
  `setup-check.py` on bearing before Track D: no bypass and the evidence check turned on by the maintainer;
  "A track's breaks replay" is the only check left, which bearing has no workflow for (#254). The driver
  has not merged a real pull request yet, and a merge on a red required check is not probed: the Day 14
  trial (H13.2).
- **Every `new` check was seen red.** 20 of 20 criteria are ticked, 17 `new` and 3 `hold`. Five of
  Track E1's seen-red lines were a retyped summary and were re-run at the close, one per test, on E1's base.
  The suite is 606 tests, 449 at Day 12's close.
- **Breaks:** 32 in the manifest: 26 recorded by the tracks, and six for C13.1 to C13.5 at the close,
  after its rehearsal failed the five for having none (D13.68); `break-lines.py` finds the spec's 32
  `broken:` lines agree with it. Track A's docstring edit moved Day
  08's C08.2 report on Linux, retaken (D13.36); Track C re-recorded Day 09's status break; Track F pinned
  C12.24's `driver/decide.py` break at `78f430d`.
- **The track-reviewer's first Day:** it read every brief and every diff, and found 30 of the 68 defects,
  before the implementer started or before the PR: wrong expected counts, seen-red `--expect` lines that
  could not match, breaks that reached the wrong check, and six cases no criterion named (D13.38,
  D13.43, D13.48, D13.54, D13.55, D13.62). It cost $12.58, two thirds of the main sessions' $18.76.
- **Defects:** 68. The auditor 28, the track-reviewer 30, review 3, the tracks 4, the spec-change PR 1,
  the close 1, the rehearsal 1. Causes: spec 34, process 30, implementation 4. Escapes: 2, from Day 05 (D13.66, the
  `OnceStopTest` load flake) and Day 08 (D13.36).
- **Hand-offs:** answered H12.1 (no `live-check` in the image), H12.2 (the count ends on the reviewer's
  park after two fixes) and H12.5 (C13.16); passed H09.2, H10.2 and H12.3 to Day 14; made H13.1 (the
  install seen in a trial session) and H13.2 (the first real level 2 merge).
- **While the Day was open,** one area PR merged (#251, the dashboard's gene bands), which unblocked no
  step: against the rule, recorded here.

### Day 14 — The level 2 trial's record: the count run to 15 of 15, one bearing day at level 2, the reviewer's row and cost, `--container`, the picker removed

- **What it does now:** `token-usage.py --container <d>` reads the driver container's transcripts
  (`<d>/-work/` and its subagents) for `--compare` and `--tools`, and refuses without one of them.
  `status` names a review session's row "review of #n" and gives the reviewer's cost on its own
  line after `cost:`, inside the total. The session rules gain a line: a step that opened its pull
  request ends without `PARK:`, whatever the project's `CLAUDE.md` says. The dashboard's leftover
  picker is gone, page and build halves; the file map keeps `howBlob`. The trial's record is
  `docs/trial/day-14.md`, with copies of the run log, the switch log, the hook log and one
  session's install, and a test that reads only them.
- **Run for real:** the count run on bearing, level 1, in the container, on 2026-11-21. It stood
  at 1 of 15 when two step sessions opened their pull request and then parked, as bearing's
  `CLAUDE.md` says after any pull request (D14.34); Track E's line ended that, and the count
  reached 15 of 15 at bearing #151. The level 2 day was bearing's Day 22 from its Track A: two step
  sessions, two reviews with 0 blockers. The maintainer merged #153 by hand a second after its
  review; the driver merged #154, the day's close, on the head the reviewer saw, and its evidence
  run 44965577837 concluded `success`; then it parked at the end of bearing's Phase 14. The
  red-check probe: GitHub refused `--match-head-commit` with the right sha on a red required check
  (exit 1). From the run log: the count run alone $23.92 over 15 merges, $1.59 each; level 2 alone
  $2.77 over 2, $1.38 each, against the baseline's $1.86; the reviewer 2 sessions, $0.61.
  `--compare` on the container's sessions: 15.9 replies per merged pull request before
  2026-11-22, 26.5 on it, against 34.4. No session met the usage limit; bearing's Day 22 had no
  escape.
- **Every `new` check was seen red.** 19 of 19 criteria are ticked, 15 `new` and 4 `hold`.
  C14.2's two tests were re-run at the close on #264's merge, since #265's line was the module's.
- **Breaks:** 24 in the manifest, all recorded by the spec-change PRs and the tracks;
  `break-lines.py` finds the spec's 24 `broken:` lines agree with it. Track E retired Day 13's
  install-line break, whose test it replaced.
- **Five spec changes after the first.** Four (#264, #267, #270, #272) came each before the track
  it unblocked: a test CI's seen-red check could not see (twice), the park after a pull request
  the count run met, and the install and the level 2 day as they ran. The fifth (#275) came after
  the closing PR was open: CI's rehearsal of the close failed C14.4 on Linux, where the max-path
  test's folder came to 250 characters in the rehearsal's short worktree, not past 260; the local
  rehearsal, on longer paths, had passed (D14.70). The test now pads its folder past 260 wherever
  the checkout is, and the closing PR was rebased on it.
- **Defects:** 70. The auditor 34, the track-reviewer 25, review 2, the tracks 4, self 1, break on
  purpose 1, the rehearsal 2, a review of the trial 1. Causes: spec 42, process 23, implementation 4, environment 1.
  Escapes: 2, from Day 04 (D14.34, the park after a pull request) and Day 13 (D14.68, `status`'s
  "level: 1").
- **Hand-offs:** answered H09.2 (not met), H10.2 (C14.2), H12.3 (C14.5, C14.6), H13.1 (the install
  seen in a level 2 session) and H13.2 (the first merge, the probe); made H14.1 to H14.3, all to
  the maintainer.
- **While the Day was open,** no area PR merged.

### Day 15 — The level 2 gate by name: the kit's nine checks, `waived_checks`, and `status`'s level and reviewer lines

- **What it does now:** at level 2, `on` starts only when `main` requires each of the kit's nine
  checks by name (`github.KIT_CHECKS`, the same list as `setup-check.py`'s `REQUIRED`), from a
  classic protection or a ruleset with no bypass; else it refuses and names the missing ones. The
  driver reads them itself and does not run `setup-check.py`. `driver.json` may name checks in
  `waived_checks` (a list of the kit's names, each once; anything else is refused): `on` prints a
  `level 2: waived check "…"` line for each and the switch log's `on` line names them; at level 1
  the key changes nothing. `status` prints the level `driver.json` gives, and a running review
  its own `in progress:` line, "review of #n", with an estimate from earlier reviews only.
- **Run for real:** nothing; the Day is code and the tests' fakes. The ruleset form of the
  required checks is read from a fake only and stays untried: no repository the driver runs has
  such a rule. Before bearing's next level 2 run, the maintainer adds `"waived_checks": ["A
  track's breaks replay"]` to its `driver.json`.
- **Every `new` check was seen red.** 17 of 17 criteria are ticked, 10 `new` and 7 `hold`.
- **Breaks:** 19 in the manifest, 2 by the spec-change PR, 8 by the tracks and 9 by the close, one
  for each `new` criterion the tracks left without one (D15.33); `break-lines.py` finds the spec's
  19 `broken:` lines agree with it. One more, Track A's extra test's, is in no
  manifest (D15.17). Retired: Day 13's C13.3 (re-recorded under C15.4), C13.18 and "level 2
  started without reading the protection" (re-recorded under C15.15), and Day 14's C14.1 break,
  which CI's replay on Track A's PR failed (D15.11).
- **One spec change,** #280, with two rechecks; no spec change after it.
- **Defects:** 33. The auditor 9, the track-reviewer 20, the tracks 2, self 1, the rehearsal 1.
  Causes: spec 15, process 15, implementation 3. Escapes: 1, from Day 13 (D15.19, a fixture's comment).
- **Hand-offs:** answered H14.1 (C15.12, C15.13), H14.2 (C15.10) and H14.3 (C15.1 to C15.8);
  made H15.1 and H15.2 (Day 16), H15.3 (Day 17), H15.4 and H15.5 (the maintainer).
- **While the Day was open,** no area PR merged.

### Day 16 — Back one level on an escape: the level in force, `raise`, level 3's entry, and a reviewer that looks for regressions

- **What it does now:** `driver.json` takes level 3. The level in force is the lower of
  `driver.json`'s and the switch log's newest `level` line; `run-steps.py raise` lifts it back
  one level, and `status` prints it with the line that lowered it. At level 2 or 3, before each
  step, `on` reads the Days that finished since its last read, writes one `escapes` line per
  Day, and goes back one level when a Defect line was found at `close`, by the `dashboard`, by
  the `evidence replay` or in a `Day NN review`, or when a merge's evidence run failed. Level 3
  is entered only after two phases in a row at level 2 with no escape, no merge by hand and no
  step at level 1, which `status` counts; it then runs as level 2. The reviewer's brief reads
  the callers of what a pull request changes and reviews a merged one as if it were open;
  `agent-cases.py reviewer --record` keeps each case, and its record must reach a worst verdict
  of 2.
- **Run for real:** nothing; the Day is code and the tests' fakes, and no project has entered
  level 3. The reviewer's brief was counted for real: three briefs, 90 sessions, missed the
  first bar before #312 changed it (D16.41). Level 2 refuses bearing until it takes the kit's
  `spec-drift.py` (H16.1).
- **Every `new` check was seen red.** 20 of 20 criteria are ticked, 16 `new` and 4 `hold`.
- **Breaks:** 26 in the manifest, 1 by the spec-change PR (C16.19) and 25 by the tracks, each
  `new` criterion's among them; `break-lines.py` finds the spec's 26 `broken:` lines agree with
  it. Retired and recorded again with `in_force`'s finds: Day 13's "level 2 started with no
  check", "level 2 merge passed at level 1" and C13.1's, and Day 15's C15.9 (#308).
- **Three spec changes:** #304 (the spec, 21 audit findings and rechecks), #312 (C16.18's bar,
  after three counts missed it) and #313 (the `Test:` fields `track-red.py` misread).
- **Defects:** 92. The auditor 46, the track-reviewer 39, the tracks 5, review 1, CI 1. Causes:
  spec 56, process 29, implementation 6, environment 1. Escapes: 0. Catchable earlier: 9 of the
  44 lines that carry `catchable:`; D16.1 to D16.48 carry none.
- **Hand-offs:** answered H15.1 (C16.1) and H15.2 (C16.2 to C16.11, C16.20); made H16.1 to
  H16.3 (the maintainer). H15.3 stays with Day 17.
- **While the Day was open,** four area PRs merged: #305 to #307 (the Day ring and the rewrites
  ring) and #310 (the track speed-up, the maintainer's choice).

### Day 17 — The phase-end audit: the plan-auditor at a phase's end, its verdict line, the found-nothing park, and level 3's chain

- **What it does now:** at a phase's end, `on` and `--once` start one read-only plan-auditor
  session on the project's own brief before the park's issue opens; the issue body holds the
  report, and the run log an `audit: Phase <a>, verdict: <v>` line. The verdict is the report's
  last non-empty line, `verdict: no plan change` or `verdict: plan change`, else `none`; the
  kit's brief (#114 there) and this repository's end with it. At level 3, a `no plan change`
  starts the next phase's step with no park, writes a `chain` record and comments the report on
  the run's issue; every other phase end parks. A spec step whose audit found nothing parks
  `the audit found nothing`. `status` counts the found-nothing parks, the phase-end audits by
  verdict and the phases chained, and level 3's count leaves audit starts out and reads a
  chain as a phase's end.
- **Run for real:** one audit through `audit.run` on bearing at `7f8ec5d`, in its container: 4
  minutes, $0.88, verdict `none`, as bearing's brief has no verdict line yet (H17.1). No
  project has chained a phase.
- **Every `new` check was seen red,** C17.1 in the kit. 15 of 16 criteria are ticked, 13 `new`
  and 2 `hold`. C17.1 is left unticked, `Not proven`: its check passes on the kit's `main`,
  but its breaks ran in the kit, where the replay cannot run them (the maintainer's choice).
- **Breaks:** 17 in the manifest, 2 by the spec-change PR (C17.15, C17.16) and 15 by the
  tracks, each `new` criterion's among them but C17.1's, whose two ran in the kit (#114 there);
  `break-lines.py` finds the spec's 17 `broken:` lines agree with it. Retired: Day 14's after-PR
  break, pinned at `a2d2677` (#342). Re-recorded from CI's Linux run: C06.10's, C10.2's,
  C10.5's and C10.9's, stale since the 2026-12-03 move (D17.38, #344), the Day 10 change owed.
- **One spec change:** #341 (the spec, the spec-auditor's 18 findings over four reads).
- **Defects:** 55. The auditor 18, the track-reviewer 33, review 2, CI 2. Causes: process 27,
  spec 19, implementation 9. Escapes: 0. Catchable earlier: 3 of 55. Two CI catches were the
  same fault, a copied line doubling an earlier break's find (D17.42, D17.53 same-as).
- **Hand-offs:** answered H15.3 (C17.1, C17.10); made H17.1 and H17.4 to H17.6 (the
  maintainer), H17.2 and H17.3 (Day 18).
- **While the Day was open,** one area PR merged: #343 (the dashboard build's `gh` retry, the
  maintainer's choice).

### Day 18 — The level 3 trial's record: two phases at level 2, a phase end the driver chained, what it started, merged, parked and refused

- **What it does now:** `status`'s `steps:` block names an audit's row
  `phase-end audit before <the next step>` (#349). `docs/trial/day-18.md` records the
  2026-12-08 run on bearing, with copies of its run log, switch log, hook refusals and the
  audit's report, and `TrialEighteenTest` reads them through `runlog` and `status` (#351).
- **Run for real, and level 3 not reached:** Phase 15 (Day 23) ran at level 2; the driver merged
  bearing #174 and #175 after reviews with 0 blockers. Day 23's escape D23.4 lowered the level to
  1 at 18:05:07Z, inside Phase 15's span, and nothing raised it (D18.21). Phase 15's audit said
  `verdict: no plan change` and parked; Phases 16 and 17 ended with no audit, since the set-up had
  merged Days 25's and 26's specs before the run (D18.20); Days 24 to 26 ran at level 1, six
  merges by hand; the run parked `every day is done` at 22:42:42Z. No step ran at level 3 and no
  phase was chained: the title is the Day's promise, not kept (Notes, "Departure, 2026-12-08").
  The STOP halted the first step's session and its container. Cost $21.21 over 8 merged pull
  requests, $2.65 each, beside $1.86; 29.4 replies each, beside 34.4.
- **Every `new` check was seen red.** 12 of 12 criteria are ticked, 10 `new` and 2 `hold`.
- **Breaks:** 13 in the manifest, 2 by the spec-change PR (C18.1, C18.2), 1 by Track A and 10 by
  Track D; `break-lines.py` finds the spec's 13 `broken:` lines agree with it.
- **Two spec changes:** #348 (the spec, D18.1 to D18.19 from the spec-auditor's three reads) and
  #350 (the trial never reached level 3: C18.4, C18.5, C18.9 and C18.11 rewritten to the run).
- **Defects:** 40. The auditor 21, the track-reviewer 14, self 3, review 1, CI 1. Causes: spec
  21, process 15, implementation 4. Escapes: 0. Catchable earlier: 4 of 40.
- **Hand-offs:** answered H17.1 (bearing's verdict line, the set-up), H17.2 (C18.1) and H17.3
  (C18.3); H17.4's paths are named in the record (C18.12) and carried as H18.3; made H18.1 and
  H18.2 (the plan-change PR after step 6), H18.3 (the Day that next runs level 3) and H18.4 (the
  maintainer).
- **While the Day was open,** no area PR merged.
- **Blind relabel, Phase 3 (Days 16 to 18):** the defect-rater agreed on 185 of 187 stages, 187
  of 187 `made:` and 130 of 187 causes. 53 of the 57 cause disagreements are faults in a brief,
  `process` here (Day 17's close) and `implementation` to the rater. Every tag kept; the reasons
  are in the closing PR.

### Day 19 — A phase's end at any step: a track's step and a close carry it as much as the spec step

- **What it does now:** `steps.phase_end` gives a phase's end at every step of the new phase's
  first Day, its tracks and its close as much as its spec step, so a spec merged ahead on its own
  branch no longer skips the park and the audit (H18.2, N46). One closed `parked` issue or one
  level 3 `chain` record answers it for every step of that Day, and `--once` at a track's step
  runs the plan-auditor once, then parks (#358). A track or a close of a Day that names no phase
  now parks "names no phase" where it used to start. Run on the tests' fakes only.
- **Every `new` check was seen red.** 7 of 7 criteria are ticked, 3 `new` and 4 `hold`.
- **Breaks:** 7 in the manifest, 3 by the spec-change PR (C19.5 to C19.7) and 4 by Track A
  (C19.1 to C19.4); `break-lines.py` finds the spec's 7 `broken:` lines agree with it.
- **One spec change:** #357 (the spec, D19.1 to D19.3 from the spec-auditor). No Track 0: C19.2's
  test is a hold in Track A's new file (the spec's Departure).
- **Defects:** 6. auditor 3, track-reviewer 3.
  Causes: spec 3, process 3. Escapes: 0.
  Catchable earlier: 0 of 6.
- **Hand-offs:** answered H18.2 (C19.1 to C19.4); made H19.1 (the maintainer: a phase whose whole
  first Day merges with the driver off).
- **While the Day was open,** no area PR merged.

### Day 20 — The host's git and the path check: no hook of the checkout, every file of the pull request

- **What it does now:** every git command the driver runs on the project's checkout has the
  checkout's hooks and `core.fsmonitor` off: `run-steps.py`'s `main()` adds two
  `GIT_CONFIG_COUNT` pairs (`core.hooksPath` to the driver's own empty folder, `core.fsmonitor`
  false) after any the maintainer's shell holds, and puts the environment back when it returns or
  raises; a session still starts with the environment the driver was started with (#361, N47).
  The level 2 path check reads every file of the pull request and each rename's old path through
  `gh api .../pulls/<n>/files --paginate`; a read that fails, or holds 3000 files or more, merges
  nothing (#362, N48). Run on the tests' fakes only. It narrows the host-git gap, it does not
  close it: a `clean` filter in `.git/config` still runs on `git status` (H20.1).
- **Every `new` check was seen red.** 10 of 10 criteria are ticked, 6 `new` and 4 `hold`.
- **Breaks:** 11 in the manifest, 4 by the spec-change PR (C20.7 to C20.9), 4 by Track A (C20.1
  to C20.3, C20.10) and 3 by Track B (C20.4 to C20.6); `break-lines.py` finds the spec's 11
  `broken:` lines agree with it.
- **One spec change:** #360 (the spec, D20.1 to D20.12, eleven from the spec-auditor and its
  recheck). No Track 0: C20.3's test is a hold in Track A's new file (the spec's Departure).
- **Defects:** 22. auditor 11, spec-change PR 1, track-reviewer 7, Track A 1, self 2.
  Causes: spec 12, process 10. Escapes: 0.
  Catchable earlier: 1 of 22 (D20.15 found by Track A, catchable by track-reviewer).
- **Breaks recorded before the diff review, twice:** D20.16 in Track A, and D20.21 in Track B one
  track after recording it (`same-as:`); D18.40 had the same. A rule read past three times.
- **Hand-offs:** made H20.1 (the maintainer: the host-git gap and N52; decided at the close, no run
  starts until Day 21's spec settles it, a departure from N52), H20.2 (decided: H20.3, the
  dashboard's pattern for the 3000-files park, a light area PR after the close).
- **While the Day was open,** no area PR merged.

### Day 21 — The host's own `.git`: git, `spec-drift.py` and the halt's report in the session's container, `gh` from the driver's folder

- **What it does now:** with the container keys in `driver.json`, every git command the driver
  runs on the project's checkout runs in a container of the session's image, the project alone
  mounted at `/work` (`boxgit`, #368, #369): a step's reads, a park's issue, the reviewer's
  snapshot and a halt's report. The project's `spec-drift.py` runs there too, its output at
  `/out`, and `gh` runs from the driver's own folder with `GH_REPO` read from the origin, never in
  the checkout (#370, N53). The container's checks come before `spec-drift.py`, so a Docker that
  does not run gives today's one line. The image holds `numpy`. Without the container keys the
  driver keeps the host's git with Day 20's two settings (a departure from N53's wording, the
  maintainer's choice). Run on the tests' fakes, and live once at the close: bearing's
  `spec-drift.py` through `preflight.run_drift`, boxed and on the host, equal but for three
  fields (C21.10).
- **Every `new` check was seen red.** 10 of 10 criteria are ticked, 9 `new` and 1 `hold`.
- **Breaks:** 12 in the manifest, 2 by the spec-change PR (C21.7), 1 by Track A1 (C21.2), 4 by
  Track A2 (C21.1, C21.3, C21.8, C21.9; C21.8 re-recorded by Track B) and 5 by Track B (C21.4 to
  C21.6, C21.10 twice); `break-lines.py` finds the spec's 12 `broken:` lines agree with it.
- **Two spec changes:** #365 (the spec) and #367 (Track 0's two disagreements: `numpy` missing
  from the image, and `gh`'s git read in the folder it runs from).
- **The close found a refused token:** the session's `GH_TOKEN` got 401 in the box, and
  `spec-drift.py` still exited 0 with a drift of no pull requests, which the driver would have
  taken as true. The maintainer replaced the token; H21.1 asks for a check of it before a step.
  The image, too, was rebuilt at the close, not before it (the spec's Notes).
- **Defects:** 44. auditor 16, track-reviewer 22, self 4, Track A2 1, Track B 1.
  Causes: process 24, spec 20. Escapes: 0.
  Catchable earlier: 5 of 44 (D21.17 found by self, catchable by auditor; D21.19 found by self, catchable by auditor; D21.33 found by Track A2, catchable by track-reviewer; D21.39 found by track-reviewer, catchable by auditor; D21.43 found by track-reviewer, catchable by auditor).
- **Hand-offs:** made H21.1 (a boxed check that GitHub accepts the session's token, before a
  step); H20.3 still owed (a light area PR after this close).
- **While the Day was open,** one area PR merged that unblocked no step: #366, the README's logo
  (a departure).

### Day 22 — The driver's own faults: the step from `main`, every container named, bounded and halted, five small faults

- **What it does now:** `--once` and `on` decide the step from the drift and the escapes read
  after the tree moved to `main`, and a checkout left on a step's branch that GitHub merged
  moves to `main` instead of parking (#382, P1, P2). A pull request merged before its session
  ends is the session's, and goes straight to `wait_merge`, which reads its state before its
  paths (P8). Every helper container is named `driver-…-<suffix>`, recorded in
  `<state>/containers/` while it runs, and bounded: 900 s for the boxed `spec-drift.py`, 120 s
  for each boxed git, the probe and the image's `claude`, 10 s for `docker kill`; past a bound
  the driver kills it by name and parks (#383, P3). `halt` kills those helpers too, and kills
  before it reports (#384, P3, P4). A result or PARK line holding U+2028 is read whole, the
  box's guard passes a project's own `driver` folders, the reviewer of a pull request found
  open at a run's start has its folders, `lock.release` retries while the file is open on
  Windows, and the driver's own repository is seen however its origin is spelled (#385, P5,
  P6, P7, P9, P10). All on the tests' fakes; real Docker was not run.
- **Every `new` check was seen red.** 22 of 22 criteria are ticked, 19 `new` and 3 `hold`.
- **Breaks:** 25 in the manifest, 2 by the spec-change PR (C22.22), 6 by Track A (C22.1 to
  C22.6), 6 by Track B1 (C22.7 twice, C22.8 to C22.11), 3 by Track B2 (C22.12, C22.13, and
  Day 07's C07.11 recorded again) and 8 by Track C (C22.14 to C22.21); `break-lines.py` finds
  the spec's 24 `broken:` lines agree with it (C07.11's is in the Notes).
- **One spec change:** #381. It merged C22.22, the freeze, unticked; CI's breaks replay on
  Track B1 failed on C21.7's freeze, and B1 ticked it (D22.46).
- **The tracks' defects stayed in their PR bodies**, not the spec's Notes; the close copied
  the 54 lines there (D22.15 to D22.68). The track-reviewer found 45 of the Day's 69.
- **Defects:** 69. auditor 14, track-reviewer 45, self 2, Track A 1, Track C 1, review 2, CI 3, rehearsal 1.
  Causes: process 43, spec 20, implementation 5, environment 1. Escapes: 0.
  Catchable earlier: 10 of 69 (D22.15 found by track-reviewer, catchable by auditor; D22.29 found by CI, catchable by break on purpose; D22.30 found by Track A, catchable by auditor; D22.46 found by CI, catchable by spec-change PR; D22.47 found by CI, catchable by auditor; D22.55 found by track-reviewer, catchable by auditor; D22.64 found by track-reviewer, catchable by auditor; D22.65 found by track-reviewer, catchable by auditor; D22.68 found by review, catchable by Track C; D22.69 found by rehearsal, catchable by track-reviewer).
- **Known limits left:** the box's guard now lets `../driver`, `/./driver` and the WSL
  `/mnt/c/…` form of the driver's folder through (D22.64, D22.65); a boxed `git status` killed
  at its bound reads as a clean tree; several new branches no test fails without (the spec's
  Notes).
- **Hand-offs:** made H22.1 (H21.1, a boxed check of the token before a step, to Day 23);
  H20.3 still owed (a light area PR).
- **While the Day was open,** no area PR merged.

### Day 23 — Telegram: watch and stop

- **What it does now:** a boxed run checks the session's GitHub token first, with `gh api user`
  in the session's image, named, bounded and recorded as Day 22's helpers are; a refused or
  missing token stops the run with one `cannot start:` line, in `--once`, `on` and `preflight`
  (#389, H22.1). A `telegram` key in `driver.json` names a host file with the bot's token and
  the maintainer's chat id; the driver refuses a relative path, a bad file, the secrets file and
  any file under a folder a session's container mounts (#390). `driver/telegram.py` reads the
  bot (`getUpdates`, its offset kept in the state folder, commands from another chat or sent
  before the run dropped) and answers it, never raising and never printing the token (#390).
  `/stop` halts as a `STOP` issue does, at every poll a `STOP` issue is read at, the usage
  limit's wait aside (H23.1): the halt file names `Telegram /stop`, the run's issue gets the
  report and a mirror comment, and the bot answers `halted: Telegram /stop` (#391). `/status`
  is answered with the lines `run-steps.py status` prints and mirrored on the run's issue; other
  text gets `this driver takes /status and /stop` (#392). Without a `telegram` key nothing
  changes. All on the tests' fakes; only Track 0's live checks touched the real bot.
- **Every `new` check was seen red.** 18 of 18 criteria are ticked, 13 `new` and 5 `hold`.
- **Breaks:** 21 in the manifest, 5 by Track A (C23.1, C23.2 three times, C23.3), 5 by Track B
  (C23.4 to C23.8), 2 by Track C1 (C23.9, C23.13), 3 by Track C2 (C23.16 twice, C23.17) and 6
  by the close (C23.10 to C23.12, C23.14, C23.15, C23.18), after its first rehearsal failed
  those `new` criteria for having none (D23.86; C23.11's replaced after CI's Linux replay, D23.87); `break-lines.py` finds the spec's 21 `broken:`
  lines agree with it.
- **Two spec changes:** #387's own audit (D23.1 to D23.33) and #388, which gave every `new`
  criterion test names, not files, after `track-red.py` failed Track A's first pre-push
  (D23.34, D23.35).
- **The tracks' defects stayed in their PR bodies**; the close copied the 50 lines there
  (D23.36 to D23.85) and tagged Track C2's twelve, which carried only `found:`. The
  track-reviewer found 50 of the Day's 87, each before its PR opened.
- **Defects:** 87. auditor 34, track-reviewer 50, self 1, CI 1, rehearsal 1.
  Causes: process 51, spec 36. Escapes: 0.
  Catchable earlier: 3 of 87 (D23.34 found by self, catchable by auditor; D23.45 found by track-reviewer, catchable by auditor; D23.86 found by rehearsal, catchable by auditor).
- **Known limits left:** no real Bot API, `gh` or Docker ran in the tests; several new
  branches no test fails without; C23.14's run's-issue line is not compared with a later
  `status` (the spec's Notes).
- **Hand-offs:** made H23.1 (the usage limit's wait reads only the halt file) and H23.2 (Day
  07's recorded `ends[-1].get` break is not unique in `driver/status.py`), both to the
  maintainer; H20.3 still owed (a light area PR).
- **While the Day was open,** no area PR merged.

### Day 24 — Telegram: start and steer

- **What it does now:** `driver/telegram.py` reads every update in one call (`read_all`), sends a
  park's message with two buttons, `close` and `close and on` (`ask`), and answers a press
  (`pressed`) (#395). A running driver takes `/note <text>` (a comment on the run's issue that no
  session reads), answers `/on` with the run's issue, answers a command older than the run
  `dropped: sent before this run started`, and closes a park from its button (#396). `/merge`
  merges only the pull request the driver waits on for the maintainer, with green checks, the
  path check and the head the checks saw (`--match-head-commit`); a park sends its buttons
  (#397). `run-steps.py listen`, left running on the PC, reads the bot while no driver runs: `/on`
  and `close and on` start `on` detached, `/stop` writes the halt file, `/status`, `/note` and
  `/merge` are answered; one reader at a time, decided by the driver's lock (#398). Without a
  `telegram` key nothing changes.
- **The day from the phone (Track L, C24.18):** bearing's Day 27 ran on 2026-12-19 and 20 with
  every command sent from Telegram: two `/on`, three `close and on`, one `close`, three
  `/status`, a `/note`, a `/stop` (sent to try it) and three `/merge` (bearing #194, #198, #199).
  The driver logged $7.15 for the day's sessions and reviews. The record is
  `docs/trial/day-24.md`, with its copies; set-up and park #188 were done at the PC.
- **Every `new` check was seen red.** 20 of 20 criteria are ticked, 17 `new` and 3 `hold`.
- **Breaks:** 36 in the manifest: 2 by the spec PR, 6 by Track A, 4 by Track B1, 6 by Track B2,
  17 by Track C and 1 by the close (C24.18); `break-lines.py` finds the spec's 36 `broken:`
  lines agree with it. Day 07's guard break (C07.6's race line) stays pinned at `a883be1`
  (D24.79).
- **One spec change,** #394, its own audit and recheck (D24.1 to D24.27).
- **Defects:** 79. auditor 32, spec-change PR 2, track-reviewer 38, break on purpose 1, review 2, CI 2, close 2.
  Causes: process 38, spec 34, implementation 7. Escapes: 0.
  Catchable earlier: 6 of 79 (D24.39 found by break on purpose, catchable by track-reviewer; D24.52 found by CI, catchable by review; D24.61 found by CI, catchable by track-reviewer; D24.72 found by review, catchable by track-reviewer; D24.78 found by close, catchable by self; D24.79 found by close, catchable by track-reviewer).
- **Known limits left:** the listener's two races (a second `/on` in the next read, a `/stop`
  read after the started run took the lock) and a queued `on:<n>` press acted on; several new
  branches no test fails without (the spec's Notes).
- **Hand-offs:** made H24.1 to H24.11, from the day from the phone, the tracks and the close;
  H24.1, H24.6 and H24.7 go to Day 25, H24.5 is closed by bearing's D27.1, and H24.11 (the
  freeze list re-written in a criterion at each release) goes to Phase 4's end review.
- **While the Day was open,** no area PR merged.
- **This is Phase 4's last close** (`plan.md`, "Phase 4: Days 19-24"; D24.78).
- **Blind relabel, Phase 4 (Days 19 to 24):** the defect-rater agreed on 300 of 305 stages, 306
  of 307 `made:` and 182 of 307 causes. 110 of the 125 cause disagreements are faults in a
  brief, `process` here (Day 17's close) and `implementation` to the rater. Every tag kept; the
  reasons are in the closing PR.

### Day 25 — The phone that says what is happening

- **What it does now:** with a bot, the driver tells the phone each event that changes what the
  maintainer can do: a step `started:`, a pull request `opened:`, `checks red:`, a reviewer's
  blockers, `ready:` for the merge, `merged:`, a `halted:`, the Day `done:`; a message that
  fails stops nothing (#404). After 20 minutes with no message it sends `still running`;
  `/quiet` mutes the progress messages and `/watch` turns them back on, parks and halts still
  coming (#405). A `/stop` or `STOP` issue waiting when a step is about to start halts with no
  session started, and the usage limit's wait reads the bot and the `STOP` issues (#408). A
  session the driver stops has its `end` line, written before the kill, and the next start's
  park names the branch and the one command that removes it (#409). `/status` is the header and
  the last 5 steps, `/status all` the whole list, and the switch log holds every phone command
  (#411). Boxed, the project's `spec-drift.py` runs on a copy inside the box with its cache kept,
  and `runlog.gaps` counts the time from a merge to the next step's start (#412).
- **The day from the phone (Track L, C25.18):** bearing's Day 28 ran on 2026-12-21 from
  `listen` to `done:`, through #203 to #210, every merge by `/merge`, with `/quiet`, `/watch`,
  `/status`, `/status all` and one `/stop` that killed the close's session, then `clear`, `/on`,
  park #208, the branch removed at the PC, and `close and on`. The driver logged $5.54. The
  maintainer was away and asked the main session to start `listen` and watch the run: a
  departure. The record is `docs/trial/day-25.md`, with its copies.
- **Under 2 minutes between steps (C25.19) is not met:** 140, 153 and 147 s, median 2m27s,
  from Day 24's 8m28s and 8m32s. Left unticked, `Not proven:`.
- **Every `new` check was seen red.** 18 of 19 criteria are ticked, 15 `new` and 3 `hold`;
  C25.19 is not.
- **Breaks:** 40 in the manifest: 3 by the spec PR, 4 by Track A1, 8 by Track A2, 5 by Track B1,
  4 by Track B2, 5 by Track C, 7 by Track D and 4 by the close (C25.15, C25.18, C25.19);
  `break-lines.py` finds the spec's 40 `broken:` lines agree with it. Retired and pinned: Day 06's
  "the switches are not read between steps" (#408), C22.22's (#409), C21.4's (#412).
- **One spec change,** #403, its own audit and recheck (D25.1 to D25.44).
- **Defects:** 109. spec-change PR 3, auditor 41, track-reviewer 58, Track L 2, review 2, CI 2, rehearsal 1.
  Causes: spec 47, process 45, implementation 17. Escapes: 0.
  Catchable earlier: 7 of 109 (D25.64 found by review, catchable by track-reviewer; D25.75 found by CI, catchable by review; D25.88 found by CI, catchable by track-reviewer; D25.89 found by track-reviewer, catchable by spec-change PR; D25.107 found by Track L, catchable by auditor; D25.108 found by Track L, catchable by auditor; D25.109 found by rehearsal, catchable by track-reviewer).
- **Known limits left:** branches no test fails without in every track, C23.9's break now
  caught by an error before its own assertions, `/status all` logged as `/status` (the spec's
  Notes).
- **Hand-offs:** made H25.1 to H25.6, all to the maintainer at this Day's stop: a `halt` at the
  PC leaves no `end` line (H25.1), the line for other text names no `/quiet` or `/watch` (H25.2),
  the driver's own git commands as the next saving between steps (H25.3), a `/stop` after a
  commit leaves a branch no park command removes (H25.4), the record's other findings (H25.5),
  the README's figures line (H25.6).
- **While the Day was open,** one area PR merged, #406 (the README: what the driver is for),
  which unblocked no step; and the README's "Why" section comes in this close (H25.6).
- **This is Phase 5's last close** (`plan.md`, "Phase 5 — The phone run with nobody at the PC"),
  and a stopping point.
- **Blind relabel, Phase 5 (Day 25):** the defect-rater agreed, on the 108 lines before the
  rehearsal's D25.109, on 102 of 108 stages, 108 of
  108 `made:` and 74 of 108 causes. 33 of the 34 cause disagreements are faults in a brief,
  `process` here (Day 17's close) and `implementation` to the rater. D25.104 was changed to
  `process` on the rater's reading; every other tag kept, the reasons in the closing PR.

### Day 26 — The loop with settings

- **What it does now:** two optional keys in `driver.json`. `merge_oversized` lets the driver, at a
  level in force of 2 or 3, merge a pull request that carries `Oversized:`; `merge_protected` does so
  for the protected files it lists one by one. `on` says each setting in force and the switch log
  carries it (#460); the `merged` line names the setting that merge needed (#461). `plan.md`, an
  unlisted file, red checks, a blocker and a moved head still park. Both are off when absent.
- **Every `new` check was seen red.** 10 of 10 criteria are ticked, 7 `new` and 3 `hold`.
- **Breaks:** 22 in the manifest: 2 by the spec PR, 7 by Track A, 13 by Track B; `break-lines.py` finds
  the spec's 22 `broken:` lines agree with it.
- **One spec change,** #459, its own audit and recheck (D26.1 to D26.7).
- **Defects:** 16. auditor 7, track-reviewer 9.
  Causes: spec 7, process 6, implementation 3. Escapes: 0.
  Catchable earlier: 0 of 16.
- **Not shown live:** no run on a real project has had either setting on.
- **Hand-offs:** H26.1, the driver does not see a lower-case `oversized:` line, which CI accepts; H26.2,
  the README and `plan.md` still say level 3 has run once. Both are the maintainer's.

## Phase reads

**Read at the end of Phase 0.** Phase 0 set out to show that the driver can read a project and
name its next action without starting anything (`plan.md`, "Phase 0"). Days 1 and 2 closed on
2026-11-06, in ten merged PRs (#1 to #10). `--dry-run` prints one action, `start`, `wait` or
`park`, from the kit's next-step sentence and the project's git state. Its tests record every
command it runs, and every one is a read. `preflight` names each piece of the kit a project
lacks, and checks the CLI's version and nine flags. The plan-auditor, run on `main` after #10,
found the Done-when met.

The auditors did most of the finding. 20 of the phase's 29 defects were found in the specs
before any code, and 21 of the 29 have `cause: spec`. All 14 criteria were ticked. The 12 `new`
ones had their 25 tests seen red, and the 2 `hold` ones were each broken once. Of the 8 breaks
recorded, 6 replay. The other two printed a commit hash and a Windows path, and only the close's
rehearsals caught them. Three defects made on Day 1 escaped into Day 2: two edits Day 1's close
promised and left undone, and a strict UTF-8 read of the kit's output that an en dash breaks on
Windows (D02.2, D02.3, D02.11). The 8 merged PRs the two closes counted cost $13.48, $1.69 each
beside the kit's $1.86, with 32.3 replies each beside 34.4.

Still open: the tests ran the dry run on fixture projects. The one live run (#9) found D02.11,
which the fixtures missed because their script prints nothing; Day 4 fixed it. Of Phase 0's 13
hand-offs, two wait for Day 6: H01.2, a clean branch brought to `main`, and H02.3, `on` running
the preflight first. H01.4 stays with the maintainer: writing a day spec is a park, not a step
the driver starts.

What Phase 1 had to know: its day titles were too thin to write specs from. No day owned the
lock, the config, the driver's check of its own repository, or the run's issue. `auto` came only
from the maintainer's own settings. Plan change #11 and Days 3 to 5 took these up. A fixture that
prints nothing cannot catch an encoding fault, and a break whose report holds a hash or a path
cannot replay.

## What is being measured

| Question | Evidence it will be judged on | Day 01 | Day 02 | Day 03 | Day 04 | Day 05 | Day 06 | Day 07 | Day 08 | Day 09 | Day 10 | Day 11 | Day 12 | Day 13 | Day 14 | Day 15 | Day 16 | Day 17 | Day 18 | Day 19 | Day 20 | Day 21 | Day 22 | Day 23 | Day 24 | Day 25 | Day 26 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Cost per merged PR, main sessions, beside the kit's baseline of $1.86 (`plan.md`, "What it is judged against") | `docs/dashboard/token-usage.json` | $5.51 over 5 merged PRs on 2026-11-06, $1.10 each ($2.45 attributed to Day 1 by branch, $3.06 on `main`). The implementer added $0.07. The close's own session is counted only up to its `token-usage.py` run | $7.97 over 3 merged PRs since Day 01's count, $2.66 each. It includes the tail of Day 01's close after its count, and this close only up to its `token-usage.py` run. The implementer added $0.05; the spec-auditor $1.51 | $15.07 over 9 merged PRs since Day 02's count (#11 to #19), $1.67 each. It includes the tail of Day 02's close after its count, and this close only up to its `token-usage.py` run. The implementer added $0.11; the spec-auditor $2.04; the plan-auditor $1.45 | $21.59 over 10 merged PRs since Day 03's count (#20 to #29), $2.16 each. It includes the tail of Day 03's close after its count, and this close only up to its `token-usage.py` run. The implementer added $0.61; the spec-auditor $2.20 | $25.45 over 13 merged PRs since Day 04's count (#30 to #42), $1.96 each. It includes the tail of Day 04's close after its count, and this close only up to its `token-usage.py` run. The implementer added $0.26; the spec-auditor $3.04; the defect-rater $0.20 (Day 04's and this close's) | $83.42 over 32 merged PRs since Day 05's count (#44 to #75, 11 of them Day 06's), $2.61 each. It includes the tail of Day 05's close after its count, and this close only up to its `token-usage.py` run. The implementer added $1.20; the plan-auditor $1.55; the spec-auditor $0.95; the defect-rater $0.06 | $43.67 over 10 merged PRs, Day 07's own (#79 to #107), $4.37 each: the sessions on the day's own branches, which is how the file gives a Day its cost since #109. Not comparable with the columns before by subtraction: #105 and #108 changed what is counted, and the 22 other PRs merged since Day 06's close are left out. This close is counted only up to its `token-usage.py` run. The implementer added $0.96; the defect-rater $0.07; the spec-auditor's run is not given to a Day in the file | $22.47 over 7 merged PRs, Day 08's own (#111 to #129), $3.21 each, counted as Day 07's is. This close is counted only up to its `token-usage.py` run. The spec-auditor added $9.97; the implementer $0.27; the defect-rater $0.68. The trial's own: $1.07 per merged PR, `bearing`'s three (`docs/trial/day-08.md`) | $7.66 over 6 merged PRs (#140 to #145), $1.28 each: the sessions started on a Day 09 branch, main $7.43 and the implementer $0.23. The spec-change session and its auditors (plan-auditor $7.53, spec-auditor $2.28) started on `main` and sit in 2026-11-11's rows with no Day. This close is counted only up to its `publish-counts.py` run | $22.07 over 12 merged PRs, Day 10's own (#148 to #159), $1.84 each, counted as Day 07's is. This close is counted only up to its `publish-counts.py` run. The spec-auditor added $3.23; the implementer $0.81. The trial's own: $0.56 for bearing #101's one session, the `end` line's `cost_usd` (`docs/trial/day-10.md`) | $13.46 over 9 merged PRs, Day 11's own (#169 to #178), $1.50 each, counted as Day 07's is. This close is counted only up to its `publish-counts.py` run. The implementer added $0.28. The spec-change session and its auditors (plan-auditor $3.51, spec-auditor $5.18) started on `main` and sit in 2026-11-13's rows with no Day | $22.39 over 10 merged PRs, Day 12's own (#203 to #220), $2.24 each, counted as Day 07's is. This close is counted only up to its `publish-counts.py` run. The implementer added $0.65. The spec-auditor ($3.86) and an instrument-auditor run the maintainer asked for ($3.43) carry Day 12 | $18.76 over 9 merged PRs, Day 13's own (#248 to #257 but #251), $2.08 each, the rows the count tags Day 13. This close is counted only up to its `publish-counts.py` run. The track-reviewer added $12.58 in its first Day, the spec-auditor $5.78, the implementer $0.24 | $28.73 over 13 merged PRs, Day 14's own (#262 to #273, and #275), $2.21 each, the rows the count tags Day 14. This close is counted only up to its last `publish-counts.py` run, after its rebase on #275. The spec-auditor added $17.09, the track-reviewer $8.94, the defect-rater $0.36, the implementer $0.14. The trial's own sessions ran on bearing, in the container: $26.68 over 17 merges in its run log (the record's Cost) | $10.35 over 4 merged PRs, Day 15's own (#280 to #283), $2.59 each, the rows the count tags Day 15. This close is counted only up to its `publish-counts.py` run. The track-reviewer added $7.48, the spec-auditor $6.80, the implementer $0.12 | $75.37 over 7 merged PRs, Day 16's own (#304, #308, #309, #311 to #314), $10.77 each, the rows the count tags Day 16. This close is counted only up to its `publish-counts.py` run. The spec-auditor added $13.15, the track-reviewer $12.97, the implementer $7.91 | $17.70 over 6 merged PRs, Day 17's own (#341, #342, #344 to #346, and kit #114), $2.95 each, the rows the count tags Day 17. This close is counted only up to its `publish-counts.py` run. The spec-auditor added $10.65, the track-reviewer $9.70, the implementer $6.35 | $10.31 over 4 merged PRs, Day 18's own (#348 to #351), $2.58 each, the rows the count tags Day 18. This close is counted only up to its `publish-counts.py` run. The spec-auditor added $7.46, the track-reviewer $3.57, the implementer $2.28, a general-purpose agent $2.07. The trial on bearing, apart: $21.21 over 8 merged pull requests, $2.65 each (the record's `cost:` line) | $6.00 over 2 merged PRs, Day 19's own (#357, #358), $3.00 each, the rows the count tags Day 19. This close is counted only up to its `publish-counts.py` run. The spec-auditor added $3.28, the track-reviewer $1.75, the implementer $1.09 | $16.42 over 3 merged PRs, Day 20's own (#360 to #362), $5.47 each, the rows the count tags Day 20. This close is counted only up to its `publish-counts.py` run. The spec-auditor added $18.29, the track-reviewer $6.04, the implementer $2.50 | $33.70 over 5 merged PRs, Day 21's own (#365, #367 to #370), $6.74 each, the rows the count tags Day 21. This close is counted only up to its `publish-counts.py` run. The spec-auditor added $8.58, the track-reviewer $10.09, the implementer $7.62 | $29.35 over 5 merged PRs, Day 22's own (#381 to #385), $5.87 each, the rows the count tags Day 22. This close is counted only up to its `publish-counts.py` run. The spec-auditor added $9.06, the track-reviewer $16.70, the implementer $10.58 | $28.39 over 6 merged PRs, Day 23's own (#387 to #392), $4.73 each, the rows the count tags Day 23. This close is counted only up to its `publish-counts.py` run. The spec-auditor added $8.58, the track-reviewer $14.38, the implementer $9.67 | $33.96 over 5 merged PRs, Day 24's own (#394 to #398), $6.79 each, the rows the count tags Day 24. This close is counted only up to its `publish-counts.py` run. The spec-auditor added $7.88, the track-reviewer $12.59, the implementer $9.66 | $54.63 over 7 merged PRs, Day 25's own (#403 to #405, #408, #409, #411, #412), $7.80 each, the rows the count tags Day 25. This close is counted only up to its `publish-counts.py` run. The spec-auditor added $16.13, the track-reviewer $20.56, the implementer $17.04 | $9.64 over 3 merged PRs, Day 26's own (#459 to #461), $3.21 each, the rows the count tags Day 26. This close is not in them. The spec-auditor added $1.49, the track-reviewer $3.99, the implementer $3.49 |
| Replies per merged PR, main sessions, beside 34.4 | `docs/dashboard/token-usage.json` | 118 replies over 5 PRs, 23.6 each | 140 replies over 3 PRs, 46.7 each | 281 replies over 9 PRs, 31.2 each | 363 replies over 10 PRs, 36.3 each | 432 replies over 13 PRs, 33.2 each | 1,311 replies over 32 PRs, 41.0 each | 414 replies over 10 PRs, Day 07's own, 41.4 each, counted as the cost is | 252 replies over 7 PRs, Day 08's own, 36.0 each. The trial's own: 14.0 | 151 replies over 6 PRs, Day 09's own, 25.2 each | 412 replies over 12 PRs, Day 10's own, 34.3 each | 257 replies over 9 PRs, Day 11's own, 28.6 each | 444 replies over 10 PRs, Day 12's own, 44.4 each | 349 replies over 9 PRs, Day 13's own, 38.8 each | 481 replies over 13 PRs, Day 14's own, 37.0 each; the trial's container sessions 15.9 before 2026-11-22 and 26.5 on it | 182 replies over 4 PRs, Day 15's own, 45.5 each | 700 replies over 7 PRs, Day 16's own, 100 each | 286 replies over 6 PRs, Day 17's own, 47.7 each | 163 replies over 4 PRs, Day 18's own, 40.8 each; the trial on bearing, 29.4 each (the record's token-usage line) | 92 replies over 2 PRs, Day 19's own, 46.0 each | 160 replies over 3 PRs, Day 20's own, 53.3 each | 330 replies over 5 PRs, Day 21's own, 66.0 each | 423 replies over 5 PRs, Day 22's own, 84.6 each | 390 replies over 6 PRs, Day 23's own, 65.0 each | 477 replies over 5 PRs, Day 24's own, 95.4 each | 619 replies over 7 PRs, Day 25's own, 88.4 each | 108 replies over 3 PRs, Day 26's own, 36.0 each |
| Escapes per day | the Notes' Defect lines with `made:` an earlier day | 0 from a day; 1 from the repository's start (D01.15) | 3 from Day 01 (D02.2, D02.3, D02.11) | 0 from a day; 5 `made: none` (D03.1–D03.4 in `plan.md`, D03.5 in #11's description) | 0 from a day; 1 `made: none` (D04.14, the maintainer's machine) | 0 from a day; 2 `made: none` (D05.5, Git Bash; D05.11, Docker) | 2 (D06.1 from Day 04, D06.3 from Day 05); 2 `made: none` (D06.2, D06.4) | 0: all 41 are `made: Day 07` | 2: D08.76 from Day 04, D08.81 from Day 05; 81 of the 85 are `made: Day 08`, 2 `made: none` | 0: 30 of the 32 are `made: Day 09`, 2 `made: none` (D09.1, D09.32) | 2 from Day 09 (D10.1, D10.18); 23 of the 26 are `made: Day 10`, 1 `made: none` (D10.17) | 1 from Day 09 (D11.29); 31 of the 33 are `made: Day 11`, 1 `made: none` (D11.22) | 4: 1 from Day 06 (D12.28), 1 from Day 09 (D12.34), 2 from Day 11 (D12.35, D12.36); 30 of the 36 are `made: Day 12`, 2 `made: none` (D12.29, D12.30) | 2: 1 from Day 05 (D13.66), 1 from Day 08 (D13.36); 66 of the 68 are `made: Day 13` | 2: 1 from Day 04 (D14.34), 1 from Day 13 (D14.68); D14.56 is `made: none`; 67 of the 70 are `made: Day 14`. bearing's level 2 day: 0 | 1: from Day 13 (D15.19); 32 of the 33 are `made: Day 15` | 0 from a day; D16.71 is `made: none`; 91 of the 92 are `made: Day 16` | 0 from a day; D17.38 is `made: none`; 54 of the 55 are `made: Day 17` | 0 from a day; all 40 are `made: Day 18` | 0 from a day; all 6 are `made: Day 19` | 0 from a day; all 22 are `made: Day 20` | 0 from a day; all 44 are `made: Day 21` | 0 from a day; all 69 are `made: Day 22` | 0 from a day; all 87 are `made: Day 23` | 0 from a day; all 79 are `made: Day 24` | 0 from a day; all 108 are `made: Day 25` | 0 from a day; all 16 are `made: Day 26` |
| Parks by reason | the driver's run log | none yet: the driver does not run steps until Phase 1 | none yet | none yet | none yet: `--once` has run only on fake projects and one live scratch project | none yet: `--once` has run only on fake projects | none yet: `on` has run only on fake projects | none yet: `on` and `status` have run only on fake projects | 2, in the trial: "the run log names session … with no end" after the `STOP`, and "every day is done" | none: the driver ran on no project during Day 9, only on the tests' fakes | 1, "every day is done", on bearing before its Day 14 was added; then one step in the container, which opened bearing #101 (#159) | none: the driver ran on no project during Day 11, only on the tests' fakes and two live sessions with no step | none: the driver ran on no project during Day 12, only on the tests' fakes and the live reviewer tests, with no step | none: the driver ran on no project during Day 13, only on the tests' fakes; `driver-runs.json` counts level 2 at 0 of 15 | 9, in the trial: 4 phase ends (bearing's Phases 11 to 14), 2 "the session parked" after its pull request (D14.34), 2 "the session ended with no pull request and no PARK line" (its pull request merged by hand first), 1 "the project's tree is not clean" | none: the driver ran on no project during Day 15, only on the tests' fakes | none: the driver ran on no project during Day 16, only on the tests' fakes | none: the driver ran on no project during Day 17 but Track B1's one live audit on bearing, in a scratch state folder, which parked nothing | 7, in the trial on bearing (the record's Parks), one each: the run log's session with no end after the `STOP`, two spec parks by sessions, the step failed twice, the end of Phase 15, the audit found nothing, every day is done; and 2 halts, the `STOP`'s and the maintainer's at 21:04:25Z | none: the driver ran on no project during Day 19, only on the tests' fakes | none: the driver ran on no project during Day 20, only on the tests' fakes | none: the driver ran on no project during Day 21, only on the tests' fakes; the close ran `preflight.run_drift` on bearing, boxed and on the host (C21.10) | none: the driver ran on no project during Day 22, only on the tests' fakes | none: the driver ran on no project during Day 23, only on the tests' fakes | 4, in Track L's day on bearing (`docs/trial/run-24.jsonl`), one each: the end of Phase 18, the project on the session's branch, the run log's session with no end after the `/stop`, every day is done; and 1 halt, the `/stop`'s from Telegram | 2, in Track L's day on bearing (`docs/trial/run-25.jsonl`), one each: the end of Phase 19, the project on the killed session's branch after the `/stop`; and 1 halt, the `/stop`'s from Telegram (`switches-25.jsonl`) | None: the Day has no trial, and its park lines are tests on fakes |
| Hook refusals | `docs/dashboard/refusals.json` | 1, read-guard, 2026-11-06 | 2 more, read-guard, 2026-11-06 (3 in all) | 1 more, read-guard, 2026-11-06 (4 in all) | 8 more, 2026-11-07: 7 read-guard, 1 auditor-guard (12 in all) | 8 more, 2026-11-07: 5 read-guard, 3 auditor-guard (20 in all) | 13 more, 2026-11-07 to 2026-11-08: 11 read-guard, 1 auditor-guard, 1 step-guard (33 in all) | 27 more, 2026-11-08 to 2026-11-10: 23 read-guard, 4 step-guard (60 in all) | 14 more, up to 2026-11-11 (74 in all) | 15 more, up to 2026-11-11 (89 in all) | 9 more, up to 2026-11-12 (98 in all) | 15 more, up to 2026-11-13 (113 in all) | 13 more, up to 2026-11-15 (126 in all): 2 read-guard on 2026-11-14, 8 auditor-guard and 3 read-guard on 2026-11-15 | 34 more, up to 2026-11-18 (160 in all): from 2026-11-16, 20 read-guard, 5 auditor-guard and 4 step-guard, and 5 earlier that Day 12's count had not reached | 10 more, up to 2026-11-22 (170 in all): from 2026-11-19, 5 auditor-guard and 3 read-guard, and 2 earlier that Day 13's count had not reached. In the trial's container, 2: the reviewer's read-only hook on a `git fetch` | 18 more, up to 2026-11-22 (188 in all): that date holds 9 auditor-guard, 10 read-guard and 2 step-guard, some counted at Day 14's close | 46 more, up to 2026-11-27 (234 in all): that date holds 4 auditor-guard and 16 read-guard | 57 more, up to 2026-12-06 (291 in all): Day 17's dates, 2026-12-05 and 2026-12-06, hold 7 auditor-guard and 12 read-guard | 10 more, up to 2026-12-09 (301 in all): 3 auditor-guard and 1 read-guard on 2026-12-07, 6 read-guard on 2026-12-09 | 13 more, up to 2026-12-11 (314 in all): 5 auditor-guard and 3 read-guard on 2026-12-10, 1 auditor-guard and 4 read-guard on 2026-12-11 | 11 more, up to 2026-12-11 (325 in all): 2 auditor-guard and 9 read-guard on 2026-12-11 | 12 more, up to 2026-12-12 (337 in all): 3 auditor-guard, 8 read-guard and 1 step-guard on 2026-12-12 | 26 more, 2026-12-13 to 2026-12-15 (363 in all): 8 auditor-guard, 17 read-guard (12 on 2026-12-15) and 1 step-guard | 22 more, 2026-12-16 to 2026-12-17 (385 in all): 10 auditor-guard and 12 read-guard | 16 more, 2026-12-18 to 2026-12-20 (401 in all): 2 auditor-guard, 13 read-guard and 1 step-guard | 29 more, 2026-12-20 to 2026-12-21 (430 in all): 3 auditor-guard and 26 read-guard | 17 on the Day's dates, 2026-12-27 to 2026-12-28: 12 auditor-guard and 5 read-guard |
| What each gate cost | `docs/dashboard/gates.json` | Day 1: seen red, 5 runs for $0.36; break on purpose, 8 runs for $0.39 | Day 2: seen red, 5 runs for $0.36; break on purpose, 1 run for $0.12 | Day 3: seen red, 8 runs for $0.60; break on purpose, 16 runs for $0.93; evidence replay, 4 runs for $0.17 | Day 4: seen red, 18 runs for $1.50; break on purpose, 18 runs for $1.21; hooks, 7 runs for $0.02; the spec-auditor, 1 run for $2.20 | Day 5: seen red, 15 runs for $0.86; break on purpose, 19 runs for $1.26; evidence replay, 4 runs for $0.87; hooks, 4 runs for $0.01; the spec-auditor, 1 run for $3.04 | Day 6: seen red, 11 runs for $2.07; break on purpose, 10 runs for $1.23; evidence replay, 5 runs for $0.70; hooks, 6 runs for $0.01 | Day 7: seen red, 26 runs for $3.11; break on purpose, 28 runs for $4.67; evidence replay, 10 runs for $0.96; hooks, 13 runs for $0.78 | Day 8: auditors, 2 runs for $9.97; seen red, 11 runs for $1.25; break on purpose, 19 runs for $2.32; evidence replay, 3 runs for $0.69; hooks, 7 runs for $0.10 | Day 9: seen red, 11 runs for $0.93; break on purpose, 12 runs for $0.84; hooks, 5 runs for $0.01; the auditors' runs carry no Day (2026-11-11, 5 runs for $9.81, with the Phase 1 end audit) | Day 10: seen red, 29 runs for $1.69; break on purpose, 40 runs for $3.57; the spec-auditor, 1 run for $3.23; hooks, 7 runs for $0.10 | Day 11: seen red, 15 runs for $0.97; break on purpose, 24 runs for $1.51; hooks, 6 runs for $0.01; the auditors' runs carry no Day (2026-11-13: the plan-auditor $3.51, the spec-auditor $5.18) | Day 12: seen red, 13 runs for $0.87; break on purpose, 43 runs for $3.59; evidence replay, 2 runs for $0.19; hooks, 3 runs for $0.00; the auditors, 2 runs for $7.29 | Day 13: seen red, 41 runs for $1.94; break on purpose, 30 runs for $2.27; hooks, 3 runs for $0.04; the auditors, 4 runs for $5.78 | Day 14: seen red, 49 runs for $2.82; break on purpose, 47 runs for $3.75; evidence replay, 6 runs for $0.65; hooks, 3 runs for $0.17; the auditors, 11 runs for $17.09 | Day 15: seen red, 15 runs for $0.93; break on purpose, 18 runs for $1.43; hooks, 5 runs for $0.01; the auditors, 3 runs for $6.80 | Day 16: seen red, 22 runs for $1.99; break on purpose, 23 runs for $1.82; evidence replay, 1 run for $0.32; hooks, 10 runs for $0.73; the auditors, 7 runs for $13.14; the track-reviewer, 9 runs for $12.97 | Day 17: seen red, 16 runs for $1.41; break on purpose, 24 runs for $2.27; hooks, 4 runs for $0.63; the auditors, 4 runs for $10.65; the track-reviewer, 8 runs for $9.70 | Day 18: seen red, 7 runs for $0.70; break on purpose, 7 runs for $0.81; hooks, 3 runs for $0.22; the auditors, 4 runs for $7.46; the track-reviewer, 4 runs for $3.57 | Day 19: seen red, 7 runs for $0.63; break on purpose, 3 runs for $0.39; hooks, 3 runs for $0.12; the auditors, 1 run for $3.28; the track-reviewer, 2 runs for $1.75 | Day 20: seen red, 7 runs for $0.69; break on purpose, 8 runs for $1.61; hooks, 4 runs for $0.27; the auditors, 2 runs for $18.29; the track-reviewer, 4 runs for $6.04 | Day 21: seen red, 9 runs for $0.73; break on purpose, 14 runs for $1.27; hooks, 5 runs for $0.25; the auditors, 4 runs for $8.58; the track-reviewer, 6 runs for $10.09 | Day 22: seen red, 14 runs for $1.58; break on purpose, 39 runs for $3.47; evidence replay, 1 run for $0.09; hooks, 5 runs for $0.38; the auditors, 3 runs for $9.06; the track-reviewer, 8 runs for $16.70 | Day 23: seen red, 15 runs for $1.29; break on purpose, 28 runs for $2.47; hooks, 5 runs for $0.53; the auditors, 6 runs for $8.58; the track-reviewer, 8 runs for $14.38 | Day 24: seen red, 21 runs for $1.80; break on purpose, 35 runs for $3.25; hooks, 5 runs for $0.27; the auditors, 4 runs for $7.88; the track-reviewer, 8 runs for $12.59 | Day 25: seen red, 26 runs for $1.95; break on purpose, 38 runs for $4.28; hooks, 8 runs for $0.72; the auditors, 1 run for $16.13; the track-reviewer, 12 runs for $20.56 | Day 26: seen red, 8 runs for $0.99; break on purpose, 4 runs for $0.45; hooks, 2 runs for $0.36; the auditors, 1 run for $1.49; the track-reviewer, 4 runs for $3.99 |

## Retrospective
