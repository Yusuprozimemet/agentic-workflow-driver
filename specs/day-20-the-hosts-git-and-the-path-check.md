# Day 20 — The host's git and the path check

**Phase:** 4 · **Depends on:** Day 19 · **Expected PRs:** 4 (the spec change, Track A, Track B, the close)

## Goal
Every git command the driver runs on the project's checkout runs with the checkout's hooks and
`core.fsmonitor` off, and the path check before a merge reads every file of the pull request and
a rename's old path as well as its new one (N47, N48; `plan.md`, "What to build", items 2 and 8,
and "Course correction after Phase 3").

## Why
Two findings of the Phase 3 end audit, read from the code then and run now.

A session can write the project's `.git`, and the host runs git there at every step. On `main`
at `59eb96d`, one `--once` step on a project that is on another branch, with four programs
planted in its `.git` (a `core.fsmonitor` program and the hooks `post-checkout`, `post-merge`
and `reference-transaction`), ran all four as the host's user; `--dry-run` on the same project
ran the `core.fsmonitor` program (scratch probes, 2026-12-11, in Notes).

The path check reads `gh pr view --json files` (`driver/github.py:198`, `:207`), which gives at
most 100 files and, for a rename, the new path only. On this repository's #338 it gives 100 of
132 files and no `scripts/` path, though 62 files moved out of `scripts/` (run 2026-12-11, in
Notes). At level 2 a pull request that moves a human-only file away, or changes one past the
hundredth file, would merge with no park.

## In scope
- **`driver/hostgit.py`, new (Track A).** It holds the two settings and nothing else of the
  driver: `NO_HOOKS`, the absolute path, with forward slashes, of the folder `driver/nohooks`
  beside it; `pairs(env)`, the `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_<n>` and
  `GIT_CONFIG_VALUE_<n>` entries that add `core.hooksPath` = `NO_HOOKS` and `core.fsmonitor` =
  `false` after the pairs `env` already holds (C20.2); and what `run-steps.py` and
  `driver/once.py` need to set them and to give a session the environment without them. Git
  reads these variables above every configuration file, the checkout's `.git/config` included
  (Assumed, in Notes), so a `core.hooksPath` or `core.fsmonitor` a session writes there loses.
- **`driver/nohooks/`, new (Track A).** One file, `README.md`, saying no git hook lives there.
  It is the driver's own folder: the container mounts the project, `driver/hooks`,
  `driver/rules` and the state folder only (`driver/box.py:25-32`), so a session cannot write it.
- **`run-steps.py`'s `main()` sets them for as long as it runs (Track A).** Before it reads the
  project or starts any program, whatever the command, it puts `pairs()` of its own
  environment into `os.environ`, and it puts the environment back when it returns or raises
  (C20.10). Every program the driver starts after that inherits them: the git commands it runs
  itself (`run-steps.py:42-47` through `driver/preflight.py:36-40`; `driver/tree.py:23-29`;
  `driver/review.py:52-62`; `driver/issues.py:274-276` and `:306-308` through
  `driver/home.py:34-37`; `driver/once.py:386-391`), the git that `gh` runs in the project
  (`driver/github.py:43-45`) and the git that the project's `scripts/spec-drift.py` runs
  (`driver/preflight.py:52`). None of those files changes: `preflight.py`, `tree.py`,
  `review.py`, `issues.py` and `home.py` stay frozen (C20.8).
- **A session keeps the environment the driver was started with (Track A).**
  `once.run_session` (`driver/once.py:280-282`) starts the session, or its container, with the
  environment as it was before `main()` added the pairs: a session's own git is the project's,
  with the hooks the project set up (C20.3).
- **`github.pr_files(project, gh, number)`, new (Track B).** One call,
  `gh api "repos/{owner}/{repo}/pulls/<number>/files?per_page=100" --paginate`, read as one
  JSON list, 100 rows to a request (Assumed, in Notes). It returns `(paths, reason, capped)`:
  `paths` holds each row's `filename`
  and, where the row has one, its `previous_filename`; `reason` is None, or says why the list
  could not be read; `capped` is True when the list has 3000 rows or more, the most GitHub
  gives (C20.4).
- **The merge wait's read takes its paths from `pr_files` (Track B).** In `wait_merge`'s `read()`
  (`driver/loop.py:345-352`), after `github.pr_state` has answered, `github.pr_files` is asked
  at every read, and `gated()` (`driver/loop.py:240-250`, unchanged) gets its paths. The state,
  the body, the head and the reason still come from `pr_state`, whose command and result do
  not change: it still asks for `files`, and nothing reads them.
- **A failed read of the files merges nothing (Track B; `plan.md` leaves it to this spec).**
  A `reason` from `pr_files` is a failed read, as a failed `gh pr view` is today: `poll()`
  (`driver/loop.py:253-272`) skips it and reads again, and after `--wait-minutes` of nothing
  but failed reads the wait ends "cannot read the project: " and the reason, exit 2. A list of
  3000 rows or more that `gated()` does not park on parks
  "park: #n has 3000 files or more: the path check cannot read them all", with the pull
  request and its head as a gated park carries them. Level 2's merge is asked only in a read
  whose files were read and gave no park (`driver/loop.py:360-361`), so neither case merges
  (C20.6).
- **The shared fake `gh` answers the files call (Track B).** `driver/tests/test_github.py`'s
  `FAKE` exits 0 with no output for an `api` call it has no answer for
  (`test_github.py:151-152`), which `pr_files` reads as a failed read. Track B makes it answer
  `api repos/{owner}/{repo}/pulls/<n>/files?per_page=100` that a test gave no `api` answer for from the
  `files` of the `pr view` it last answered, one `{"filename": <path>}` each, and leaves that
  call out of `comment_code`'s failures (`test_github.py:80-83`). So the tests in the frozen
  files, which give their paths in a view, keep their meaning unedited (C20.7).
- **One test counted every `api` call (Track B).** C15.9 says that at level 1 `on` "makes no
  call to `branches/main/protection` or `rules/branches/main`"; its test,
  `LevelStartTest.test_level_1_ignores_waived`
  (`driver/tests/test_level_2_start.py:374`), takes every `api` call without `--method`, and
  the files call is one. Track B narrows that one filter to the two paths C15.9 names
  (`CLASSIC`, `RULES`, `test_level_2_start.py:25-26`) and changes nothing else in the file;
  C15.9's wording and its recorded break's report ("differs: 1, 2") stay. That break never
  fails the test's first value, the calls; C20.9 holds that half, with a break of its own.
- **Lines the tracks keep, each as many times as today.** Recorded breaks find them, and a
  find must occur exactly once in its file. Track B, in `driver/loop.py`:
  `        line = gated(paths, body, human_only, number)` (two of Day 06's, one of Day 13's);
  `return None, reason` (Day 06's, C06.7), so `read()` returns a failed read of the state or
  of the files through that one line; `            if head is not None:` (Day 08's), so the
  3000 park takes its keys in the block the gated park does; `    if in_force >= 2:`
  (two of Day 16's, and C20.9's). In `driver/github.py`: `state,mergeCommit,files,body,headRefOid` (Day 08's).
  Track A, in `driver/once.py`: `runlog.pid(` (Day 07's, Day 10's). In `run-steps.py`:
  `if args.project is None:` (Day 07's, Day 08's), `action = decide(drift, facts, answered)`,
  `if reason:` and
  `if action.kind == "park" and action.line.startswith("park: the end of Phase "):`
  (Day 07's), and `status_extra["level"] = config.get("level", 1)` (Day 15's). CI's "A
  track's breaks replay" (`tooling/breaks/track-breaks.py`) runs every recorded break on each
  track's pull request. With both changes prototyped as this spec words them, no recorded
  break's find changed its count (scratch count over `specs/breaks/`, 2026-12-11).
- **The tests.** New files, and that one filter: `driver/tests/test_host_git.py` (Track A) and
  `driver/tests/test_path_check.py` (Track B). The tests that start the driver give it an
  environment they build, with no `GIT_CONFIG_` key but the ones the test names, so a test
  that ran before in the same process changes nothing.
- **The freeze, lifted for one file.** C19.5 freezes `driver/github.py`, and so does C19.6:
  the frozen-files check gives every freeze line of a spec's Verify to each ticked hold of
  that spec that names the line's commit (`tooling/gates/invariants.py:96-104`), and both
  name `7cf5924`. C20.8 replaces both: it freezes everything C19.5 freezes but that file,
  and the thirty-nine files C19.6 names, since `7cf5924` as before. It is proved and ticked
  in this spec-change PR, so the freeze on the rest holds while the tracks run. It is one
  criterion, not two: with two, 4 of 11 criteria said `Plan: none`, more than the third
  `plan-links.py` allows a Day, and the check reads the two lists as one freeze anyway.

**What else this makes true (said here, not hidden).**
- Each read of the merge wait makes one more `gh` call, at level 1 as at level 2: one request
  to GitHub for each 100 files of the pull request.
- Everything else the driver starts inherits the two settings too: its reads of its own
  repository (`driver/home.py:10`, `:34-37`), `gh`'s and `spec-drift.py`'s git, a park's
  `git status` (`driver/issues.py:274-276`, `:306-308`), the reviewer's reads
  (`driver/review.py:52-62`) and `live-check`'s run of the driver's tests. No test runs
  those: C20.1 runs the git of `read_facts` (`run-steps.py:42-47`) and of `driver/tree.py`.
- A `GIT_CONFIG_COUNT` the maintainer's own shell holds is kept, with the driver's two pairs
  after it; a session gets it back as it was. A count git reads but that is not digits only
  (` 1`, `+1`) is not kept for the driver's own git: its two pairs go to 0 and 1 (C20.2),
  and the session still gets the maintainer's back. A driver started with the two pairs already
  last in its environment adds nothing, and its sessions hold them: that is the environment
  it was started with.
- The whole of `driver/tests/` was run twice with both changes prototyped in a scratch clone
  of `59eb96d`. The first prototype did not put the environment back: Ran 529 tests, and one
  failed, `LevelStartTest.test_level_1_ignores_waived` (the bullet above). The second is
  this spec's design, that test's filter narrowed, `main()` putting the environment back,
  `?per_page=100` and one `return None, reason`: Ran 529 tests, OK (skipped=9), and
  C20.9's break reports "differs: 0" on it as on `main` (2026-12-11). It has none of this
  Day's new tests, and its `pairs()` is not C20.2's for a count that is no number: for
  "-1" it gives the count "1" and a key at -1 (the spec-auditor's run), which C20.2's
  case forbids.

## Out of scope
- **Other keys of the checkout's `.git/config`.** The plan names hooks and `core.fsmonitor`.
  The same commands still run a program named by other keys a session can write: a `clean`
  filter, set in `.git/config` and named in `.gitattributes`, ran on `git status` with both
  settings in force (scratch run, 2026-12-11, in Notes); `credential.helper`,
  `core.sshCommand` and the remote's URL are read on a fetch. No list of keys closes it: it
  takes a host that reads the project from a `.git` no session writes, which is a change of
  design and not this Day's. H20.1.
- **The project's own `scripts/spec-drift.py`**, run by the host from the tree a session writes
  (`driver/preflight.py:43-52`): `plan.md`, "What this does not stop", says Day 20 does not
  change it.
- **A session with no container** (no `container_image` in `driver.json`). It runs as the
  host's user and can write the driver's folder, `driver/nohooks` included; level 2 refuses to
  start without the container (`driver/loop.py:523-525`), and the trial runs in it.
- **A session's own merge, issues and the reviewer's share of the container**: the other lines
  of "What this does not stop" in `plan.md`.
- **`pr_state` asking for `files`.** Dropping the field would change the command the frozen
  tests' fakes are read against; it stays, unread.
- **A pull request that changes between the read of its files and the merge.** The merge names
  the head the reviewer read (`--match-head-commit`, `driver/github.py:318`), and a head that
  moved parks (C13.12); the files are read after that head, in the same read.
- **A real run.** The driver starts no session on the trial's project before this Day has
  closed (N52); the Day is proved on local git repositories and the fake `gh`.
- **The dashboard's sorting of parks.** `tooling/counts/driver-runs.py:59-70` counts a park as
  the maintainer's by its wording, and the new line, "park: #n has 3000 files or more: ", is
  not on its list, so the page would count it a fault of the driver. `tooling/` is no track's
  here. H20.2.
- **Telegram** — Days 21 and 22.

## Tracks

| Track | Owner | Work |
|---|---|---|
| A | implementer | `driver/hostgit.py`, `driver/nohooks/README.md`, `run-steps.py`'s `main()`, `once.run_session`'s environment, `driver/tests/test_host_git.py`: C20.1–C20.3, C20.10 |
| B | implementer | `github.pr_files`, `wait_merge`'s read, the shared fake `gh`, the one filter of `test_level_2_start.py`, `driver/tests/test_path_check.py`: C20.4–C20.6 |

C20.7, C20.8 and C20.9 hold today's code and are proved and ticked in this spec-change
PR, their breaks recorded in `specs/breaks/day-20.json` with `break.py --record` (D15.33).
C20.3 holds today's code too, but its test is new: Track A writes it, sees it green on `main`,
and breaks it. Every `new` criterion names its break, and its track records it with
`break.py --record`. The new tests compare through one `assertEqual` on a tuple or dict of fixed
values, so a break's report holds no uuid, temporary path or long body: where a value is
`hostgit.NO_HOOKS`, or ends in `/nohooks`, the test puts `<nohooks>` in its place before it
compares, since that path is one on the machine that records a break and another in CI's
replay. The two tracks touch no file in common and may run in either order.

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [x] C20.1 **new** — The driver's git commands run no hook and no `core.fsmonitor` program of
      the project's checkout. The project is `test_tree.behind()`'s
      (`driver/tests/test_tree.py:62-70`: a clean project on `day-05/close-the-day`, its `main`
      one commit behind `origin/main`), with four executable `sh` programs planted in its
      `.git`, each appending its own name to one file outside the project: `hooks/post-checkout`,
      `hooks/post-merge`, `hooks/reference-transaction`, and `fsmonitor`, which the project's
      `.git/config` names as `core.fsmonitor`.
      (a) `run-steps.py --once` on it, with the fake `claude` and the fake `gh` of
      `TreeTest.test_brought_to_main` (`test_tree.py:110-116`): exit 0, the last line of stdout
      is the pull request's `OPENED` line, the project is on `main` and its `main` is
      `origin/main` (so the fetch, the switch and the merge ran), and no program wrote its name.
      (b) `run-steps.py --dry-run --project` on a second such project: stdout's last line is
      "park: the project is on day-05/close-the-day, not on main", exit 1, and no program wrote
      its name.
      Red today: `python -m unittest driver.tests.test_host_git.HostGitTest.test_planted_programs_do_not_run`
      fails, `AssertionError`: in (a) the names written are `fsmonitor`, `post-checkout`,
      `post-merge` and `reference-transaction`, in (b) `fsmonitor`. The exit codes, the last
      lines and the project on `main` are true today beside them.
      Test: `HostGitTest.test_planted_programs_do_not_run`.
      Its break, in Track A: `run-steps.py`'s `main()` no longer sets the pairs → the four names
      in (a), `fsmonitor` in (b).
      Plan: N47 "Every git command the host runs on the project's checkout turns the checkout's hooks and `core.fsmonitor` off"
      Evidence: `HostGitTest.test_planted_programs_do_not_run` passes on `main` at `5e5aa8d` (#361); seen red at Track A's start with the spec's reason.
      broken: main() no longer sets the pairs (C20.1) → AssertionError: Tuples differ: (True, 'fsmonitor post-checkout post-merge reference-transaction', 'fsmonitor') != (True, '', '')
- [x] C20.2 **new** — `hostgit.pairs` adds the two settings after what the environment holds,
      once. `pairs({})` is `GIT_CONFIG_COUNT` "2", `GIT_CONFIG_KEY_0` "core.hooksPath",
      `GIT_CONFIG_VALUE_0` `hostgit.NO_HOOKS`, `GIT_CONFIG_KEY_1` "core.fsmonitor",
      `GIT_CONFIG_VALUE_1` "false", and no other key. With `GIT_CONFIG_COUNT` "1",
      `GIT_CONFIG_KEY_0` "user.nickname" and `GIT_CONFIG_VALUE_0` "m", it is `GIT_CONFIG_COUNT`
      "3" and the same two pairs at 1 and 2, and no key at 0. With an environment that already
      ends in the two pairs, it is `{}`. A `GIT_CONFIG_COUNT` that is not ASCII digits only
      ("", "x", "-1", "1.5") counts as 0: `pairs` gives the count "2" and the keys at 0 and 1.
      `hostgit.NO_HOOKS` is an absolute path with no backslash, it names the folder `nohooks`
      beside `hostgit.py`, and that folder's only entry is `README.md`. The test compares
      `<nohooks>` where a value is `hostgit.NO_HOOKS`, and what it says of that path as
      booleans.
      Red today: `python -m unittest driver.tests.test_host_git.HostGitPairsTest.test_pairs_after_the_environments_own`
      fails, `ModuleNotFoundError`: No module named 'driver.hostgit'. The test imports
      `driver.hostgit` inside itself, not at the top of the file, where it would turn C20.3's
      test red on `main`.
      Test: `HostGitPairsTest.test_pairs_after_the_environments_own`.
      Its break, in Track A: `pairs()` numbers its keys from 0 whatever the count → with one
      pair held, `GIT_CONFIG_KEY_0` is "core.hooksPath" and the count is "2".
      Plan: N47 "turns the checkout's hooks and `core.fsmonitor` off, since a session can write its `.git`"
      Evidence: `HostGitPairsTest.test_pairs_after_the_environments_own` passes on `main` at `5e5aa8d` (#361); seen red at Track A's start with the spec's reason.
      broken: pairs() numbers its keys from 0 whatever the count (C20.2) → AssertionError: Tuples differ: ('2:0,1', '2:0,1', '2:0,1', ['2:0,1', '2:0,1', '2:0,1', '2:0,1'], True) != ('2:0,1', '3:1,2', '', ['2:0,1', '2:0,1', '2:0,1', '2:0,1'], True)
- [x] C20.3 **hold** — A session is started with the environment the driver was started with.
      `run-steps.py --once` on a clean project, with a fake `claude` that writes the
      `GIT_CONFIG_` keys of its own environment to a file: started with no such key, the session
      has none; started with `GIT_CONFIG_COUNT` "1", `GIT_CONFIG_KEY_0` "user.nickname" and
      `GIT_CONFIG_VALUE_0` "maintainer", the session has those three and no other.
      True today: `once.run_session` passes no environment (`driver/once.py:280-282`) and
      nothing in the driver sets one (seen on `59eb96d`, the probe in Notes). Its test is new,
      in Track A's new file, so it is seen green on `main` before the change (`seen-red.py`
      would report it green: a hold, not a `new`) and broken in Track A.
      Test: `HostGitTest.test_session_keeps_its_environment`.
      Its break, in Track A: `once.run_session` starts the session with the driver's
      environment as it is → the session's count is "2", and "3" with the maintainer's pair;
      the folder's path, which under the break the session holds, is compared as `<nohooks>`.
      Plan: none — it keeps a session's own git as the project set it up; no commitment of plan.md names a session's environment
      Evidence: `HostGitTest.test_session_keeps_its_environment` passes on `main` at `5e5aa8d` (#361); seen green on `main` before the change (a hold), and broken in Track A.
      broken: a session starts with the driver's environment as it is (C20.3) → AssertionError: Tuples differ: ('other, count 2', 'other, count 3') != ('none', 'nickname')
- [x] C20.4 **new** — `github.pr_files(project, gh, 7)` reads every file and each rename's old
      path. It runs one command,
      `gh api "repos/{owner}/{repo}/pulls/7/files?per_page=100" --paginate`, and returns
      `(paths, reason, capped)`:
      (a) 101 rows, `{"filename": "src/f000.py", "status": "modified"}` to `src/f100.py`: the
      101 names in order, None, False;
      (b) the rows `{"filename": "tooling/x.py", "previous_filename": "scripts/x.py", "status":
      "renamed"}` and `{"filename": "a.md", "status": "added"}`:
      `["tooling/x.py", "scripts/x.py", "a.md"]`, None, False;
      (c) an empty list: `[]`, None, False;
      (d) `gh` exits 1: `[]`, "gh api pulls/7/files exited 1", False;
      (e) exit 0 and output that is no JSON list (nothing, or an object), or a list with a row
      that is no object, has no string `filename`, or has a `previous_filename` that is no
      string: `[]`, "gh api pulls/7/files gave no list of files", False;
      (f) 3000 rows: 3000 names, None, True; 2999 rows: False.
      Red today: `python -m unittest driver.tests.test_path_check.PrFilesTest.test_every_file_and_old_paths`
      fails, `AttributeError`: module 'driver.github' has no attribute 'pr_files'.
      Test: `PrFilesTest.test_every_file_and_old_paths`.
      Its break, in Track B: `pr_files` leaves `previous_filename` out → (b) gives
      `["tooling/x.py", "a.md"]`.
      Plan: N48 "reads every file of the pull request and a rename's old path as well as its new one"
      Evidence: `PrFilesTest.test_every_file_and_old_paths` passes on `main` at `5e5aa8d` (#362); seen red at Track B's start with the spec's reason.
      broken: pr_files leaves previous_filename out (C20.4) → AssertionError: differs: 1
- [x] C20.5 **new** — The path check parks on a rename's old path and on a file past the
      hundredth. At level 2 with 15 merges in a row and a clean review of the head, as C13.9's
      test sets it (`driver/tests/test_level_2_merge.py:221-246`), with its two views, the open
      pull request #12 and then the same one closed, which ends a wait the path check let
      through; the open view names no gated file, and the files call is answered through the
      fake's `api`:
      (a) the row `tooling/x.py` renamed from `scripts/x.py`, `human_only` `scripts/`:
      "park: #12 touches a human-only path: `scripts/x.py`";
      (b) the row `docs/old-plan.md` renamed from `plan.md`, no `human_only`:
      "park: #12 touches plan.md";
      (c) 101 rows, `src/f000.py` to `src/f099.py` and then `.github/workflows/ci.yml`, the
      view holding the first 100, `human_only` `.github/`:
      "park: #12 touches a human-only path: `.github/workflows/ci.yml`".
      Each ends the wait with exit code 1 and the keys `pr` 12 and the head, and no
      `gh pr merge` is asked.
      Red today: `python -m unittest driver.tests.test_path_check.PathCheckTest.test_old_path_and_file_101_park`
      fails, `AssertionError`: in each case `gh pr merge` is asked once and the wait ends
      "park: #12 was closed without a merge". Its exit code, 1, is true today beside them.
      Test: `PathCheckTest.test_old_path_and_file_101_park`.
      Its break, in Track B: `wait_merge`'s read gives `gated()` the view's files again → in
      (a), (b) and (c) `gh pr merge` is asked and the wait ends on the closed view.
      Plan: N48 "The level 2 path check reads every file of the pull request and a rename's old path"; P30 "The driver parks when the pull request touches plan.md or a human-only file"
      Evidence: `PathCheckTest.test_old_path_and_file_101_park` passes on `main` at `5e5aa8d` (#362); seen red at Track B's start with the spec's reason.
      broken: the read gives gated() a pr view's files again (C20.5) → AssertionError: differs: 0, 1, 2
- [x] C20.6 **new** — A read of the files that fails, or cannot be whole, merges nothing. Set
      up as C20.5, with `--wait-minutes 0`:
      (a) the files call exits 1 at every read: the wait ends
      "cannot read the project: gh api pulls/12/files exited 1", code 2;
      (b) it exits 0 with no output at every read: the wait ends
      "cannot read the project: gh api pulls/12/files gave no list of files", code 2;
      (c) it gives 3000 rows, none of them gated: the wait ends
      "park: #12 has 3000 files or more: the path check cannot read them all", code 1, with
      the keys `pr` 12 and the head;
      (d) it gives 3000 rows, the last of them `plan.md`: the wait ends
      "park: #12 touches plan.md", code 1, with the same keys: a gated path is said before
      the count.
      In none of the four is `gh pr merge` asked. The test compares the last line, the code,
      the keys and the merge calls, never the number of reads: with 0 minutes the wait ends
      on its first or its second read, by the clock's step. It needs a helper of its own, in
      its own file: `LevelMergeTest.direct` takes no `api` answer and no wait minutes, and
      Verify's third line holds its file.
      Red today: `python -m unittest driver.tests.test_path_check.PathCheckTest.test_failed_read_merges_nothing`
      fails, `AssertionError`: in each case `gh pr merge` is asked once and no such line ends
      the wait.
      Test: `PathCheckTest.test_failed_read_merges_nothing`.
      Its break, in Track B: `wait_merge`'s read goes on when `pr_files` gives a reason, with
      no paths → in (a) and (b) `gh pr merge` is asked.
      Plan: N48 "The level 2 path check reads every file of the pull request"; P64 "The level 2 merge is the path check against the human-only list, then `gh pr merge --match-head-commit <sha>`"
      Evidence: `PathCheckTest.test_failed_read_merges_nothing` passes on `main` at `5e5aa8d` (#362); seen red at Track B's start with the spec's reason.
      broken: the read goes on when pr_files gives a reason (C20.6) → AssertionError: differs: 0, 1
- [x] C20.7 **hold** — The path check's lines and their order are unchanged for a pull request
      whose paths the view gives: `plan.md` first, then a human-only path, then `Oversized:`,
      each a park with the pull request and its head and no merge; a pull request that passes
      waits for its merge as before. The tests pass unedited: `driver/tests/test_gated_merge.py`
      and `driver/tests/test_merge_wait.py` are frozen by C12.20, and
      `driver/tests/test_level_2_merge.py` is unchanged since `59eb96d` (Verify's third line).
      Test: `LevelMergeTest.test_path_check_first`, `LevelMergeTest.test_merges_the_reviewed_head`,
      `GatedMergeTest.test_merged_after_park`, `MergeWaitTest.test_merged_pulled_evidence_waited`.
      Its break, in this spec-change PR: in `driver/loop.py`, find
      `            if path == entry or (entry.endswith("/") and path.startswith(entry)):` and
      replace it with `            if path == entry:` → `test_path_check_first`'s folder case
      does not park.
      Plan: P30 "The driver parks when the pull request touches plan.md or a human-only file, or carries an `Oversized:` line"; P64 "the path check against the human-only list, then `gh pr merge --match-head-commit <sha>`"
      Evidence: `python -m unittest` of the four tests passes on `main` at `59eb96d`, Ran 4 tests, OK, and Verify's third `git diff` prints nothing (proved in this spec-change PR).
      broken: a folder on the human-only list no longer matches (C20.7) → AssertionError: differs: 0, 1, 2
- [x] C20.8 **hold** — These files stay unchanged since `7cf5924`: `driver/__init__.py`,
      `driver/box.py`, `driver/decide.py`, `driver/home.py`,
      `driver/issues.py`, `driver/livecheck.py`, `driver/lock.py`, `driver/preflight.py`,
      `driver/review.py`, `driver/settings.py`, `driver/stream.py`, `driver/tree.py`,
      `driver/hooks`, `driver/docker`, `driver/tests/test_once.py`,
      `driver/tests/test_box_session.py`, `driver/tests/test_status.py`,
      `driver/tests/test_status_trial.py`, `driver/tests/test_trial_record.py`,
      `driver/tests/test_trial_ten.py`, `docs/trial/day-08.md`, `docs/trial/day-10.md` and
      `docs/trial/run.jsonl`. `tooling/test_token_usage.py` keeps the lines it has at `7cf5924`,
      all but its `HERE = ` line, wherever it lives, `tooling/` or `tooling/tests/`. So do the
      thirty-nine files C19.6 names: `driver/decide.py`, `driver/home.py` and the thirty-seven
      test files under `driver/tests/` that Verify's fourth line names.
      Test: Verify's first and fourth lines, each a `git diff`, and its `HERE = ` line.
      Replaces: C19.5 — was: the same first list of files and `driver/github.py`, unchanged since `7cf5924`.
      Replaces: C19.6 — was: the same thirty-nine files, held in Day 19's spec, where the frozen-files check gave it C19.5's line too, and with it `driver/github.py`.
      Its breaks, in this spec-change PR: in `driver/__init__.py`, find `decides its next step`
      and replace it with `decides its step` → the first diff prints the changed line; in
      `driver/tests/test_decide.py`, find `    unittest.main()`, its last line, and replace it
      with the same text, two spaces and `#` → the fourth line's diff prints the changed line.
      Plan: none — a freeze keeps other Days' criteria in force; it serves no commitment of its own
      Evidence: Verify's first and fourth lines, `git -c core.safecrlf=false diff --exit-code 7cf5924` on each list, print nothing, and its `HERE = ` line exits 0, on `main` at `59eb96d` (proved in this spec-change PR).
      broken: a driver file outside the edited ones (C20.8) → +"""The driver: reads a project's state and decides its step (plan.md)."""
      broken: a byte added to driver/tests/test_decide.py (C20.8) → +    unittest.main()  #
- [x] C20.9 **hold** — At level 1, `on` reads neither the classic protection of `main` nor its
      rulesets: the first value of C15.9's test, the `gh api` calls to
      `branches/main/protection` and `rules/branches/main`, is empty. Track B narrows that
      test's filter to those two calls and changes nothing else in it (In scope); this
      criterion's break reports the same before and after that edit, which CI's replay shows
      on Track B's pull request.
      Test: `LevelStartTest.test_level_1_ignores_waived`.
      Its break, in this spec-change PR: in `driver/loop.py`, find `    if in_force >= 2:` and
      replace it with `    if (github.protection(project, args.gh), in_force)[1] >= 2:` → the
      protection is read at every level, and the test's first value is no longer empty.
      Plan: none — level 1 is unchanged by this Day, as C15.9 says of Day 15; the hold keeps the test Track B edits failing for its first half
      Evidence: `python -m unittest driver.tests.test_level_2_start.LevelStartTest.test_level_1_ignores_waived` passes on `main` at `59eb96d`, Ran 1 test, OK (proved in this spec-change PR).
      broken: level 1 reads the protection (C20.9) → AssertionError: differs: 0
- [x] C20.10 **new** — `main()` holds the two settings for as long as it runs and puts the
      environment back. `run-steps.py` is loaded in the test's process, as
      `driver/tests/test_dry_run.py:110-112` loads it; the `GIT_CONFIG_` keys of `os.environ`
      are `GIT_CONFIG_COUNT` "1", `GIT_CONFIG_KEY_0` "user.nickname" and `GIT_CONFIG_VALUE_0`
      "m"; `switches.halt` is replaced by a function that keeps the `GIT_CONFIG_` keys it sees
      in `os.environ`, and `main(["halt", "--state", <a temporary folder>])` is called.
      (a) The function returns 0: it saw the count "3", the maintainer's pair at 0,
      "core.hooksPath" and `<nohooks>` at 1 and "core.fsmonitor" and "false" at 2; `main()`
      returns 0; and after it the keys are the three it was called with.
      (b) The function raises `RuntimeError`: `main()` raises it, and after it the keys are
      those three.
      Red today: `python -m unittest driver.tests.test_host_git.HostGitTest.test_main_sets_and_puts_back`
      fails, `AssertionError`: in (a) the function saw the three keys `main()` was called
      with, the count "1". What follows `main()` in (a) and (b) is true today beside it.
      The test does not import `driver.hostgit`, which would turn it red by
      `ModuleNotFoundError`: it compares `<nohooks>` where a value ends in `/nohooks`.
      Test: `HostGitTest.test_main_sets_and_puts_back`.
      Its break, in Track A: `main()` does not put the environment back → after it, in (a) and
      in (b), the keys are the seven it held while it ran.
      Plan: N47 "Every git command the host runs on the project's checkout turns the checkout's hooks and `core.fsmonitor` off"
      Evidence: `HostGitTest.test_main_sets_and_puts_back` passes on `main` at `5e5aa8d` (#361); seen red at Track A's start with the spec's reason.
      broken: main() does not put the environment back (C20.10) → AssertionError: Tuples differ: ('count 3', 0, 'count 3', 'RuntimeError', 'count 3') != ('count 3', 0, 'count 1', 'RuntimeError', 'count 1')

## Verify
```bash
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/__init__.py driver/box.py driver/decide.py driver/home.py driver/issues.py driver/livecheck.py driver/lock.py driver/preflight.py driver/review.py driver/settings.py driver/stream.py driver/tree.py driver/hooks driver/docker driver/tests/test_once.py driver/tests/test_box_session.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_trial_record.py driver/tests/test_trial_ten.py docs/trial/day-08.md docs/trial/day-10.md docs/trial/run.jsonl
python -c "import subprocess,sys,os; p=[f for f in ('tooling/test_token_usage.py','tooling/tests/test_token_usage.py') if os.path.exists(f)]; k=lambda s:[l.rstrip('\r') for l in s.splitlines() if not l.startswith('HERE = ')]; old=subprocess.check_output(['git','show','7cf5924:tooling/test_token_usage.py'],text=True,encoding='utf-8'); sys.exit(0 if len(p)==1 and k(old)==k(open(p[0],encoding='utf-8').read()) else 1)"
git -c core.safecrlf=false diff --exit-code 59eb96d -- driver/tests/test_level_2_merge.py
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/tests/test_once_outcome.py driver/tests/test_once_run.py driver/tests/test_runlog.py driver/tests/test_runlog_end.py driver/tests/test_once_halt.py driver/tests/test_halt_race.py driver/tests/test_once_stop.py driver/tests/test_session_bound.py driver/tests/test_box_command.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_level_2_sentence.py driver/tests/test_on.py driver/tests/test_contract.py driver/tests/test_decide.py driver/tests/test_dry_run.py driver/tests/test_tree.py driver/tests/test_config.py driver/tests/test_halt.py driver/tests/test_halt_report.py driver/tests/test_home.py driver/tests/test_hooks.py driver/tests/test_off.py driver/tests/test_once_park_issues.py driver/tests/test_once_parks.py driver/tests/test_preflight.py driver/tests/test_recovery_table.py driver/tests/test_lock_takeover.py driver/decide.py driver/home.py driver/tests/test_failures.py driver/tests/test_runlog_fix.py driver/tests/test_wait.py driver/tests/test_kit_copy.py driver/tests/test_lock.py driver/tests/test_live_cli.py driver/tests/test_live_once.py driver/tests/test_usage_limit.py driver/tests/test_issues.py
python -m unittest driver.tests.test_host_git driver.tests.test_path_check driver.tests.test_level_2_merge driver.tests.test_gated_merge driver.tests.test_merge_wait driver.tests.test_level_2_start.LevelStartTest.test_level_1_ignores_waived
```

## Notes
- The design is the main session's, not asked: one place sets the two settings for every
  program the driver starts, where an argument on each git command would have touched five
  frozen files and left `gh`'s and `spec-drift.py`'s git out; a git call added later gets them
  without being told, and a session start added later that forgets to take them off loses the
  project's hooks in that session, which fails safe. The files come from GitHub's REST list
  because `gh pr view` and GraphQL's `files` give no old path.
- The 3000 is read, not run: no pull request at hand has that many files. The driver does not
  count the list against the pull request's `changedFiles`; my choice, not asked: it would add
  a field to `pr_state`'s command and result, which every frozen fake and caller reads.
- A files list read just after a push may lag the head; nothing here waits for it. The checks
  and the reviewer run between a push and the merge wait.
- **Assumed** — git gives `GIT_CONFIG_COUNT` pairs precedence over configuration files:
  `git config --show-origin core.fsmonitor` in a clone whose `.git/config` names a program, with
  the pairs set → `command line:	false` (git version 2.54.0.windows.1, 2026-12-11). git's
  `git-config` manual, "ENVIRONMENT": "These environment variables will override values in
  configuration files, but will be overridden by any explicit options passed via `git -c`"
  (read, from git 2.31).
- **Assumed** — the programs run without the pairs and not with them: in a scratch clone with
  the four programs of C20.1, `git status --porcelain` ran `fsmonitor`; `git switch`
  `fsmonitor`, `post-checkout` and `reference-transaction`; `git fetch origin`
  `reference-transaction`; `git merge --ff-only origin/main` `post-merge` and
  `reference-transaction`; with the pairs set, and `core.hooksPath` an empty folder, the same
  five commands ran none (git version 2.54.0.windows.1, 2026-12-11) | not run on Linux: Track
  A's test runs it in CI.
- **Assumed** — on `main` at `59eb96d` the driver runs them: the probe of C20.1 (a) printed
  `"ran": ["fsmonitor", "post-checkout", "post-merge", "reference-transaction"]` and (b)
  `"ran": ["fsmonitor"]`; with the change prototyped, `[]` for both, and in (a) the session's
  environment held the one pair the probe started the driver with (2026-12-11).
- **Assumed** — `gh pr view 338 --json files,changedFiles` on this repository → 100 files of
  `changedFiles` 132, none under `scripts/`; `gh api "repos/{owner}/{repo}/pulls/338/files"
  --paginate` → one JSON list of 132 rows, 69 of them `renamed` with a `previous_filename`, 62
  of those under `scripts/`; with `?per_page=100` after `files`, the same 132 rows and 69 old
  paths in one list (gh version 2.93.0, 2026-12-11). `gh api --include` of that command,
  counting its `HTTP/` lines → 2 requests for the 132 rows, and 2 without `?per_page=100`
  as well: `gh` asks 100 rows under `--paginate` already, and the command says so itself
  (the spec-auditor's run at the recheck, 2026-12-11).
- **Assumed** — `gh api` exits non-zero when GitHub refuses the read:
  `gh api "repos/{owner}/{repo}/pulls/999999/files" --paginate` → exit 1,
  "gh: Not Found (HTTP 404)" (gh version 2.93.0, the spec-auditor's run, 2026-12-11).
- **Assumed** — the files call stays within GitHub's rate limit | computed, not run: at the
  default `--poll 30` a wait reads 120 times an hour, and one read of a pull request of 3000
  files is 30 requests of 100 rows, which parks at the first read; a pull request of 1000
  files costs 1200 requests an hour, of the 5000 GitHub gives a signed-in user. Past the
  limit a read fails, and the wait ends "cannot read the project" with no merge (C20.6).
- **Assumed** — GitHub's REST "List pull requests files" gives at most 3000 files ("Responses
  include a maximum of 3000 files", GitHub's REST documentation) | not run: no pull request of
  that size; C20.4 (f) and C20.6 (c) run the driver's side on the fake.
- **Assumed** — a filter a session can configure still runs: in the scratch clone, with
  `filter.x.clean` set in `.git/config` and `*.txt filter=x` in `.gitattributes`,
  `git status --porcelain` with the pairs set ran the filter's program (git version
  2.54.0.windows.1, 2026-12-11). Out of scope, H20.1.
- **Departure** — no Track 0. C20.3's test is new and holds before and after the change, which
  CLAUDE.md puts in a Track 0 that lands first. It is one test in the file Track A creates;
  Track A runs it on `main` before the change (green, a hold) and records its break on its own
  code. As on Day 19, a pull request for that one test was judged more than it is worth; my
  choice, not asked. C20.7's tests exist today and are proved in this spec-change PR.
- **Hand-off** H20.1 → the maintainer: with hooks and `core.fsmonitor` off, a session can still
  make the host's git run a program through other keys of the checkout's `.git/config` (seen: a
  `clean` filter on `git status`). `plan.md`, "What this does not stop", says "Day 20 closes
  only the first half of the third": it narrows that half, it does not close it. Closing it
  takes a host that reads the project from a `.git` no session writes; whether that is a Day,
  and the sentence's wording, are the maintainer's. So is N52: its stop lifts when this Day
  closes, while the host's `git status`, run at every step and every dry run
  (`run-steps.py:42`), still runs a program a session can name. Whether a run may start then
  is theirs to say before the close.
- **Hand-off** H20.2 → the maintainer: `tooling/counts/driver-runs.py:59-70` has no pattern for
  "park: #n has 3000 files or more: ", so the dashboard would count that park a fault of the
  driver. It is a pull request the driver may not merge, a park of the maintainer's kind; the
  pattern is one line in an area PR after this Day's close, if they want it.
- **Defect** D20.1 — found: auditor · at: audit · cause: spec · made: Day 20 · catchable: self ·
  the draft said C19.6 could stay as it was; the frozen-files check gives C19.6 the line that
  holds `driver/github.py`, so Track B's pull request would have failed it. C20.8 replaces
  C19.6 too (fixed in this spec-change PR).
- **Defect** D20.2 — found: auditor · at: audit · cause: spec · made: Day 20 · catchable: self ·
  the Tracks table wrote its ranges with "to", which `track-red.py` does not read, so C20.2
  and C20.5 belonged to no track; the ranges now take a dash (fixed in this spec-change PR).
- **Defect** D20.3 — found: auditor · at: audit · cause: spec · made: Day 20 · catchable: self ·
  C20.2 was `new` but its second test, that `main()` leaves the environment as it found it,
  passes on `main`; C20.10 now has the setting seen while `main()` runs, which is red today
  (fixed in this spec-change PR).
- **Defect** D20.4 — found: auditor · at: audit · cause: spec · made: Day 20 · catchable: self ·
  the lines the tracks must keep left out `return None, reason`, which the prototype's read
  wrote twice and Day 06's break finds once, and seven more finds in lines the tracks edit;
  they are listed, and counted on a prototype that keeps them (fixed in this spec-change PR).
- **Defect** D20.5 — found: auditor · at: audit · cause: spec · made: Day 20 · catchable: self ·
  the breaks of C20.2 and C20.3 would have reported the absolute path of `driver/nohooks`,
  one on the recording machine and another in CI's replay; the tests compare `<nohooks>`
  (fixed in this spec-change PR).
- **Defect** D20.6 — found: auditor · at: audit · cause: spec · made: Day 20 · catchable: self ·
  the edit to C15.9's test sat under no criterion of this Day and had no break; C20.9 holds
  it (fixed in this spec-change PR).
- **Defect** D20.7 — found: auditor · at: audit · cause: spec · made: Day 20 · catchable: self ·
  the whole-suite run was quoted for this spec's design, but the prototype it ran on never
  put the environment back and worded one reason differently; the prototype was brought to
  the spec and run again (fixed in this spec-change PR).
- **Defect** D20.8 — found: auditor · at: audit · cause: spec · made: Day 20 · catchable: self ·
  C20.5's Red today said "no park"; on `main` each case ends "park: #12 was closed without a
  merge", and its break was said to flip two cases of the three it flips (fixed in this
  spec-change PR).
- **Defect** D20.9 — found: auditor · at: audit · cause: spec · made: Day 20 · catchable: self ·
  C20.1 cited `test_tree.py:103-114` for the fakes, which are at `110-116` (fixed in this
  spec-change PR).
- **Defect** D20.10 — found: auditor · at: audit · cause: spec · made: Day 20 · catchable: self ·
  "Nothing tests those three" named three of the programs that inherit the settings
  untested; a park's `git status`, the reviewer's reads and `live-check` do too (fixed in
  this spec-change PR).
- **Defect** D20.11 — found: auditor · at: recheck · cause: spec · made: Day 20 · catchable: self ·
  the fix for C20.2's count rule, "not ASCII digits only counts as 0", contradicted "a
  `GIT_CONFIG_COUNT` the maintainer's own shell holds is kept" for ` 1` and `+1`, which git
  reads; the bullet now says such a count is not kept (fixed in this spec-change PR).
- **Defect** D20.12 — found: spec-change PR · at: spec-change PR · cause: spec · made: Day 20 ·
  catchable: self · the audit's fixes left 4 of 11 criteria at `Plan: none`, and
  `plan-links.py`'s own test fails on that warning in `pre-push.py`; I had read the warning
  and gone on. The two freezes are now one criterion, C20.8 (fixed in this spec-change PR).
- **Defect** D20.13 — found: track-reviewer · at: Track A brief · cause: process · made: Day 20 · catchable: track-reviewer · the brief's C20.2 test imported `from driver import hostgit`, which on `main` raises `ImportError`, not the spec's `ModuleNotFoundError`, so its seen-red run would have failed its own expect (fixed in the brief).
- **Defect** D20.14 — found: track-reviewer · at: Track A brief · cause: process · made: Day 20 · catchable: track-reviewer · the brief imported `make_project`, `drift_of` and `DASHED`, which no test used, and ruff's F401 fails on them (fixed in the brief).
- **Defect** D20.15 — found: Track A · at: Track A build · cause: process · made: Day 20 · catchable: track-reviewer · the brief's assertions compared tuples longer than unittest prints whole, which `seen-red.py` refuses (`[47 chars]`); the implementer compared named values instead.
- **Defect** D20.16 — found: self · at: Track A diff · cause: process · made: Day 20 · catchable: self · same-as: D18.40 · I recorded the breaks before the track-reviewer's read of the diff, the reverse of CLAUDE.md's order.
- **Defect** D20.17 — found: track-reviewer · at: Track A diff · cause: process · made: Day 20 · catchable: self · the PR body's draft said 388 changed lines; with the break manifest the diff has 394.
- **Defect** D20.18 — found: track-reviewer · at: Track B brief · cause: process · made: Day 20 · catchable: self · the brief's run list named four globs as every test file that uses the shared fake with a merge wait, leaving out `test_on.py`, `test_phase_chain.py` (which sets `comment_code` partway through a run), `test_runlog_report.py` and the box tests; the brief ran all of `driver/tests/` instead (fixed in the brief).
- **Defect** D20.19 — found: track-reviewer · at: Track B brief · cause: process · made: Day 20 · catchable: self · the brief worded C20.5's break as "a read of `pr_state`'s paths" as if it gave the same view's files; it takes the fake's next view, and the break's `what` now says a pr view is read again (fixed in the brief).
- **Defect** D20.20 — found: track-reviewer · at: Track B brief · cause: process · made: Day 20 · catchable: self · the brief's file list did not allow the `comment_code` condition its section 4 edits, and named `test_merge_wait.py` and `test_gated_merge.py` as frozen by Verify, where C12.20 freezes them (fixed in the brief).
- **Defect** D20.21 — found: self · at: Track B diff · cause: process · made: Day 20 · catchable: self · same-as: D20.16 · I recorded the breaks before the track-reviewer's read of the diff, the reverse of CLAUDE.md's order, one track after recording the same mistake.
- **Defect** D20.22 — found: track-reviewer · at: Track B diff · cause: process · made: Day 20 · catchable: self · the PR body's draft said C20.9's test passed unedited, which this diff edits, and that the recorded breaks kept their reports, where the count checked their finds only (fixed in the body).
- **Departure** — H20.1, decided at the close: the maintainer left H20.1 and H20.2 to my recommendation. No driver run starts on the trial's project at this close, although N52's stop says it lifts here: the host's `git status` still runs a program a session can name (the `clean` filter of H20.1). Phase 4's "Done when" needs a day of the trial's project run from Telegram, so Day 21's spec is where the maintainer settles whether a Day reads the project from a `.git` no session writes first, and `plan.md`'s "closes only the first half of the third" is reworded by a plan-change PR then. A departure from `plan.md`'s N52, recorded here.
- **Hand-off** H20.3 → a light area PR after this close merges (H20.2, decided at the close on my recommendation): the pattern for the park "has 3000 files or more" goes into `tooling/counts/driver-runs.py`.
