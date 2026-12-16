# Day 22 — The driver's own faults

**Phase:** 4 · **Depends on:** Day 21 · **Expected PRs:** 6 (the spec change, Track A, Track B1, Track B2, Track C, the close)

## Goal
The driver decides a step from `main` as GitHub has it, takes a pull request merged before its
session ends as that session's, stops every container it started when halted, and loses no
result line, refuses no project path, misses no state folder, parks on no merged pull request,
leaves no lock and misses no own repository for the ten reasons #374 found (P1 to P10; N55, N56,
N57; `plan.md`, Phase 4, and "Course correction", 2026-12-13).

## Why
After Day 21 closed, a read of the whole repository found ten faults in the driver itself
(issue #374, P1 to P10). Two decide wrongly on an ordinary run: the first step of a run is read
from the drift taken before the tree moved to `main` (P1), and a pull request merged before its
session ends is listed as none, so the run parks (P2), which happened twice in the level 2 trial
(`specs/day-14-the-level-2-record.md:317-320`, with no Defect or Hand-off line then). The
maintainer chose, on #374 (2026-12-13), to fix all ten as one Day before Telegram, so that the
Telegram trial (Day 24) runs on a driver that decides from `main`.

The maintainer chose, when asked at this spec's start (2026-12-14):
- **All ten on this Day.** P5, P7 and P9 were never seen live; each is reproduced with a fake (a
  raw U+2028 in a result line, a fresh state folder, a forced `PermissionError`), and none is
  claimed seen live (Notes).
- **The bounds:** 900 s for `scripts/spec-drift.py` in the box (Day 21 measured 309 s and 412 s
  on bearing), 120 s for each other container but the session's. Constants, not config keys.
  When one runs out, the driver kills that container by name and parks.
- **H21.1 goes to Day 23**, not here (Notes, Hand-off H22.1).

## In scope

### Track A — the step is decided from `main` (P1, P2, P8)
- **P1, `driver/once.py` `ready()` and `driver/loop.py` `steps()`.** Today `preflight` reads the
  drift once (`driver/once.py:391`, `kit_lines`), `ready()` then brings the tree to `main`
  (`driver/once.py:623`, `tree.to_main`) and reads only the facts again (`driver/once.py:627`);
  the sentence (`driver/once.py:609`) and `decide(drift, facts)` (`driver/once.py:628`) use the
  drift from before the move. `loop.steps` takes the same drift from `preflight`
  (`driver/loop.py:557`) and its first iteration reads escapes from it (`driver/loop.py:622`).
  After the fix, when the tree moved, `ready()` reads the drift again with `kit_lines`, and the
  sentence, the open-PR filter and `decide` use it; a line from that read ends the run as a
  failed read at preflight does today (code 2) (C22.1). `Ready` gains a last field, `drift`
  (default `None`, so its five-field calls stand): the drift `ready()` decided from. `loop.steps`
  reads the escapes before `ready()` (`driver/loop.py:622`), so on a `start` whose `drift` is
  not the one it read the escapes on, it reads them again on `step.drift` before the session,
  and keeps `step.drift` for the next iteration (C22.2).
- **P1, the checkout on a merged step's branch.** Today `tree.to_main` leaves the tree where it
  is when a branch of the step exists (`driver/tree.py:22-24`), and `decide` parks "the project
  is on <branch>, not on main" (`driver/decide.py:50`), also when that branch was merged on
  GitHub after the checkout last fetched. After the fix, only when the branch checked out is
  itself a branch of the step: `git merge-base --is-ancestor HEAD main` first, and if it exits 0
  (the branch holds no commit of its own, as `test_park_body.py`'s `switched` case) nothing
  more runs and `decide` parks as today; otherwise `git fetch origin`, then `git merge-base
  --is-ancestor HEAD origin/main`, and on 0 the tree moves to `main` as for any other branch
  (`switch main`, `merge --ff-only origin/main`, the fetch not run twice); on any other exit
  `to_main` returns moved, the facts are read again and `decide` parks as today. A branch of
  the step that exists but is not checked out runs no git at all, so `test_tree.py`'s frozen
  subtest "branch of the step" (`driver/tests/test_tree.py:184-190`, `recorded(root) == []`)
  holds unchanged. A squash or rebase merge leaves `HEAD` outside `origin/main`: still parks
  (Notes) (C22.3).
- **P2, `driver/github.py` `step_prs()`.** Today it lists open pull requests only
  (`driver/github.py:108-131`, `--state open`); with none, `once.outcome`
  (`driver/once.py:86-89`) parks "the session ended with no pull request and no PARK line".
  After the fix, when no open pull request is the step's, `step_prs` reads the merged ones once
  more (`gh pr list --state merged --author @me --json number,headRefName,url,mergedAt`) and
  keeps a step's branch merged at or after the session's start: a
  branch such as `day-21/spec` matches every spec-change PR of a Day (`driver/decide.py:30-34`),
  and Day 21 had two. The start reaches it as a new last parameter, `since=None`, of
  `once.outcome` and of `step_prs`. `runlog.start` returns the `at` of the start record it
  writes, `once.begin` keeps it as `record["at"]`, and the three callers of `outcome` pass
  `since=record.get("at")`: `driver/once.py:915` (the usage-limit resume), `driver/once.py:940`
  (`one_session`, the path of `--once` and `on`) and `driver/loop.py:102` (`fix`). With `since`
  `None` no merged pull request is read, so
  `test_once_outcome.py`'s frozen six-argument calls stand. The fake `gh` of
  `driver/tests/test_github.py` (`FAKE`, used by 47 test files) honours `--state`: an entry is
  listed when its `state` (`OPEN` when it has none) is the state asked, case ignored, and a
  call with no `--state` lists every entry, as today. The fake's edit is written with C22.4's
  and C22.5's tests, before `seen-red.py`: today's fake lists #5 whatever its state, and their
  Red today lines assume the edit. The outcome is `opened: #N from \`<branch>\``, as for an open one, and
  `loop.steps` sends a merged pull request straight to `wait_merge`, skipping `wait_pr` and the
  review: `gh pr checks` can still say `pending` on a merged pull request (#380 here, Notes), and
  `wait_pr`'s pending has no bound (`driver/loop.py:107-149`, the fall-through to its `sleep`). `wait_merge` then records the
  merge and pulls `main` as after any merge (C22.4, C22.5).
- **P8, `driver/loop.py` `wait_merge`.** Today its `read()` checks the human-only paths
  (`driver/loop.py:355`) before the pull request's state (`driver/loop.py:363`, `378-381`), so a
  pull request already merged or closed that touches a human-only path parks "touches…" and
  `main` is not pulled. After the fix the state comes first (C22.6).

### Track B — every container named, bounded and halted (P3, P4)
Two pull requests: B1 names, records and bounds the helper containers (C22.7–C22.11), B2 makes
`halt` kill them and kill before it reports (C22.12, C22.13). Together they touch more than ten
files, and B2 needs B1's record files.
- **Where the driver runs `docker run` today** (researched 2026-12-14, Notes): the session, the
  reviewer and the auditor (`driver/box.py:15-36`, named `driver-<session>`, bounded by the
  session limit); the probe (`driver/box.py:38-44`, named `driver-probe-<session>`, no bound);
  the boxed `spec-drift.py` (`driver/preflight.py:53-110`, `drift_in_box` and `run_drift`, no name, no bound); boxed git
  (`driver/boxgit.py:41-60`, no name, no bound); the image's `claude` (`driver/preflight.py:225-227`,
  run by `driver/livecheck.py:18` and by `preflight.cli_lines`, `driver/preflight.py:205`
  `--version` and `:216` `--help`; no name, no bound). `docker kill` (`driver/once.py:226`) has
  no bound.
- **Names.** The probe keeps its name, `driver-probe-<session>`. Each other container the
  driver starts but the session's is named `driver-<kind>-<suffix>`, `<kind>` one of `drift`,
  `git`, `claude`, `<suffix>` from `containers.suffix()` (`secrets.token_hex(6)`), never from
  `uuid.uuid4`: tests patch `uuid.uuid4` with a list to give each session its uuid in turn
  (`driver/tests/test_reach_check.py:184`, `driver/tests/test_review_loop.py:624`), and a helper
  drawing from it first would shift every session's uuid. Each, the probe included, is recorded
  while it runs as an empty file `<state>/containers/<name>`, removed when it ends (C22.7).
  `boxgit.prefix` keeps C21.2's tuple; the helper that runs a boxed command puts `--name <name>`
  after its `run --rm`, so each boxed git command gets its own name, and every caller that runs
  `[*git, *args]` itself today runs it through that helper. The constants and
  the one helper that names, records, bounds and kills live in a new `driver/containers.py`,
  standard library only and importing no other driver module, so that `boxgit`, `preflight`,
  `box`, `livecheck`, `once` and `switches` all use it without a cycle: `DRIFT_SECONDS = 900`,
  `BOUND_SECONDS = 120`, `KILL_SECONDS = 10`. The state folder reaches it through
  `boxgit.held` (a keyword `state=None`, so C21.2's five-argument calls stand), whose callers
  pass it: `driver/once.py:461` (`args.state`; it holds the box for every `--once` and `on`
  run, where a real run's helpers start), `driver/switches.py:154` (halt's `state`) and
  `run-steps.py:183`; and through `image_claude(docker, image, state=None)`, whose callers
  `driver/once.py:387`, `driver/once.py:775`, `driver/review.py:134`, `driver/audit.py:111` and
  `driver/loop.py:561` pass it. `image_claude` returns its command with `--name
  driver-claude-<suffix>` after `run --rm`, and `livecheck.version` and `preflight.cli_lines`
  run a command that has `--name` through `containers.run`, which reads the name from it and
  the state folder from a module dict keyed by the name: `held(state=)` keeps the state in
  `Box`, and `preflight.image_claude` (preflight imports `boxgit` already) puts `state or
  boxgit.current.state` into `containers`' dict under the name it gives (`livecheck`'s
  docstring, "imports only the standard library and driver.preflight", changes with it). A
  command with no `--name` (the PC's `claude`, the unboxed `spec-drift.py`) runs as today,
  `subprocess.run(cmd, check=False, **CLI)`, with no bound: C22.22 freezes
  `driver/tests/test_preflight.py:323-330` and `driver/tests/test_dry_run.py:224-232`, which
  record it through a patched `subprocess.run`. With no state folder nothing is recorded, and the name and the bound still apply.
- **The image's `claude` is named too** (`driver-claude-<suffix>`, 120 s): N56 says every
  container. Its runs are recorded by the fake `docker`, so three tests' expected lists gain
  `--name` or the two names: `driver/tests/test_box_session.py:176` (C10.15, C11.1; it leaves the
  freeze, C22.22), `driver/tests/test_reach_check.py:135` (C10.11) and
  `driver/tests/test_box_preflight.py:158-159` (C10.9). Two more tests count the names the fake
  `docker` saw, and a helper's name would be counted as a session's: in
  `test_reach_check.ReachCheckTest.test_on_checks_before_each_step` (C10.13,
  `driver/tests/test_reach_check.py:190-192`) the sessions' sum leaves out the names
  `driver-drift-`, `driver-git-` and `driver-claude-`, and in
  `test_review_loop.ReviewBoxTest.test_reviewer_in_the_container` (C12.19,
  `driver/tests/test_review_loop.py:627`) the filter that leaves out `-probe-` leaves those three
  out too (C22.18's subclass of `ReviewBoxTest` inherits that test, and its edit). The wording
  of those criteria stays true (one run named `driver-<uuid>`; the image's
  `claude --version` and `--help` read; the reviewer's run has its own name), so no
  `Replaces:`; Track B1 lists each edited line in its PR. The shared fake
  `driver/tests/fake_docker.py` (used by nine test files) answers every `kill` with one
  `spec["kill"]`: B1 adds only a `kill` answer per name (the old key the default), which C22.11
  and C22.12 use; the runs that wait until killed use its `until_kill`
  (`driver/tests/fake_docker.py:16-18`).
- **Bounds.** `scripts/spec-drift.py` in the box: 900 s; each other named container: 120 s;
  `docker kill`: 10 s. The run is a `Popen` killed by name and then waited, as
  `end_container` does (`driver/once.py:229`), never `subprocess.run(timeout=)` alone: its
  timeout ends the client and leaves the container running (Assumed, Notes). On a bound run out,
  the driver kills the container by name and parks with a line that names it (C22.8 to C22.11).
- **P3, `halt` (`driver/switches.py:23-56`).** Today it kills the lock's process tree, reports,
  then kills the container the run log names. After the fix it also kills each container named
  in `<state>/containers/`, and removes each file whose container is gone. With no file there
  it calls no `docker` at all, as today (C10.21 holds) (C22.12).
- **P4, the order.** `halt` kills every container first and reports after, once
  (`driver/switches.py:41`, `46` today report first); its `issues.close` gets `timeout=10`, as
  `once.stop_session` already passes (C22.13).

### Track C — five small faults (P5, P6, P7, P9, P10)
- **P5, `driver/stream.py:18` and `driver/once.py:76`.** `str.splitlines()` splits on U+2028,
  U+2029 and U+0085 too, which JSON allows raw inside a string: the result line breaks and fails
  to parse, the step parks "ended without a result", and its cost is lost; `once.py:76` cuts a
  PARK line at the same characters. Both split on `"\n"` only, as `driver/once.py:834` already
  does for transcripts (C22.14, C22.15).
- **P6, `driver/hooks/guard.py:66-73` `names_folder`.** The pattern has a right boundary
  (`(?![\w.-])`) and no left one, so in the box, where the driver's folder is `/driver`
  (`driver/settings.py:32`), `pytest tests/driver/test_x.py` or `cd src/driver` is refused as
  "the driver's folder". After the fix the pattern starts with `(?<![\w.~-])`; the right
  boundary keeps its text, which `specs/breaks/day-03.json`'s break finds (C22.16, C22.17).
- **P7, `driver/review.py` `run()`.** A pull request found open at a run's start goes to the
  reviewer through `wait_found` (`driver/loop.py:63-69`, `685-687`), which never calls
  `once.reached`, where `<state>/refusals` and `<state>/claude` are made
  (`driver/once.py:721-722`); boxed, `box.command` mounts both (`driver/box.py:30-31`). After the
  fix `review.run`, boxed, makes them first, as `driver/audit.py:134-136` does (C22.18).
- **P9, `driver/lock.py:239-243` `release`.** `os.remove` raises `PermissionError` on Windows
  while `status --watch` holds the lock open, and `release` runs in `once.run`'s `finally`
  (`driver/once.py:494`). After the fix it retries as `replace` does (`driver/lock.py:84-94`,
  `REPLACE_TRIES`, `REPLACE_PAUSE`), and after the last try leaves the lock, which the next
  start's takeover handles (C07.6). The line `if held is not None and held[0] == os.getpid():`,
  which `specs/breaks/day-03.json` finds, stays (C22.19).
- **P10, `driver/once.py:420-437` `url_of` and `own_repository`.** The two origins are compared
  as exact text, so `…/o/r.git` against `…/o/r`, ssh against https, a trailing `/`, a user in
  the URL or the host's case is not seen as one repository. After the fix `url_of` normalises
  both sides: whitespace stripped; for `scheme://[user@]host[:port]/path` and for the scp form
  `[user@]host:path` (a host longer than one letter, so `C:/…` stays a path), the scheme, user
  and port dropped and the host lowercased, so `https://`, `ssh://` and `git@host:` of one host
  and path are one repository; a trailing `/`, then `.git`, then `/` stripped; the path
  lowercased for `github.com` only; a local path and `file://` as today. The comparison line
  `url == remote_url(home)`, which `specs/breaks/day-13.json` finds, stays (C22.20, C22.21).

### The freeze moves
C21.7 freezes four files this Day edits: `driver/box.py`, `driver/livecheck.py`,
`driver/lock.py`, `driver/stream.py`, and the folder `driver/hooks`. C22.22 replaces it:
everything it freezes but those five, since `7cf5924` as before. Its frozen test files stay
frozen: every new test of this Day goes in a new file (Tracks). It is proved and ticked in this
spec-change PR.

### Recorded breaks this Day moves
`break.py` needs its find-text exactly once in the file. These recorded breaks find a text this
Day rewrites, or would write a second time; the track named either leaves the text once and as
it is, or records the break again with `break.py --record`, its find made unique, and says which
in its PR:
- **Track A**, `driver/tree.py`: Day 06's "to_main no longer stops on a branch of the step"
  (`if step.kind == "step" and any(_is_branch_of(step, name) for`), which C22.3 rewrites; Day
  07's four breaks that find `commands = [["fetch", "origin"]]` and the two that find
  `capture_output=True, env=env)`, which C22.3's second fetch and its `merge-base` calls would
  write again (and Track B1 next, when the git runs go through the helper).
- **Track A**, `driver/github.py`: Day 04's "step_prs asks for another author than @me"
  (`"@me",`) and "step_prs keeps every open PR of the author" (`if _is_branch_of(classified,
  pr["headRefName"])`), and Day 07's "the read not limited to @me" (`"--author", "@me",
  "--limit", "100", "--json", "number"]`), which the merged read's call would write a second
  time.
- **Track B1**, `driver/once.py`: Day 10's "the PC's claude checked in place of the image's"
  (`cli_lines("the image's claude", image_claude(args.docker, im…`, `driver/once.py:387`) and
  "the start line's claude read from the PC, not the image" (`        version =
  livecheck.version(*image_claude(args.docker, image))`, `driver/once.py:775`), whose calls gain
  the state argument: recorded again.
- **Track B1**, `driver/box.py`: Day 10's "a probe that printed too few lines believed" (`if
  done.returncode != 0 or not shaped:`, `driver/box.py:51`), after the probe's `subprocess.run`
  that B1 replaces: stays or recorded again.
- **Track B1**, `driver/review.py`: Day 12's "C12.7 a failing git read as its output" (`if
  done.returncode != 0:`), when the reviewer's git read goes through the helper.
- **Track B2**, `driver/switches.py`: Day 10's "halt said a container already gone" (`if "No
  such container" in done.stderr:`), which the loop over `<state>/containers/` would write a
  second time; and the two texts C22.13 names.
- **Track C**, `driver/lock.py`: Day 07's "one try at the replace" (`for _ in
  range(REPLACE_TRIES):`), which C22.19's retry in `release` would write a second time.
- **Track C**, `driver/once.py`: Day 13's "origin read as a URL" (`text in ("", "origin")`,
  `driver/once.py:423`), in the `url_of` C22.20 rewrites: stays or recorded again.

## Out of scope
- H21.1, a boxed check of the token before a step — Day 23 (Hand-off H22.1).
- `once.stop_session` reports before it ends the container (`driver/once.py:123-155`); N56 names
  `halt`. Its boxed git reads are bounded at 120 s by Track B and its `gh` writes at 10 s
  already — a known limit (Notes).
- `\x0b`, `\x0c` and `\x1c`-`\x1e` in a result line: `json.loads` refuses them raw and both
  Python's and Node's JSON writers escape them (Assumed), so no result can hold them raw.
- The guard on `${X}/driver` or `"$HOME"/driver`: still refused, the cautious side.
- A `www.` host, or another alias of a host, in P10 (the scheme and port are dropped, so `http`
  against `https` is one repository).
- A session that merges its own pull request: the guard refuses `gh pr merge` (P63), and who
  merged is not read.
- A bound on the PC's own `claude --version` and `--help` and the unboxed `spec-drift.py`: they
  start no container, and frozen tests record them through `subprocess.run` (Track B).
- Labels on containers, or `docker ps` at a halt: a crashed driver's orphaned helper is the
  maintainer's to kill, as today.

## Tracks

| Track | Owner | Work |
|---|---|---|
| A | implementer | C22.1–C22.6: P1, P2, P8 in `driver/once.py`, `driver/loop.py`, `driver/github.py`, `driver/tree.py`, and the fake `gh` in `driver/tests/test_github.py` |
| B1 | implementer | C22.7–C22.11: P3's names and bounds in a new `driver/containers.py`, `driver/box.py`, `driver/boxgit.py`, `driver/preflight.py`, `driver/livecheck.py`, `driver/once.py`, `driver/tree.py`, `driver/review.py`, `driver/audit.py`, `driver/loop.py`, `run-steps.py`, and the five tests named in Track B |
| B2 | implementer | C22.12, C22.13: P3's halt and P4 in `driver/switches.py` |
| C | implementer | C22.14–C22.21: P5, P6, P7, P9, P10 in `driver/stream.py`, `driver/once.py`, `driver/hooks/guard.py`, `driver/review.py`, `driver/lock.py` |

B1 runs after A merged, B2 after B1, C after B2: B1 rewrites the git calls A's `tree.py` change
makes, B2 reads B1's record files, and A, B1 and C all touch `driver/once.py`. C22.22 holds
today's code and is proved and ticked in this spec-change PR. Every `new` criterion names its
break, and its track records it with `break.py --record` (D15.33). Every new test goes in a new
file: C21.7's frozen tests, C22.22's now, and C12.20's rule (no new test in
`test_merge_wait.py`, `test_on.py`, `test_gated_merge.py`, `test_wait.py`,
`test_runlog_fix.py`) leave no older file open to most of them. Every new test compares one
tuple or list through `test_review_loop.same()`, which prints `differs: <places>` and never
unittest's `[N chars]`, which `break.py` refuses: so each Red today below is what `seen-red.py`
prints, the `differs:` line or the error raised, followed by today's value where it helps. A
helper's name is compared with `containers.suffix` patched to return `U`, a session's with
`uuid.uuid4` patched. Where a test both calls a new signature (`held(state=)`, `image_claude`
with three arguments) and patches `driver.containers`, the call's `with` comes first, so its
Red today is the `TypeError` written, not the patch's `ModuleNotFoundError`.

No image rebuild: the container gets `driver/hooks` and `driver/rules` as read-only mounts
(`driver/box.py:27-28`) and the Dockerfile copies no driver code.

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [x] C22.1 **new** — `--once` decides from the drift read after the tree moved. A planted
      project whose `main` says "Day 01: read the spec against the code, then the spec-change
      PR", checked out on `day-00/close-the-day`, whose `origin/main` has a merge after which
      its `spec-drift.py` says `DASHED` ("Day 01 Track A: C01.1–C01.3"), with a fake session
      that opens #5 from `day-01/track-a-x`: `--once` gives
      `(0, "opened: #5 from \`day-01/track-a-x\`", ["Day 01 Track A: C01.1–C01.3"], "main")`
      (exit, last stdout line, the sentences the session's prompt was given, the branch after).
      Red today: `differs: 0, 1, 2`, today `(1, "park: the session ended with no pull request
      and no PARK line (session \`<uuid>\`)", ["Day 01: read the spec against the code, then the
      spec-change PR"], "main")`: the prompt carries the drift read before the move.
      Test: `MovedDriftTest.test_step_read_from_moved_main` (new
      `driver/tests/test_moved_drift.py`).
      Its break: the second `kit_lines` read in `ready()` replaced by `pass` → the sentence is
      the spec-change step's again.
      Plan: N55 "a step is decided from the spec as it stands on main once the tree has moved there"
      Evidence: `MovedDriftTest.test_step_read_from_moved_main` passes on `main` at `78f3c55` (#382); seen red at Track A's start with the spec's reason.
      broken: C22.1 the second kit_lines read in ready() left out → AssertionError: differs: 0, 1, 2

- [x] C22.2 **new** — `on` reads the escapes of its first step from the moved spec too. The same
      project at level 2 (set up as `test_escape.py`'s cases are, in the new file), whose local
      `spec-drift.py` lists Day 00 as `{"day": 0, "status": "open", …}` and whose `origin/main`'s
      lists it `done`, 0 in `order` in both (the kit's JSON gives a Day as a number); `on` with
      `steps_per_night` 1 and a spy on `driver.once.run_session` that reads the switch log when
      the step's session starts: `([0], ["Day 01 Track A: C01.1–C01.3"])` (the `day` of each
      `escapes` line written before the session, the sentences the session's prompt was given).
      Red today: `differs: 0, 1`, today `([], ["Day 01: read the spec against the code, then
      the spec-change PR"])`: `loop.steps` reads the escapes on `preflight`'s drift
      (`driver/loop.py:557`, `622`) before `ready()` moves the tree.
      Test: `MovedDriftTest.test_on_reads_moved_escapes`.
      Its break: the second `read_escapes` in `loop.steps`, on `step.drift`, deleted →
      `differs: 0` (C22.1's fix keeps the sentence).
      Plan: N55 "a step is decided from the spec as it stands on main once the tree has moved there"
      Evidence: `MovedDriftTest.test_on_reads_moved_escapes` passes on `main` at `78f3c55` (#382); seen red at Track A's start with the spec's reason.
      broken: C22.2 the second read_escapes in loop.steps deleted → AssertionError: differs: 0

- [x] C22.3 **new** — A checkout left on a step's branch that GitHub merged moves to `main`. The
      planted project checked out on `day-01/track-a-x` with one commit of its own; on its
      origin, that branch merged into `main` with `--no-ff`, after which `spec-drift.py` says
      "Day 01 Track B: C01.5"; a fake session that opens #6 from `day-01/track-b-x`: `--once`
      gives `(0, "opened: #6 from \`day-01/track-b-x\`", ["Day 01 Track B: C01.5"], "main")`.
      `test_tree.py`'s subtest "branch of the step" still records no git command (C22.22's
      freeze keeps that file), and `test_park_body.py`'s `test_branch_of_the_step` still parks.
      Red today: `differs: 0, 1, 2, 3`, today `(1, "park: the project is on day-01/track-a-x, not
      on main", [], "day-01/track-a-x")` from `driver/decide.py:50`, no session started.
      Test: `MovedDriftTest.test_merged_branch_moves_to_main`.
      Its break: the `merge-base --is-ancestor HEAD origin/main` check made to exit 1 always
      (its `0` compared with `-1`) → `differs: 0, 1, 2, 3` again.
      Plan: N55 "a step is decided from the spec as it stands on main once the tree has moved there"
      Evidence: `MovedDriftTest.test_merged_branch_moves_to_main` passes on `main` at `78f3c55` (#382); seen red at Track A's start with the spec's reason.
      broken: C22.3 the merge-base against origin/main made to fail always → AssertionError: differs: 0, 1, 2, 3

- [x] C22.4 **new** — A pull request merged before the session ends is the session's.
      `once.outcome` on a session that printed a result and no PARK line, with the fake `gh`
      listing #5 from `day-01/track-a-x` as, in turn, MERGED at or after the run log's start
      `at`, OPEN, CLOSED (not merged), and MERGED before the start `at`: `[("opened: #5 from
      \`day-01/track-a-x\`", 0), ("opened: #5 from \`day-01/track-a-x\`", 0), (<the no-PR
      park>, 1), (<the no-PR park>, 1)]`, the no-PR park being "park: the session ended with no
      pull request and no PARK line (session \`S\`)", `outcome` called with `since` the start
      `at`. The fake `gh` of `test_github.FAKE` honours `--state` (Track A). `gh pr list` is
      called with `--state merged` only when no open pull request is the step's (C04.7's one
      call stands).
      Red today: `TypeError: outcome() got an unexpected keyword argument 'since'`; with the
      parameter and no merged read, `differs: 0`.
      Test: `OutcomeMergedTest.test_merged_before_end` (new `driver/tests/test_merged_outcome.py`).
      Its break: the second call's `--state merged` changed to `--state open` → `differs: 0`.
      Plan: N57 "a pull request merged before its session ends is that session's pull request"
      Evidence: `OutcomeMergedTest.test_merged_before_end` passes on `main` at `78f3c55` (#382); seen red at Track A's start with the spec's reason.
      broken: C22.4 the merged read asks for open pull requests → AssertionError: differs: 0

- [x] C22.5 **new** — `on` takes a merged pull request to `wait_merge`. `on` with
      `steps_per_night` 1, a fake session whose #5 the fake `gh` shows MERGED when the session
      ends (and `main` moved on its origin by that merge): `(0, "on: 1 steps, the night's
      count", 0, 0, True)`: the exit, the last line, the `gh pr checks` calls, the reviewer
      sessions started (with `review` on), local `main` equal to `origin/main` after. Red today:
      `differs: 0, 1, 4`, today `(1, "park: the session ended with no pull request and no PARK
      line (session \`<uuid>\`)", 0, 0, False)`.
      Test: `MergedLoopTest.test_merged_goes_to_wait_merge` (in
      `driver/tests/test_merged_outcome.py`).
      Its break: the merged outcome sent to `wait_pr` as an open one → `gh pr checks` called,
      `differs: 2` at least.
      Plan: N57 "a pull request merged before its session ends is that session's pull request"
      Evidence: `MergedLoopTest.test_merged_goes_to_wait_merge` passes on `main` at `78f3c55` (#382); seen red at Track A's start with the spec's reason.
      broken: C22.5 the merged outcome sent to the checks wait as an open one → AssertionError: differs: 2

- [x] C22.6 **new** — `wait_merge` reads the pull request's state before its paths. Its
      `read()`, with `human_only` `["plan.md"]`, on views of #12: MERGED touching `plan.md`, OPEN
      touching `plan.md` (the paths still read for an open one), CLOSED touching `plan.md` →
      `[((None, 0), True), (("park: #12 touches plan.md", 1), False), (("park: #12 was closed
      without a merge", 1), False)]` (the line and code, `main` pulled). Red today: `differs: 0,
      2`, today the first and third are `(("park: #12 touches plan.md", 1), False)`.
      Test: `StateBeforePathsTest.test_state_before_paths` (new `driver/tests/test_merge_state.py`;
      run alone: a subclass of `MergeWaitTest` would inherit its twelve tests).
      Its break: the human-only check moved back above the state's read → `differs: 0, 2`. The texts `specs/breaks/day-06.json`, `day-13.json` and
      `day-20.json` find in `driver/loop.py` stay.
      Plan: P64 "whether a PR merged is read from GitHub, not from the log"
      Evidence: `StateBeforePathsTest.test_state_before_paths` passes on `main` at `78f3c55` (#382); seen red at Track A's start with the spec's reason.
      broken: C22.6 the human-only check moved back above the state's read → AssertionError: differs: 0, 2

- [x] C22.7 **new** — Each helper container is named and recorded while it runs. Inside
      `boxgit.held(<the fake docker>, "img:1", <secrets>, <project>, <home>, state=<state>)`, with
      `containers.suffix` patched to return `U`, `preflight.run_drift(project)` then
      `boxgit.read(project, "status", "--porcelain")`: the fake `docker`'s two `run`s carry
      `--name` `driver-drift-U` and `driver-git-U`, each right after `run --rm`; while each runs,
      `<state>/containers/<its name>` exists, and after both none does; and a boxed `--once`
      (its box held at `driver/once.py:461`, which passes `state=args.state`) leaves
      `<state>/containers/driver-drift-U` while its drift runs: `(("driver-drift-U",
      "driver-git-U"), (True, True), [], True)`. Red today: `TypeError: held() got an unexpected keyword
      argument 'state'`.
      Test: `HelperNameTest.test_helpers_named` (new `driver/tests/test_box_helpers.py`).
      Its breaks: the `--name` insertion removed from `containers.py`'s helper → `differs: 0, 1,
      3`; `state=args.state` dropped at `driver/once.py:461` → `differs: 3`.
      Plan: N56 "each named and bounded by a timeout"
      Evidence: `HelperNameTest.test_helpers_named` passes on `main` at `78f3c55` (#383); seen red at Track B1's start with the spec's reason.
      broken: C22.7 the --name insertion removed from the helper → AssertionError: differs: 0, 1, 3
      broken: C22.7 the --once box held with no state → AssertionError: differs: 3

- [x] C22.8 **new** — The boxed `spec-drift.py` is bounded at 900 s. `(containers.DRIFT_SECONDS,
      containers.BOUND_SECONDS, containers.KILL_SECONDS) == (900, 120, 10)`; and with
      `DRIFT_SECONDS` patched to 1 and a fake drift run that waits until it is killed (it would
      give up at 30 s): `kit_lines(project)`'s line is "cannot read the project:
      scripts/spec-drift.py in \`driver-drift-U\` ran past 1 s, killed", `docker kill
      driver-drift-U` was called, the record file not there after, under 20 s: `(<the line>,
      True, False, True)`. Red today: `ModuleNotFoundError: No module named 'driver.containers'`,
      inside the test (imported there with `importlib.import_module`, as C21.2's tests do,
      D20.13).
      Test: `HelperBoundTest.test_drift_bounded`.
      Its break: the helper's `kill` call after the bound deleted → the kill is not called and
      the run waits the fake's 30 s (`differs:` names 1 and 3).
      Plan: N56 "each named and bounded by a timeout"
      Evidence: `HelperBoundTest.test_drift_bounded` passes on `main` at `78f3c55` (#383); seen red at Track B1's start with the spec's reason.
      broken: C22.8 the kill after the bound deleted → AssertionError: differs: 1, 2

- [x] C22.9 **new** — Each boxed git command is bounded at 120 s. With `BOUND_SECONDS` patched to
      1 and a fake git run that waits until killed: `boxgit.read(project, "status")` gives
      `(None, True, False, True)` (its output, `docker kill driver-git-U` called, the record file
      there after, under 20 s). Red today: `ModuleNotFoundError: No module named
      'driver.containers'`, from the patch.
      Test: `HelperBoundTest.test_git_bounded`.
      Its break: the bound passed as `None` in `boxgit.read` → the run waits 30 s: `differs: 1,
      3`.
      Plan: N56 "each named and bounded by a timeout"
      Evidence: `HelperBoundTest.test_git_bounded` passes on `main` at `78f3c55` (#383); seen red at Track B1's start with the spec's reason.
      broken: C22.9 the boxed git read given no bound → AssertionError: differs: 1, 3

- [x] C22.10 **new** — The probe and the image's `claude` are bounded at 120 s. With
      `BOUND_SECONDS` patched to 1: `livecheck.version(*preflight.image_claude(<docker>,
      "img:1", <state>))`, its run waiting until killed, gives `("", "driver-claude-U", True,
      True)` (the version, the run's `--name`, the kill called, under 20 s); `box.reach(...)`
      with session `s1`, its probe waiting until killed, gives `("cannot start: the session's
      container cannot run the probe: ran past 1 s", True, True)` (the line, `docker kill
      driver-probe-s1` called, under 20 s). Red today, in both tests: `ModuleNotFoundError: No
      module named 'driver.containers'`, from the patch.
      Test: `ShortBoundTest.test_image_claude_named_and_bounded`, `ShortBoundTest.test_probe_bounded`.
      Its break: `--name` dropped from `image_claude`'s run → `differs: 1`.
      Plan: N56 "each named and bounded by a timeout"
      Evidence: `ShortBoundTest.test_image_claude_named_and_bounded` and `ShortBoundTest.test_probe_bounded` pass on `main` at `78f3c55` (#383); seen red at Track B1's start with the spec's reason.
      broken: C22.10 the image's claude run with no name → AssertionError: differs: 1, 2, 3

- [x] C22.11 **new** — `docker kill` is bounded at 10 s. `once.kill_container(<docker>,
      "driver-s1")`, with a fake `kill` that hangs 30 s and `KILL_SECONDS` patched to 1, returns
      in under 10 s: `(True,)`. Red today: `ModuleNotFoundError: No module named
      'driver.containers'`, from the patch. And `run-steps.py halt`, with the run log naming a
      live container `driver-s1` whose kill hangs 30 s, gives `(["halt: set; could not kill
      container \`driver-s1\`: docker kill ran past 10 s", "halt: set; no driver is running"],
      True)` (its stdout lines, under 25 s): no lock holder and no container killed, so the
      second line is printed as today (`driver/switches.py:54-55`). Red today: `differs: 0, 1`,
      today `(["halt: set; could not kill container \`driver-s1\`: docker exited 1", "halt:
      set; no driver is running"], False)` after 30.1 s.
      Test: `KillBoundTest.test_kill_bounded`, `KillBoundTest.test_halt_says_kill_hung`.
      Its break: the bounded wait in `kill_container` given no timeout → `differs: 0` in the
      first test.
      Plan: N56 "each named and bounded by a timeout"
      Evidence: `KillBoundTest.test_kill_bounded` and `KillBoundTest.test_halt_says_kill_hung` pass on `main` at `78f3c55` (#383); seen red at Track B1's start with the spec's reason.
      broken: C22.11 the wait on docker kill given no timeout → AssertionError: differs: 0

- [x] C22.12 **new** — `halt` kills a helper container that runs. Inside `boxgit.held(...,
      state=<state>)` as C22.7, `preflight.run_drift` running in a thread (its fake run waiting
      until killed), then `run-steps.py halt --state <state> --docker <the fake>`: `(True, True,
      True)`: `docker kill driver-drift-U` called, the line "halt: set; killed container
      \`driver-drift-U\`" in its stdout, `<state>/containers/` empty after. A record file left
      for a container that is gone (the fake's `kill` exits 1 with "No such container") is
      removed with no line. With no file there, `halt` calls no `docker` (C10.21 holds). Red
      today: `TypeError: held() got an unexpected keyword argument 'state'`; with the keyword
      and no loop, `differs: 0, 1, 2`, and `halt` prints "halt: set; no driver is running".
      Test: `HaltHelperTest.test_halt_kills_a_helper` (in `driver/tests/test_box_helpers.py`).
      Its break: the loop over `<state>/containers/` in `switches.halt` deleted → `differs: 0,
      1, 2`.
      Plan: N56 "halt stops every container the driver started"
      Evidence: `HaltHelperTest.test_halt_kills_a_helper` passes on `main` at `78f3c55` (#384); seen red at Track B2's start with the spec's second Red today, `differs: 0, 1, 2`: its first, the `TypeError` on `held(state=)`, was gone at `fdcb529`, Track B1 having given `held` the keyword (Notes).
      broken: C22.12 halt's loop over <state>/containers/ deleted → AssertionError: differs: 0, 1, 2

- [x] C22.13 **new** — `halt` kills before it reports. A live lock holder, a run log whose live
      session `s1` runs in `driver-s1` with the session's pid inside the lock holder's tree (or
      `halt` would print a "killed session" line of its own), the run's issue #4: `halt` gives
      `([<the lock's kill line, as today>, "halt: set; killed container \`driver-s1\` of session
      \`s1\`", "halt: reported on #4"], 10)` (its stdout lines, the `timeout` of its
      `issues.close` call). Red today: `differs: 0, 1`, today the report's line second and the
      container's third, and `issues.close` called with no `timeout`.
      Test: `HaltOrderTest.test_halt_kills_before_it_reports` (new `driver/tests/test_halt_order.py`).
      Its break: `_report` moved back above the container's kill → `differs: 0`.
      The text `if tried and kill_session(session, pid) and not reported:`, which
      `specs/breaks/day-07.json` finds, and `    if name and _kill_container(docker,
      container_session, name):` (`specs/breaks/day-10.json`) stay, or their breaks are recorded
      again in Track B2's PR.
      Plan: N56 "kills before it reports"
      Evidence: `HaltOrderTest.test_halt_kills_before_it_reports` passes on `main` at `78f3c55` (#384); seen red at Track B2's start with the spec's reason.
      broken: C22.13 the report moved back above the container's kill → AssertionError: differs: 0

- [x] C22.14 **new** — A result line holding U+2028 is read. `once` on a fake session whose
      result line holds U+2028 raw (the result `"done\u2028line two"` in Python's notation, the
      character not escaped in the JSON), cost 0.42, that opens #5: `(0, "opened: #5 from
      \`day-01/track-a-x\`", 0.42)` (exit, line, the run log's `cost`); and `stream.result` keeps
      U+2028, U+2029 and U+0085 inside a result. Red today: `differs: 0, 1, 2`, today `(1, "park:
      the session ended without a result (exit 0; session \`<uuid>\`)", None)`.
      Test: `StreamSeparatorTest.test_once_reads_a_result_with_a_line_separator` (new
      `driver/tests/test_stream_separator.py`).
      Its break: `stream.py`'s split back to `splitlines()` → `differs: 0, 1, 2`.
      Plan: N31 "cost, session id and permission_denials are read from it"
      Evidence: `StreamSeparatorTest.test_once_reads_a_result_with_a_line_separator` passes on `main` at `78f3c55` (#385); seen red at Track C's start with the spec's reason.
      broken: C22.14 stream.py's split back to splitlines() → AssertionError: differs: 0, 1, 2

- [x] C22.15 **new** — A PARK line holding U+2028 is read whole. `once.outcome` on a result line
      written by `json.dumps` (U+2028 escaped as `\u2028` in the JSON, so `stream.py` reads it
      today) whose result is `"Worked.\nPARK: needs the maintainer\u2028to choose"` (Python's
      notation), the fake `gh` listing no pull request: `("park: the session parked: needs the
      maintainer\u2028to choose (session \`S\`)", 1)`. Red today: `differs: 0`, today the no-PR
      park, `once.py:76` cutting the PARK line at U+2028.
      Test: `StreamSeparatorTest.test_park_line_keeps_a_line_separator`.
      Its break: `once.py:76`'s split back to `splitlines()` → `differs: 0`.
      Plan: N31 "cost, session id and permission_denials are read from it"
      Evidence: `StreamSeparatorTest.test_park_line_keeps_a_line_separator` passes on `main` at `78f3c55` (#385); seen red at Track C's start with the spec's reason.
      broken: C22.15 once.py's PARK split back to splitlines() → AssertionError: differs: 0

- [x] C22.16 **new** — The box's guard passes a project's own `driver` folders.
      `guard.names_folder("/driver", c)` for `pytest tests/driver/test_x.py`, `cd src/driver`,
      `ls ./driver`, `cat my/driver/a.py`, `ls ~/driver` → `(False,) * 5`. Red today: `differs:
      0, 1, 2, 3, 4`, today `(True,) * 5`.
      Test: `GuardBoxFolderTest.test_project_driver_folders_pass` (new
      `driver/tests/test_guard_box.py`, loading `driver/hooks/guard.py` with `driver/hooks` on
      `sys.path`).
      Its break: the left boundary `(?<![\w.~-])` dropped → `differs: 0, 1, 2, 3, 4`.
      Plan: none — the guard's own fault: it refused a project's paths, which no commitment names
      Evidence: `GuardBoxFolderTest.test_project_driver_folders_pass` passes on `main` at `78f3c55` (#385); seen red at Track C's start with the spec's reason.
      broken: C22.16 the guard's left boundary dropped → AssertionError: differs: 0, 1, 2, 3, 4

- [x] C22.17 **hold** — The box's guard still refuses the driver's folder. `names_folder("/driver",
      c)` for `cat /driver/hooks/guard.py`, `ls /driver`, `cd /driver && ls`, `x=/driver/rules`,
      `cat "/driver/state"`, `ls '/driver'`, `a;cat /driver/x`, `ls<tab>/driver`, `ls
      \driver\hooks` → `(True,) * 9`.
      Test: `GuardBoxFolderTest.test_box_driver_folder_refused`.
      Its break: the pattern built from `re.escape(form + "#")` → `differs: 0, 1, 2, 3, 4, 5, 6,
      7, 8`.
      Plan: none — keeps C22.16's fix from opening the driver's folder; the guard's rule predates the plan's IDs
      Evidence: `GuardBoxFolderTest.test_box_driver_folder_refused` passes on `main` at `78f3c55` (#385); a hold, true before Track C too; its break recorded in #385.
      broken: C22.17 the guard's pattern built from re.escape(form + "#") → AssertionError: differs: 0, 1, 2, 3, 4, 5, 6, 7, 8

- [x] C22.18 **new** — The reviewer of a pull request found open at a run's start has its folders.
      A subclass of `ReviewBoxTest` (`driver/tests/test_review_loop.py:590`) in a new file, the
      reviewer's answer `BLOCKER_ONLY`, a spy on `driver.once.run_session`: at the reviewer's
      start `<state>/refusals` and `<state>/claude` exist: `[(True, True)]`. Red today: `differs:
      0`, today `[(False, False)]`. It inherits `test_reviewer_in_the_container`, edited in Track
      B1 (Track B).
      Test: `ReviewFoundBoxTest.test_reviewer_folders_exist_at_start` (new
      `driver/tests/test_review_folders.py`).
      Its break: the `makedirs` in `review.run` deleted → `differs: 0`.
      Plan: N05 "<state>/refusals and a Claude Code config folder writable"
      Evidence: `ReviewFoundBoxTest.test_reviewer_folders_exist_at_start` passes on `main` at `78f3c55` (#385); seen red at Track C's start with the spec's reason.
      broken: C22.18 the makedirs in review.run deleted → AssertionError: differs: 0

- [x] C22.19 **new** — `lock.release` retries while the lock file is open. With `os.remove`
      raising `PermissionError` once, then working, and with it raising every time: `((None,
      False, 2), (None, True, lock.REPLACE_TRIES))` (each: what it raised, the lock file left, the
      calls). Red today: `differs: 0, 1`, today `(("PermissionError", True, 1),
      ("PermissionError", True, 1))`.
      Test: `ReleaseRetryTest.test_release_retries_while_the_lock_is_open` (new
      `driver/tests/test_lock_release.py`).
      Its break: the retry loop's count set to 1 → `differs: 0, 1`. The line `if held is not
      None and held[0] == os.getpid():` (`specs/breaks/day-03.json`) stays.
      Plan: none — Windows' open file: no commitment names the lock's release
      Evidence: `ReleaseRetryTest.test_release_retries_while_the_lock_is_open` passes on `main` at `78f3c55` (#385); seen red at Track C's start with the spec's reason.
      broken: C22.19 release's retry count set to 1 → AssertionError: differs: 0, 1

- [x] C22.20 **new** — The driver's own repository is seen however its origin is spelled. In real
      git folders (`git init`, `git remote add origin`), the driver's origin
      `https://github.com/o/r` and the project's in turn `https://github.com/o/r.git`,
      `https://github.com/o/r/`, `https://GitHub.com/o/r`, `git@github.com:o/r.git`,
      `ssh://git@github.com/o/r.git`, `https://user@github.com/o/r`, `https://github.com/O/R`:
      `once.own_repository` → `(True,) * 7`. Red today: `differs: 0, 1, 2, 3, 4, 5, 6`, today
      `(False,) * 7`.
      Test: `OwnRepositoryUrlTest.test_same_repository_spelled_differently` (new
      `driver/tests/test_own_repository_url.py`; `test_own_repository.py` exists and stays).
      Its break: `url_of` returns its text stripped only → `differs: 0, 1, 2, 3, 4, 5, 6`.
      Plan: P08 "the driver never drives its own repository"
      Evidence: `OwnRepositoryUrlTest.test_same_repository_spelled_differently` passes on `main` at `78f3c55` (#385); seen red at Track C's start with the spec's reason.
      broken: C22.20 url_of returns its text stripped only → AssertionError: differs: 0, 1, 2, 3, 4, 5, 6

- [x] C22.21 **hold** — Another repository is not refused. The same, with the project's origin
      `https://github.com/o/r2`, `https://github.com/p/r`, `https://gitlab.com/o/r`,
      `git@github.com:o/r2.git`, `https://github.com/o/r.git.bak` → `(False,) * 5`.
      Test: `OwnRepositoryUrlTest.test_other_repository_not_refused`.
      Its break: `url_of` returns `boxgit.repo(text)` (the owner and name only, any host) → the
      gitlab case is `True`: `differs: 2`.
      Plan: P08 "the driver never drives its own repository"
      Evidence: `OwnRepositoryUrlTest.test_other_repository_not_refused` passes on `main` at `78f3c55` (#385); a hold, true before Track C too; its break recorded in #385.
      broken: C22.21 url_of returns boxgit.repo(text), owner and name on any host → AssertionError: differs: 2

- [x] C22.22 **hold** — These files stay unchanged since `7cf5924`: `driver/__init__.py`,
      `driver/decide.py`, `driver/home.py`, `driver/settings.py`, `driver/tests/test_once.py`,
      `driver/tests/test_status.py`, `driver/tests/test_status_trial.py`,
      `driver/tests/test_trial_record.py`, `driver/tests/test_trial_ten.py`,
      `docs/trial/day-08.md`, `docs/trial/day-10.md` and `docs/trial/run.jsonl`;
      `tooling/test_token_usage.py` keeps its lines but `HERE = `, wherever it lives; so do the
      thirty-nine files of Verify's fourth line, and `driver/tests/test_level_2_merge.py` since
      `59eb96d`.
      Test: Verify's first, third and fourth lines, each a `git diff`, and its second line.
      Replaces: C21.7 — was: the same files, and `driver/box.py`, `driver/livecheck.py`, `driver/lock.py`, `driver/stream.py`, `driver/hooks` and `driver/tests/test_box_session.py`, unchanged since `7cf5924`.
      Its breaks, in this spec-change PR: in `driver/__init__.py`, find `decides its next step`
      and replace it with `decides its step` → the first diff prints the changed line; in
      `driver/tests/test_decide.py`, find `    unittest.main()` and replace it with the same text,
      two spaces and `#` → the fourth line's diff prints the changed line.
      Plan: none — a freeze keeps other Days' criteria in force; it serves no commitment of its own
      Evidence: Verify's four lines exit 0 on `main` at `78f3c55`; ticked in #383, as #381 merged it unticked (D22.46).
      broken: C22.22 a frozen driver file changed → +"""The driver: reads a project's state and decides its step (plan.md)."""
      broken: C22.22 a frozen test file changed → +    unittest.main()  #

## Verify
```bash
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/__init__.py driver/decide.py driver/home.py driver/settings.py driver/tests/test_once.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_trial_record.py driver/tests/test_trial_ten.py docs/trial/day-08.md docs/trial/day-10.md docs/trial/run.jsonl
python -c "import subprocess,sys,os; p=[f for f in ('tooling/test_token_usage.py','tooling/tests/test_token_usage.py') if os.path.exists(f)]; k=lambda s:[l.rstrip('\r') for l in s.splitlines() if not l.startswith('HERE = ')]; old=subprocess.check_output(['git','show','7cf5924:tooling/test_token_usage.py'],text=True,encoding='utf-8'); sys.exit(0 if len(p)==1 and k(old)==k(open(p[0],encoding='utf-8').read()) else 1)"
git -c core.safecrlf=false diff --exit-code 59eb96d -- driver/tests/test_level_2_merge.py
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/tests/test_once_outcome.py driver/tests/test_once_run.py driver/tests/test_runlog.py driver/tests/test_runlog_end.py driver/tests/test_once_halt.py driver/tests/test_halt_race.py driver/tests/test_once_stop.py driver/tests/test_session_bound.py driver/tests/test_box_command.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_level_2_sentence.py driver/tests/test_on.py driver/tests/test_contract.py driver/tests/test_decide.py driver/tests/test_dry_run.py driver/tests/test_tree.py driver/tests/test_config.py driver/tests/test_halt.py driver/tests/test_halt_report.py driver/tests/test_home.py driver/tests/test_hooks.py driver/tests/test_off.py driver/tests/test_once_park_issues.py driver/tests/test_once_parks.py driver/tests/test_preflight.py driver/tests/test_recovery_table.py driver/tests/test_lock_takeover.py driver/decide.py driver/home.py driver/tests/test_failures.py driver/tests/test_runlog_fix.py driver/tests/test_wait.py driver/tests/test_kit_copy.py driver/tests/test_lock.py driver/tests/test_live_cli.py driver/tests/test_live_once.py driver/tests/test_usage_limit.py driver/tests/test_issues.py
python -m unittest driver.tests.test_moved_drift driver.tests.test_merged_outcome driver.tests.test_box_helpers driver.tests.test_halt_order driver.tests.test_stream_separator driver.tests.test_guard_box driver.tests.test_review_folders driver.tests.test_lock_release driver.tests.test_own_repository_url driver.tests.test_tree driver.tests.test_park_body driver.tests.test_box_session driver.tests.test_reach_check driver.tests.test_box_preflight driver.tests.test_box_git driver.tests.test_box_drift driver.tests.test_halt driver.tests.test_halt_report driver.tests.test_box_halt driver.tests.test_own_repository driver.tests.test_review_loop driver.tests.test_github driver.tests.test_escape
python -m unittest driver.tests.test_merge_state
```

## Notes
- **Seen live, and not.** P1 and P2 come from real runs: P2 parked the level 2 trial twice
  (`specs/day-14-the-level-2-record.md:317-320`, with no Defect or Hand-off line then). P3, P4,
  P6, P8 and P10 were found by reading the code and reproduced with fakes. P5, P7 and P9 were
  never seen live; each is reproduced with a fake only (a raw U+2028 in a result line, a fresh
  state folder, a forced `PermissionError`), and none is claimed seen live. All ten were run red
  on `main` at `079f88f` in scratch tests before this spec was written (2026-12-14).
- **The design is the main session's where the maintainer's choices left it open** (they chose
  the ten, the 900 s and 120 s bounds, the kill and park, and H21.1's move):
  - one new `driver/containers.py` holds the bounds and the helper that names, records, bounds
    and kills, importing no driver module, so no import cycle; `boxgit.prefix` keeps C21.2's
    tuple and the helper adds `--name`;
  - helpers' names are `driver-<kind>-<suffix>`, the suffix from `secrets`, not `uuid.uuid4`,
    which tests patch to give sessions their uuids; the probe keeps `driver-probe-<session>`;
    `halt` finds them in `<state>/containers/` (one empty file each), not in `docker ps` or
    labels;
  - N56's "every container" is read to take the probe and the image's `claude` in too, at
    120 s, and `docker kill` itself at 10 s;
  - C22.3 moves a step's checked-out branch only when it has a commit of its own and all of
    them are in `origin/main` after a fetch; a branch with no commit of its own still parks, as
    `test_park_body.py` expects;
  - a pull request found merged at a session's end skips `wait_pr` and the review and goes to
    `wait_merge`: `gh pr checks` can still say `pending` on a merged pull request (#380 here
    did), and `wait_pr`'s pending has no bound.
- **Known limit: a squash or rebase merge** of a step's branch leaves `HEAD` outside
  `origin/main`, so C22.3 still parks on it. Every merge of the driver's projects so far is a
  merge commit (`gh pr merge` with the repository's default).
- **Known limit: at level 2 and 3 a merged-before-end pull request** has no `by: driver` in the
  run log, so `status.py` (`driver/status.py:591`) counts it as a merge by hand, which ends a
  level 3 run. That is the right reading: the driver did not merge it.
- **Known limit: `once.stop_session`** still reports before it ends the container
  (`driver/once.py:123-155`); N56 names `halt`. Its boxed git reads are bounded at 120 s by
  Track B and its `gh` writes at 10 s already.
- **Known limit: an orphaned helper.** A driver that crashes leaves its record files; the next
  `halt` kills what they name and removes the rest. A helper started by a driver whose state
  folder is not known (no `state=` given to `held`) is named and bounded but not recorded.
- **Five tests outside the freeze change** (Track B, In scope): `test_box_session.py:176`,
  `test_reach_check.py:135`, `test_box_preflight.py:158-159` gain the helpers' names, and
  `test_reach_check.py:190-192` and `test_review_loop.py:627` leave them out of their counts.
  The first was frozen by C21.7 and leaves the freeze in C22.22; the criteria they serve (C10.9,
  C10.11, C10.13, C10.15, C11.1, C12.19) keep their wording.
- **Known limit: `plan.md` is stale on the bot.** `plan.md:908` and `:1237` still say the
  Telegram bot is made in Day 22's Track 0; it was made early (2026-12-12) and Telegram is Days
  23 and 24. Not this spec's to change; the next plan-change PR corrects it.
- **Assumed** — Docker (29.9.3 on the maintainer's PC, 2026-12-14, image
  `agentic-workflow-driver-session:2.1.322`): a name is free again once a `--rm` container ended
  (`docker run --rm --name d22t1 <image> true` twice, both exit 0); `docker kill` of a gone
  container exits 1 with "No such container"; a killed `--rm` container is removed
  (`docker ps -a --filter name=…` empty after); killing the `docker run` client, or
  `subprocess.run(timeout=)` running out, leaves the container running (seen listed both times),
  so a bound must kill by name.
- **Assumed** — on Windows, `subprocess.run(..., timeout=)` waits on pipes a grandchild still
  holds: a fake's Python child kept it 30.1 s past a 1 s timeout. Every bound in Track B is a
  `Popen`, a kill by name (or the tree, as `driver/once.py:147`), then a bounded wait.
- **Assumed** — Node's `JSON.stringify` writes U+2028 and U+0085 raw (checked by hand); Claude
  Code's result line was not seen to hold one. `\x0b`, `\x0c` and `\x1c`–`\x1e` are escaped by
  both Python's and Node's JSON writers, so they never reach a result line raw (Out of scope).
- **Defect** D22.1 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  the draft named helpers from `uuid.uuid4`, which tests patch with a list to give sessions
  their uuids, and missed two tests that count the fake `docker`'s names (C10.13, C12.19). The
  suffix comes from `secrets`, the probe keeps its name, and both tests' edits are named in
  Track B (fixed in this spec-change PR).
- **Defect** D22.2 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  C22.2's break could not bite: its sentence comes from `ready()`, fixed by C22.1, and the
  escapes it meant are read before `ready()` and asserted nowhere. C22.2 now asserts the
  escapes, and `Ready` gains a `drift` field (fixed in this spec-change PR).
- **Defect** D22.3 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  C22.11's halt output left out "halt: set; no driver is running", printed when nothing was
  killed (fixed in this spec-change PR).
- **Defect** D22.4 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  nine Red today lines were not what `seen-red.py` would print: a `TypeError` or a
  `ModuleNotFoundError` before any value, C22.15's JSON not readable today, unittest's `[N
  chars]` and quotes. Every new test compares through `same()`, and each Red today is its
  `differs:` line or the error (fixed in this spec-change PR).
- **Defect** D22.5 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  the draft rewrote or doubled the find-text of recorded breaks (Days 04, 06, 07, 10, 12)
  without naming them; "Recorded breaks this Day moves" lists each and its track (fixed in
  this spec-change PR).
- **Defect** D22.6 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  the fake `gh` honouring `--state` edits `test_github.FAKE`, used by 47 test files, unnamed;
  Track A now lists it, an entry with no `state` read as open (fixed in this spec-change PR).
- **Defect** D22.7 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  `once.outcome` has no session start to compare `mergedAt` with, and frozen
  `test_once_outcome.py` calls it with six arguments; a `since=None` parameter, passed by
  `once.run`, is named (fixed in this spec-change PR).
- **Defect** D22.8 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  Track B's files missed `image_claude`'s callers in `driver/audit.py`, `driver/loop.py`,
  `driver/review.py` and `driver/once.py`, and `boxgit.held`'s in `run-steps.py`; Track B is
  split into B1 and B2 (fixed in this spec-change PR).
- **Defect** D22.9 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  P10 never said the scheme is dropped, so `ssh://` against `https://` was claimed while
  `http` against `https` was out of scope; the scheme is dropped for every host (fixed in this
  spec-change PR). The spec also held raw U+2028 characters and three wrong line numbers.
- **Defect** D22.10 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  the first fix said `once.run` passes the session's start to `outcome`; it never calls it, and
  `runlog.start` returned no `at`. The three callers and where `at` comes from are named (found
  by the recheck; fixed in this spec-change PR).
- **Defect** D22.11 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  `boxgit.held`'s callers `once.py:461`, where every real run's helpers start, and
  `switches.py:154` were left out, so no helper of a real run would have been recorded, and
  C22.12, calling `held` itself, would not have seen it. Both named, and C22.7 checks a boxed
  `--once` (found by the recheck; fixed in this spec-change PR).
- **Defect** D22.12 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  the breaks section left out Day 10's two finds on `once.py:387` and `:775`, which B1 rewrites,
  and two more, Day 10's on `box.py:51` and Day 13's on `once.py:423` (found by the recheck;
  fixed in this spec-change PR).
- **Defect** D22.13 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  C22.2 expected the Day as `"00"`; the kit's JSON gives it as a number, so `[0]` (found by the
  recheck; fixed in this spec-change PR). Its seven SHOULD findings (the fake `gh` written
  before seen-red, the fake `docker`'s kills, `cli_lines`, the order of `with`, C22.6's
  `human_only`, three line numbers) are fixed in the same PR, with no Defect line each.
- **Defect** D22.14 — found: auditor · at: audit · cause: spec · made: Day 22 · catchable: self ·
  the recheck's fixes sent the PC's `claude` and the unboxed `spec-drift.py` through a bounded
  `Popen`, which two frozen tests (`test_preflight.py`, `test_dry_run.py`) record through
  `subprocess.run`; and put the boxed `--once` check in C22.12, true from B1 on. A run with no
  `--name` stays as today, and the check moved to C22.7 (found by the second recheck; fixed in
  this spec-change PR).
- **At the close** (2026-12-15, main at `78f3c55`): C22.1 to C22.21 are ticked, each with its
  test, the pull request it landed in and its `broken:` line; C22.22 was ticked by Track B1
  (#383). Verify's four freeze lines exit 0, and its two `unittest` lines ran 102 and 1 tests,
  OK. `break-lines.py` finds the spec's `broken:` lines agree with `specs/breaks/day-22.json`.
  The four track PRs (#382 to #385) kept their Defect lines in their bodies, not in these Notes;
  the close copies them here as D22.15 to D22.68, their tags read from where each PR files them
  (brief, diff, build, CI). No live run of the driver this Day: every fault is checked on fakes
  (P5, P7 and P9 were never seen live, as "Seen live, and not" says).
- **Departure** — Track A (#382), decided in the brief: `record` carries `at`, and `merged` when
  the pull request was merged; a merge during a fix goes to `wait_merge` as well
  (`MergedLoopTest.test_merged_in_a_fix`, beyond C22.5); the escapes are read again on any new
  drift, not only a moved `main`; `driver/tests/test_path_check.py` gains one OPEN view (D22.15);
  the kit is read again only when the branch or `main` changed. Its new `--once` runs in the
  tests carry a 120 s timeout.
- **Departure** — Track B1 (#383), decided in the brief: C22.8's break reports other values than
  the spec's (the wait after the kill is bounded); C22.10's break waits the fake's 30 s (an
  unnamed run is unbounded); C22.11's break is in `containers.kill`, whose find occurs once;
  `switches.py` left to B2; the record file kept when the client outlives the kill; a boxed
  `status` records nothing; same-name reuse not checked on real Docker. Four tests import
  `driver.containers` with `importlib.import_module` before their patches, so the Red today on
  Python 3.12 is the spec's `ModuleNotFoundError`.
- **Departure** — C22.12's first Red today (`TypeError` on `held(state=)`) no longer held at
  Track B2's start (`fdcb529`): Track B1 had given `held` the keyword. Its seen-red line uses the
  spec's second, `differs: 0, 1, 2` (D22.55).
- **Departure** — the implementers' small ones, each in its PR's "Where to look": Track B2
  (#384) an `import threading`, a `GONE` constant, one parenthesised `with`, the state folder
  made before the lock; Track C (#385) a lookahead in the scp pattern so `file:///x` is not read
  as host `file`, two module constants for the patterns, `OSError` caught, not `Exception`.
- **Recorded again** — Day 07's "halt reports twice" break (C07.11) no longer applied once
  C22.13 moved the report: Track B2 retired it in `specs/breaks/day-07.json` and recorded it
  again on the one report in `specs/breaks/day-22.json`
  (`broken: C07.11 halt reports twice (re-recorded on the one report) → AssertionError: Tuples differ: (0, 2) != (0, 1)`).
  Track A took the new reports of Day 06's C06.7 and Day 13's C13.13 breaks with
  `break.py --take-reports` (D22.29), and Track B1 retired C12.20's (D22.47).
- **Known limit: a boxed git run past its bound** whose caller reads only stdout sees empty
  output: `read_facts` (`run-steps.py:46`) reads a boxed `git status` killed at 120 s as a clean
  tree. Only the drift's park line names its container; a git run past its bound parks with
  "exited None" (#383).
- **Known limit: branches no test fails without.** Track B1: the claude and probe records in
  `<state>/containers/`, the `status` exemption, `image_claude`'s state fallback, the record
  removed on `OSError`. Track B2: a record whose kill failed stays, and `halt`'s removal of a
  killed helper's record is seen by C22.12's test only some of the time (D22.54). Track C: five
  `url_of` branches (the `file://` lookaheads, the port, the third `/` trim, the two-character
  scp host, the github.com-only lowercase) (D22.66).
- **Known limit: the box's guard is looser than on `main`.** C22.16's left boundary, `.`
  included, lets `../driver`, `/work/../driver` and `/./driver` through, and on a Windows host
  the WSL form `/mnt/c/…` of the driver's folder (D22.64, D22.65). `/driver` stays refused
  (C22.17), and it is mounted read-only (`driver/box.py:27-28`). A later Day or a short spec
  that wants these refused needs a criterion for each.
- **Known limit: real Docker was not run** by Tracks B1 and B2: the bounds and kills are tested
  on a fake `docker`; the Assumed lines above are Track 0's hand checks.
- **Defect** D22.15 — found: track-reviewer · at: Track A brief · cause: spec · made: Day 22 ·
  catchable: auditor · C22.6's code changes the result of `test_path_check.py`'s
  `test_failed_read_merges_nothing` on Windows (its second view is CLOSED, whose files are no longer
  read), and neither the spec nor the brief named the file; one more OPEN view (#382).
- **Defect** D22.16 — found: track-reviewer · at: Track A brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief let C22.5's test push to the origin before `on`;
  `read_facts` reads the origin live, so `main` would be pulled before the session and the fifth
  value already true today. The fake session pushes (#382).
- **Defect** D22.17 — found: track-reviewer · at: Track A brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief put C22.4's `--state` calls in the same list as the four
  results, so the spec's break would report `differs: 0, 4` and not `differs: 0`; a second `same`
  (#382).
- **Defect** D22.18 — found: track-reviewer · at: Track A brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief read the kit again for a step's branch that was fetched and
  not moved, minutes in the box and an exit 2 in place of a park when it fails; only when the branch
  or `main` changed (#382).
- **Defect** D22.19 — found: track-reviewer · at: Track A brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief read the facts after the kit; a merge landing in those
  minutes would park "main is not origin/main". Facts first (#382).
- **Defect** D22.20 — found: track-reviewer · at: Track A brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · a flag set only inside `to_main`'s guard would be unbound under Day
  06's break (`if False:`), and C22.1's break with `pass` leaves `lines` unbound: the flag set
  before, the break planned as `lines = []` (#382).
- **Defect** D22.21 — found: track-reviewer · at: Track A brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief's list of break texts missed seven the new code could write
  twice (#382).
- **Defect** D22.22 — found: track-reviewer · at: Track A brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief's rule for the finds script could not be met (old breaks
  already at 0) (#382).
- **Defect** D22.23 — found: track-reviewer · at: Track A brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief named helpers that do not give the set-ups C22.2, C22.5 and
  the fix test need (`fake_review`'s `do`, `OnCase.on`'s timeout, `EscapeTest.build`'s script, Day 0
  and Day 1's phase) (#382).
- **Defect** D22.24 — found: track-reviewer · at: Track A diff · cause: process · made: Day 22 ·
  catchable: self · the PR body's draft named three of the five checks a merged pull request now
  skips; the `Oversized:` park and the files-cap park added (#382).
- **Defect** D22.25 — found: track-reviewer · at: Track A diff · cause: process · made: Day 22 ·
  catchable: self · the PR body's draft did not say, for each recorded break the spec lists, whether
  its find stays once; the list added (#382).
- **Defect** D22.26 — found: track-reviewer · at: Track A diff · cause: process · made: Day 22 ·
  catchable: self · the implementer's report cited a `finds.py` that is not in the tree (a scratch
  script), and the draft repeated it; removed (#382).
- **Defect** D22.27 — found: self · at: Track A diff · cause: process · made: Day 22 · catchable:
  self · the first `break.py --record` run wrote this machine's absolute `python.exe` path into the
  recorded command, which CI's Linux replay could not run; the manifest was reverted and all six
  breaks recorded again with `python` (#382).
- **Defect** D22.28 — found: self · at: Track A diff · cause: process · made: Day 22 · catchable:
  self · the draft's related-test count was summed wrong (395, not 355); re-counted before the
  reviewer read it (#382).
- **Defect** D22.29 — found: CI · at: Track A PR · cause: process · made: Day 22 · catchable: break
  on purpose · two earlier Days' breaks (C06.7, C13.13) still bit but reported otherwise after the
  change, and CI's breaks replay failed on it; the spec asked this track to say which recorded
  breaks it moved, and only their finds were counted, not their reports. Taken with `break.py
  --take-reports` (#382).
- **Defect** D22.30 — found: Track A · at: Track A build · cause: spec · made: Day 22 · catchable:
  auditor · the spec and the brief left out the diff's size; the three new test files take it over
  400 lines, so the PR needs an `Oversized:` line (#382).
- **Defect** D22.31 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief's `tree._run` call was 101 characters; ruff would split it
  and lose `capture_output=True, env=env)`, which Day 07's two breaks find. `seconds =` put on its
  own line (#383).
- **Defect** D22.32 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief edited only the sum in `test_reach_check.py`; it could not
  pass while `probes` still counted the helpers' names. `probes` leaves them out (#383).
- **Defect** D22.33 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief's rule to call `held`/`image_claude` first in each test
  contradicted C22.8–C22.10's Red today (`ModuleNotFoundError` from the patch); the rule kept for
  C22.7 alone (#383).
- **Defect** D22.34 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · naming the drift run inside `drift_in_box` would leave C22.7's first
  break at `differs: 0, 1`, not the spec's `0, 1, 3`; it is named through `containers.named` (#383).
- **Defect** D22.35 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · C22.11's break find `communicate(timeout=KILL_SECONDS)` would have
  occurred twice in `containers.py`; the two waits written as distinct texts (#383).
- **Defect** D22.36 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · C22.7's second break find `state=args.state` occurs twice in
  `once.py`; the find is the 12-space line with its comma (#383).
- **Defect** D22.37 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · C22.8's expected value had two forms whose break places differ; split
  into two `same()` calls (#383).
- **Defect** D22.38 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · C22.10's read of the run's `--name` would raise under its break, not
  report; it gives `None` when there is no `--name` (#383).
- **Defect** D22.39 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · on Windows the orphaned fake client holds the tests' temporary
  folders; their clean-up ignores errors (#383).
- **Defect** D22.40 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief's `image_claude` did not fall back to the box's state when
  given none, as the spec says (#383).
- **Defect** D22.41 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · a boxed `status` would have created `<state>/containers/`, against
  "status writes nothing"; `status` passes no state (departure 6) (#383).
- **Defect** D22.42 — found: track-reviewer · at: Track B1 diff · cause: process · made: Day 22 ·
  catchable: self · the PR body's draft said every caller tests the code, so a run past its bound
  reads as a failure everywhere; `read_facts`' `status`, the `ls-remote` reads, `--help` and
  `livecheck.version` read stdout only, and a killed `status` reads as a clean tree. Body corrected;
  the `status` case recorded as a known limit (#383).
- **Defect** D22.43 — found: track-reviewer · at: Track B1 diff · cause: process · made: Day 22 ·
  catchable: self · the body's departure 3 named C22.11's find as
  `communicate(timeout=KILL_SECONDS)`, which occurs twice in `containers.py`; the find is the
  one-occurrence `out, err = ...` line (#383).
- **Defect** D22.44 — found: track-reviewer · at: Track B1 diff · cause: process · made: Day 22 ·
  catchable: self · the body did not list each edited line of the existing tests, which the spec
  requires of Track B1 (#383).
- **Defect** D22.45 — found: track-reviewer · at: Track B1 diff · cause: implementation · made: Day
  22 · catchable: track-reviewer · four branches no test fails without (the claude and probe
  records, the `status` exemption, `image_claude`'s state fallback, the record removed on
  `OSError`); recorded as known limits (#383).
- **Defect** D22.46 — found: CI · at: Track B1 PR · cause: process · made: Day 22 · catchable:
  spec-change PR · #381 merged C22.22 unticked, though the spec says it is proved and ticked in that
  spec-change PR; C21.7 stayed in force, and its freeze check failed in this PR's breaks replay.
  Ticked here (#383).
- **Defect** D22.47 — found: CI · at: Track B1 PR · cause: spec · made: Day 22 · catchable: auditor
  · C12.20's recorded break was not in the spec's list of breaks this Day moves; this track's edit
  of `test_box_session.py:176` changed its report to one with a shortened value; retired (#383).
- **Defect** D22.48 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief's three expected lines for C22.13 race on Linux (the killed
  stand-in a zombie until reaped, so a "killed session" line appears); the brief's only guard ran on
  Windows. Fixed by patching the second `live_session` reading (#384).
- **Defect** D22.49 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · adding `timeout=10` to `_report`'s `issues.close` pushed Day 05's
  break find past 100 characters, so ruff format would split it and the break stop applying; the
  brief did not list it among the texts that must stay. Fixed: `gh` bound first (#384).
- **Defect** D22.50 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief's fake `docker` did not create its folder, and a step's
  `calls` was undefined (#384).
- **Defect** D22.51 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief named `test_halt.py` as C10.21's test; it is
  `test_box_halt.py`'s two tests only (#384).
- **Defect** D22.52 — found: track-reviewer · at: Track B2 diff · cause: process · made: Day 22 ·
  catchable: self · the draft said the switch waits at most 10 s for GitHub; `issues.close` makes
  two `gh` calls, each bounded at 10 s (#384).
- **Defect** D22.53 — found: track-reviewer · at: Track B2 diff · cause: process · made: Day 22 ·
  catchable: self · the draft retired Day 07's "halt reports twice" break, which C22.13 allows only
  as "recorded again"; retiring alone left C07.11's one-report half with no live break. Re-recorded
  (#384).
- **Defect** D22.54 — found: track-reviewer · at: Track B2 diff · cause: implementation · made: Day
  22 · catchable: track-reviewer · `halt`'s removal of a killed helper's record is seen by the test
  only some of the time (confirmed by five breaks); recorded as a known limit (#384).
- **Defect** D22.55 — found: track-reviewer · at: Track B2 diff · cause: spec · made: Day 22 ·
  catchable: auditor · the draft did not say C22.12's first Red today no longer held at fdcb529
  (#384).
- **Defect** D22.56 — found: track-reviewer · at: Track B2 diff · cause: process · made: Day 22 ·
  catchable: self · the implementer's departures from the brief were not in the draft (#384).
- **Defect** D22.57 — found: track-reviewer · at: Track B2 diff · cause: process · made: Day 22 ·
  catchable: self · "Contract impact" left out the helper's "could not kill container" line (#384).
- **Defect** D22.58 — found: review · at: Track B2 diff · cause: environment · made: Day 22 ·
  catchable: review · `break.py --retire` rewrote `day-07.json` with one-space indents, 136 changed
  lines for one field; put back by hand (#384).
- **Defect** D22.59 — found: track-reviewer · at: Track C brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief's C22.18 set-up pointed at an unboxed test; the boxed helper
  passes no drift, so no pull request was open at the start and a step session would have made the
  folders. Fixed: the test wraps its `build` with `drift_of(DASHED, open_prs=(12,))` (#385).
- **Defect** D22.60 — found: track-reviewer · at: Track C brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief gave C22.18's reviewer reply through the fake claude; boxed
  it is a fake `docker` entry matched by its tail, with `uuid.uuid4` patched (#385).
- **Defect** D22.61 — found: track-reviewer · at: Track C brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief's C22.19 test did not write the lock again before its second
  case (after the fix: `(None, False, 0)`), left out the method's name, and let the `os.remove` fake
  call itself (#385).
- **Defect** D22.62 — found: track-reviewer · at: Track C brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief did not say the scheme form must be tried before the scp
  form (#385).
- **Defect** D22.63 — found: track-reviewer · at: Track C brief · cause: process · made: Day 22 ·
  catchable: track-reviewer · the brief cited `driver/audit.py:134-136`; after Track B1 it is
  136-138 (#385).
- **Defect** D22.64 — found: track-reviewer · at: Track C brief · cause: spec · made: Day 22 ·
  catchable: auditor · P6's left boundary loosens the guard for the WSL form `/mnt/c/…` of the
  driver's folder; not in the spec, no test. Not fixed: a known limit (Where to look) (#385).
- **Defect** D22.65 — found: track-reviewer · at: Track C diff · cause: spec · made: Day 22 ·
  catchable: auditor · P6's left boundary, `.` included, lets `../driver`, `/work/../driver` and
  `/./driver` through, which `main` refuses; not in the spec's Out of scope. Not fixed: a known
  limit (Where to look) (#385).
- **Defect** D22.66 — found: track-reviewer · at: Track C diff · cause: process · made: Day 22 ·
  catchable: self · the draft said every path but the two URL forms is compared as before; `ab:c`
  and `FILE://` are not, and five `url_of` branches have no test. Recorded under Where to look
  (#385).
- **Defect** D22.67 — found: Track C · at: Track C build · cause: implementation · made: Day 22 ·
  catchable: Track C · its first C22.14 run ended in an error, not the assertion: the test read
  `runlog.read`'s `(records, reason)` as a list. Fixed before the seen-red line (#385).
- **Defect** D22.68 — found: review · at: Track C diff · cause: implementation · made: Day 22 ·
  catchable: Track C · the implementer's `test_review_folders.py` imported `ReviewBoxTest` by name,
  so unittest ran the parent's test twice from it (3 tests a run for 2). Imported by its module
  (#385).
- **Defect** D22.69 — found: rehearsal · at: rehearsal · cause: implementation · made: Day 22 ·
  catchable: track-reviewer · same-as: D22.54 · the close's second rehearsal, inside pre-push,
  failed C22.12's break: it reported `differs: 1, 2`, not the spec's `differs: 0, 1, 2`, as the
  helper's own run removed its record before `halt` did. The first rehearsal and the full
  pre-push passed it. CI's replay on the merge can fail the same way.
- **Hand-off** H22.1 → Day 23: H21.1, a boxed `gh api user` check of the token before a step,
  moved there by the maintainer at this spec's start (2026-12-14).
- H20.3 (a light area PR, `tooling/counts/driver-runs.py`'s pattern for the 3000-files park) is
  still owed; it is not this Day's.
