# A `/stop` during a phone start halts the run, and an old `close and on` press starts nothing

## What changes
Two limits of a start from the phone go.

1. **A `/stop` sent once the phone's start was read halts the run it started.** Before, a run
   counted a command as its own only from the second it took the driver's lock. A `/stop` sent
   after the `/on`, or while a press's park was being closed, and before that second was answered
   `dropped: sent before this run started`, and the run went on.
2. **A press of `close and on` that waited at Telegram from before the listener started is
   ignored:** its park stays open, nothing starts and nothing is answered, as a command sent before
   the listener started is dropped today. Before, it closed the park and started `on`.

## Why
#374, L1, the last two of its three limits (the first is
[`second-on.md`](second-on.md)). The first loses an emergency stop in the seconds in which the
maintainer is most likely to regret a start. The second starts a run nobody is asking for now. The
maintainer chose both behaviours on 2026-12-25.

## In scope
- **A run started from the phone takes every command it reads as its own.** `on` is given
  `--telegram-on` only by the listener, which acknowledges every update it read, the `/on` or the
  press included, before it acts on any (`driver/telegram.py`, `read_each`). What the started run
  then reads came after that read, so no date is compared. The date of `--telegram-on` is not
  compared either: for a press it is the PC's clock after the park was closed, so a `/stop` sent
  while it was being closed is older. This is decided once, where the lock is taken
  (`driver/once.py`, `locked`); the comparison in `driver/phone.py` stays as it is.
- This holds for every command, not `/stop` alone: one sent in those seconds is answered as any is
  at the run's first read. The run has no issue yet there, so a `/status` is answered with
  `(no run's issue to mirror on)` and a `/note` with `no run's issue to note on`, its text not kept;
  before, both were answered `dropped`.
- **A run started at the PC keeps today's rule** (C24.4): a command dated before the lock is
  answered `dropped: sent before this run started`.
- **The listener's first read is the queue.** A press has no date, so the listener tells an old one
  by the read it comes in: the first read that Telegram answers, asked with a timeout of 0, so that
  a press made while the listener waits is never in it. `on:<n>` presses in it are acknowledged and
  dropped, with no answer, no close, no start and no switch-log line. A read that failed leaves the
  next one the first.
- **When a driver runs,** the updates are the driver's (C24.12): once the listener has seen the
  driver's lock live, no later read is the queue, so that the `close and on` of the park a run
  ended with is acted on.
- `close:<n>` presses and dated commands in the first read are treated as today.

## Out of scope
- A press made between the listener's start and the end of its first answered read is ignored with
  the old ones: a moment, or as long as Telegram cannot be reached. The park stays open, so it can
  be pressed again.
- Telegram answers at most 100 updates a read: an old press behind 100 others is acted on.
- A `close:<n>` press queued before the listener started still closes its park.
- C24.14 says `on:<n>` closes its park and starts `on`, and Day 24's Risk that a stale press is
  acted on; `verdict-asked-once.md` leaves what replaces that to the maintainer, who chose it here.
  C24.14 stays true of every press but one that waited from before the listener's start.
- `--telegram-on` typed by hand takes every waiting command as the run's own.

## Acceptance criteria
Tick each box in this PR once its evidence is in the PR body; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").
- [x] S-phone-start-limits.1 **new** — `on --telegram-on <date>` with a `/stop` dated one second
      before the lock's `started`, once with `<date>` before the `/stop` (an `/on`) and once after
      it (a press): the halt file says `Telegram /stop`, no session starts, and the only answer is
      the halt's.
      Test: `PhoneStartTest.test_a_stop_before_the_lock_halts_a_phone_start`
      (`driver/tests/test_phone_start_limits.py`).
      Red today: the answer is `dropped: sent before this run started`, there is no halt file and a
      session starts.
      broken: a phone start keeps the lock's second → AssertionError: differs: on code, on halt, on last, on sent, on sessions, press code, press halt, press last, press sent, press sessions
      Plan: N54 "`/stop` halts as a `STOP` issue does"
- [x] S-phone-start-limits.2 **hold** — The same `/stop` with `on` started at the PC, without
      `--telegram-on`, is answered `dropped: sent before this run started`; no halt file is written
      and the step's session starts.
      Test: `PhoneStartTest.test_a_stop_before_the_lock_is_dropped_at_the_pc`.
      broken: a start at the PC takes every command too → AssertionError: differs: pc code, pc halt, pc sent, pc sessions
      Plan: N54 "a command sent before the run started is dropped"
- [x] S-phone-start-limits.3 **new** — A press `on:43` on an open park waiting before `listen.run`
      closes nothing, starts nothing, is not answered, writes no switch-log line and is
      acknowledged; the first `getUpdates` asks a timeout of 0 with `--poll` 30; and the press is
      ignored too when the first read fails and the second serves it.
      Test: `PhoneStartTest.test_a_queued_on_press_is_ignored`.
      Red today: the park is closed, `start_on` is called, the press is answered and the timeout is
      25.
      broken: the queue keeps its on presses → AssertionError: differs: failed closes, failed sent, failed starts, queued answered, queued closes, queued log, queued sent, queued starts
      broken: the queue read with the long poll → AssertionError: differs: queued timeout
      broken: a failed read ends the queue → AssertionError: differs: failed closes, failed sent, failed starts
      Plan: N50 "the park's answers as buttons"
- [x] S-phone-start-limits.4 **hold** — Four things stay: a press `on:43` served in the second
      read closes the park and starts `on`; a `close:41` press in the first read closes its park,
      and an `/on` dated after the listener's start in that read starts `on`; a press `on:43`
      in the first read after a driver's lock was seen live closes the park and starts `on`; and
      the second `getUpdates` asks a timeout of 25 with `--poll` 30.
      Test: `PhoneStartTest.test_what_the_first_read_still_does`.
      broken: the queue drops a close press too → AssertionError: differs: first read closes
      broken: every read is the queue → AssertionError: differs: long poll timeouts, second read closes, second read starts
      broken: a driver seen leaves the queue → AssertionError: differs: after a driver closes, after a driver starts
      broken: the later reads lose the long poll → AssertionError: differs: long poll timeouts
      Plan: N50 "the park's answers as buttons"

## Verify
```bash
python -m unittest driver.tests.test_phone_start_limits
python tooling/gates/test-parallel.py "test_listen.py"
python tooling/gates/test-parallel.py "test_second_on.py"
```

## Notes
- Two tests of `driver/tests/test_listen.py` (C24.12, C24.14) and one of
  `driver/tests/test_second_on.py` served an `on:<n>` press in the listener's first read, which is
  now the queue: the press is served from the second read on. What each asserts is unchanged.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief's only
  gate for a later read counted every read of the fake, so in `test_one_reader_at_a_time`, whose fake
  has two reads behind it, the press would have come in the first read (fixed in the brief).
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief's
  `--expect` matched any failure of `same`, so a wrong fixture would have passed as the red (fixed in
  the brief).
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the spec said a
  `/note` in those seconds is answered as a later one; the run has no issue yet, so it is not noted
  (fixed in this PR).
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · no test saw the
  listener's later reads keep their long poll: a timeout of 0 on every read left all green (fixed
  in this PR).
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · the PR's draft
  spoke of a press days old; Telegram keeps an update 24 hours at most (fixed in the PR).
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the spec and the PR's
  draft weighed C24.4 and not C24.14, whose words the second change narrows (fixed in this PR).
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · Verify left out
  `test_second_on.py`, which the change edits (fixed in this PR).
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · `--telegram-on`'s
  help did not say that the run takes every waiting command as its own (fixed in this PR).
