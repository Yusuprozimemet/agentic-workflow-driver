# A second `/on` while the first is still starting starts nothing

## What changes
The listener remembers the `on` it started until that process has ended or the driver's lock has
been seen live. Until then an `/on`, or a press of `close and on`, in any later read starts nothing
and is answered `a run is starting`, as a second one in the same read is today (C24.11). Before,
`starting` lasted one read: a second `/on` in the next read, before the started run had taken the
driver's lock, started a second `on`, which refused at the lock in `on.log` while the phone was told
`on: started` twice.

## Why
#374, L1, the first of its three limits; Day 24's Notes hold it as "the listener's races, not
fixed" (#398). `on` takes its lock late: it loads the config, checks the bot's file and, with
`container_image`, holds a container (`driver/once.py:98-110`) before `lock.take` (`:134`). The
phone is all the maintainer sees in that time, and its second `on: started` names a run that did
not start.

## In scope
- **The read of the start stays as it is.** Within the read in which `on` was started, today's
  `starting` flag alone decides (`driver/listen.py:133`, `:149`), so C24.11 and C24.14 hold
  unchanged: nothing is asked of the process there. What follows is for later reads only.
- **What is remembered.** The pid `start_on` returned and the time on the listener's own clock when
  it returned, never the `/on`'s date, which is Telegram's clock: in the listener's own memory,
  nothing on disk, and new at each call of `listen.run`. Only a start answered `on: started`: one
  answered `on: not started: <error>` leaves nothing remembered.
- **When it is forgotten.** When the listener sees the driver's lock live at a turn's check
  (`driver/listen.py:91`): the started run has the lock, and the updates are the driver's from
  there. And when the process has ended, asked in a later read before an `/on` or an `on:<n>`
  press is answered.
- **Ended, for a child of the listener.** `start_on` returns the pid (C24.16) and drops its `Popen`
  (`driver/listen.py:226-234`). On POSIX an ended child nobody has waited for is a zombie, which
  still answers `kill -0`, so `lock.lives` reads it as alive (`driver/lock.py:205-213`) until
  something waits for it; `subprocess` does so for a dropped `Popen` when the next one is made, so
  with `lock.lives` alone the first `/on` after a run that ended could be answered
  `a run is starting`. On POSIX the listener asks the child's own status; on Windows, where no
  zombie is left, `lock.lives` with the pid and the remembered time. A child already waited for, by
  `subprocess` or anyone, reads as ended, and no error leaves the ask: one would leave the `/on`
  unanswered (`driver/listen.py:177`).
- **The answers.** In today's order: the halt file first, then starting, then the start. An `/on`
  is answered `a run is starting`; an `on:<n>` press on an open park closes it and is answered
  `closed #<n>; a run is starting`. One switch-log line each, as today.
- **What the code may not move.** `act` is on the size list at 66 lines
  (`tooling/gates/code-size.json`) and may not grow: the asking is a function of its own.
  Fourteen recorded breaks find their text in `driver/listen.py`, thirteen of
  `specs/breaks/day-24.json` and one of `day-25.json`, none pinned: every one of those texts
  stays, once in the file. Three are on lines this change is nearest to:
  `starting = text.startswith("on: started")`, `        if driving(args.state):` and
  `unless=lambda: driving(args.state),`.
- `start_on`, the arguments `on` is started with and every answer's text stay as they are.

## Out of scope
- **L1's other two limits,** which wait for the maintainer: a `/stop` read after the started run
  took the lock is dropped as sent before the run (C24.4, Day 25's Notes), and an `on:<n>` press
  queued before the listener started is acted on.
- A listener stopped and started again before the lock is taken remembers nothing: an `/on` then
  starts a second `on`, which refuses at the lock, as today.
- A run that took the lock and released it between two of the listener's checks is never seen at
  the lock: between its release and its exit an `/on` is answered `a run is starting`, and nothing
  starts. After a run the listener saw at the lock, `/on` starts at once, as today. A lock seen
  only by a read that was overtaken (`driver/listen.py:102`) is seen again at the next turn's
  check, which follows at once, or after `--poll` seconds when `--poll` is under 1
  (`driver/listen.py:108-110`); that read's own sighting forgets nothing.
- An `on` that refuses before the lock (the config, the bot's file) was still answered
  `on: started`, and its refusal is in `on.log` alone, as today. The next `/on` starts again.
- The second `/on` is mirrored on no issue, as the same read's is not today.
- A pid that another process took over: the time of the start is kept so that it can read as
  ended, as `lock.lives` does for a lock. No test takes a pid over.

## Acceptance criteria
Tick each box in the code's PR once its evidence is in the PR body; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").
- [x] S-second-on.1 **new** — `listen.run(turns=2)` with no driver lock, an `/on` in the first read
      and an `/on` in the second, and `start_on` patched to return the pid of a real child of the
      test that is still running: `start_on` is called once, the answers are
      `on: started (pid <p>); its output in <state>/on.log` then `a run is starting`, and the
      switch log holds two `/on` lines with those outcomes.
      Test: `SecondOnTest.test_an_on_in_the_next_read_starts_nothing`
      (`driver/tests/test_second_on.py`).
      Red today: `start_on` is called twice and both answers are `on: started`.
      Its break: the started `on` forgotten at the end of each read → two calls.
      broken: the started on forgotten at the end of each read → AssertionError: differs: answers, calls, log
      Plan: N50 "`/on`"
- [x] S-second-on.2 **new** — The same, with a press `on:43` on an open park in the second read:
      the park is closed, `start_on` is called once, and the press is answered
      `closed #43; a run is starting`.
      Test: `SecondOnTest.test_a_press_in_the_next_read_starts_nothing`.
      Red today: two calls, and the press is answered `closed #43; on: started (pid <p>); …`.
      Its break: the press asks only the read's own flag → two calls.
      broken: the press asks only the read's own flag → AssertionError: differs: answers, calls, log
      broken: a press's start not remembered → AssertionError: differs: answers, calls, log
      Plan: N50 "the park's answers as buttons"
- [x] S-second-on.3 **hold** — `on` is started again, `start_on` called twice, in four cases, each
      compared under its name. **Ended:** an `/on` in the next read after the first child ended and
      nobody waited for it (on POSIX the test leaves it a zombie, waiting with `os.waitid` and
      `WNOWAIT`). **Waited for:** the same, the test having waited for the child. **The lock:** the
      first child still runs, the patched `start_on` writes the driver's lock with the test's own
      pid, a wrap of `lock.lives` removes the file after its first true answer, and
      `listen.run(turns=3)` reads the second `/on` in its third turn. **Not started:** two `/on` in
      one read, the first `start_on` raising `OSError`: answered `on: not started: OSError`, then
      `on: started`.
      Test: `SecondOnTest.test_an_on_after_the_start_is_over_starts`.
      Its breaks: the child's end never asked → one call in the first two cases; the lock's
      sighting not kept → one call in the third; the read's flag set whatever the start answered →
      `a run is starting` in the fourth.
      broken: the child's end never asked → AssertionError: differs: ended, waited for
      broken: the lock's sighting not kept → AssertionError: differs: the lock
      broken: the read's flag set whatever the start answered → AssertionError: differs: not started
      Plan: N50 "`/on`"

## Verify
```bash
python tooling/gates/test-parallel.py "test_second_on.py"
python tooling/gates/test-parallel.py "test_listen.py"
python tooling/gates/code-size.py
```

## Notes
- **Two halves are seen on POSIX alone.** A listener that asks `lock.lives` and nothing more passes
  S-second-on.3's ended case on Windows and fails it on Linux (the auditor tried it: `differs:
  ended`); one that lets the error of a child already waited for out passes the waited-for case on
  Windows and fails it on Linux (`differs: waited for`). CI's "Tests" is their check: the recorded
  break, the end never asked, is one both systems catch, and it turns both cases red together.
- **Held by a test of no criterion:** a start made by a press is remembered
  (`SecondOnTest.test_an_on_after_a_press_starts_nothing`), a gap the track-reviewer found.
- **Held by no case:** a failed start leaving nothing remembered across reads (the fourth case is
  in one read, and the press's flag at `driver/listen.py:133` has none), and the remembered time
  being the listener's clock (the tests' dates are far ahead, and no test takes a pid over).
- **The reds were seen on `main` at `b58151ba`** with a scratch test, not committed, and again by
  the spec-auditor on Windows and Linux: one listener, two turns, the second update held back by
  the fake server's gate until the first start, the children real. It reported
  `(2, ['started', 'started'])` for S-second-on.1 and `(2, ['started', 'closed #43; started'])` for
  S-second-on.2; S-second-on.3's four cases are true on `main`. The breaks wait for the code: the
  auditor tried them on a stand-in of its own, not with `break.py`.
- **For the test's writer.** The answers hold a pid and a path: compare them by name, as
  `driver/tests/test_listen.py:224` does, so that a break's report replays the same. Borrow
  `ListenTest.case` and `ListenTest.listen` as `driver/tests/test_notify_quiet.py:68-71` does;
  inheriting from `ListenTest` runs its seven tests again. `driver/tests/test_on.py` is frozen
  (C25.11): `OnCase` is used unedited.
- C24.11's test stays as it is: its second `/on` is in the same read, and each of its reads is a
  new call of `listen.run`.
- The code comes on `change/second-on`; #374's L1 box stays open for its other two limits.
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · "asked before an `/on` is
  answered" read literally asked the fake pid of C24.11's test inside the read of the start, where
  it reads as ended: `2 != 1`, and a `Replaces:` no short spec may carry (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · nothing said that `act`
  is on the size list at 66 lines and may not grow (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · S-second-on.3's lock case
  named no way to have the lock live for one turn, and the fake server's gates give none (fixed in
  the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · the sighting of the lock
  by an overtaken read was in scope and no case checked it (fixed in the spec's PR: out of scope).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · the zombie was said to
  answer `a run is starting` for as long as the listener runs; `subprocess` waits for a dropped
  `Popen` when the next is made, so it is the first answer (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · no case had a child
  already waited for, where asking its status raises (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · the break "a failed start
  remembered" needed a design the spec does not give, so the one break at hand was red on one
  system only (fixed in the spec's PR: the case is in one read).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · that recorded breaks of
  Day 24 find lines this change edits was unsaid (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · a pid taken over was to
  read as ended with only the pid kept (fixed in the spec's PR: the start's time is kept).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · no criterion held that a
  pid taken over reads as ended (fixed in the spec's PR: out of scope, said so).
- **Defect** — found: auditor · cause: spec · made: none · catchable: auditor · "the time of the start"
  did not say whose clock: the `/on`'s date would pass every test and, read late on Windows, leave a
  live child reading as ended (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: auditor · the fix said three
  recorded breaks find their text in `driver/listen.py`; fourteen do (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: auditor · the waited-for case has
  no break of its own, and its Linux-only half was unsaid (fixed in the spec's PR: Notes).
- **Defect** — found: auditor · cause: spec · made: none · catchable: auditor · no case holds a failed
  start across reads, unsaid (fixed in the spec's PR: Notes).
- **Defect** — found: auditor · cause: spec · made: none · catchable: auditor · "follows at once" is
  false with `--poll` under 1, where the listener sleeps first (fixed in the spec's PR).
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief ran
  both new tests in one `seen-red.py` command, which prints red when only one of them is.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief did
  not ask for the empty case's own `return False`, without which the break of the last line would
  also turn the fourth case red.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief named
  the texts of 7 of the 14 recorded breaks in `driver/listen.py` as all of them.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · no
  test saw a start made by a press remembered: an empty memory there left every test green
  (`test_an_on_after_a_press_starts_nothing` does).
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · the
  PR's draft left out one thing no case holds, and gave the pid taken over as the Notes' item, which
  is out of scope.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · the
  PR's draft said the phone never names a run that did not start; an `on` that refuses before the
  lock is still answered `on: started`.
- **Defect** — found: self · cause: implementation · made: none · catchable: self · the criteria were
  ticked with no `broken:` line under them; `pre-push.py`'s rehearsal of the replay refused it.
