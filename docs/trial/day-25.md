# A day of bearing from the phone: Day 28, 2026-12-21

The record of Day 25's Track L (`specs/day-25-the-phone-that-says-what-is-happening.md`, C25.18
and C25.19). From 2026-12-21T20:06Z to 21:31Z bearing's Day 28 (Phase 20: `changelog`,
`timeline`, `direction` and `page` with a `--data` that is a file say "not a directory") ran with
every command sent from Telegram: Track 0 (#205), Track A (#206), Track B (#207) and the closing
PR (#210) were opened by the driver and merged by `/merge` from the phone. Times are UTC.

The copies beside this file, read with no network:

- `run-25.jsonl`: lines 295 to 338 of `state/run.jsonl`, as written, from the end audit's
  `start` to #210's `merged` line.
- `switches-25.jsonl`: lines 49 to 71 of `state/switches.jsonl`, as written, from the first
  Telegram `/on` to the last `/merge`.
- `on-25.log`: lines 27 to 61 of `state/on.log`, the output of the four `on` runs the listener
  started; it holds the `told:` lines, one for each message the driver sent the phone.
- `issues-25.json`: `gh issue view <n> --repo Yusuprozimemet/bearing --json number,comments` for
  the run's four issues, #203, #204, #208 and #209, one object each, in a list.

## Set-up

- driver main: 0743a46 (#412, Day 25 Track D), the level-2 `driver.json` lowered to 1 on D23.4;
  no `raise` before or during the day, so `/merge` acted at any count.
- bearing main before: a354da0 (#202, the Day 28 spec, after the plan change #201 at 0d63fc7);
  after: 290192f (#210, Day 28's close).
- container image `agentic-workflow-driver-session:2.1.322`.

Before the day, at the PC and at GitHub: bearing's plan change #201 (Phase 20) and Day 28's spec
#202, written by the main session and merged on the maintainer's word.

## Commands from the phone

Each command was sent from Telegram; the mirror is the comment the driver wrote on the run's issue
(or the park's). Every `merged` line of `run-25.jsonl` carries `"by": "telegram"`.

| Sent | Command | What it did | Mirror |
|---|---|---|---|
| 20:06:54 | `/on` | Phase 19's end audit (`verdict: no plan change`), then park #203 | [#203](https://github.com/Yusuprozimemet/bearing/issues/203#issuecomment-7925291878) |
| 20:08:57, 20:12:35 | `/status` | `mode: on (pid 9196, …)`, while the audit ran | none: the audit has no issue |
| 20:18:22 | `/status` | `mode: off`, on the park | none |
| 20:18:42 | `close and on` on #203 | closed #203, `on` started | [close](https://github.com/Yusuprozimemet/bearing/issues/203#issuecomment-7925307961), [on](https://github.com/Yusuprozimemet/bearing/issues/204#issuecomment-7925353944) |
| 20:28:33 | `/merge` | merged #205 at d06716b | [#204](https://github.com/Yusuprozimemet/bearing/issues/204#issuecomment-7925594871) |
| 20:40:23 | `/merge` | merged #206 at d5c9d69 | [#204](https://github.com/Yusuprozimemet/bearing/issues/204#issuecomment-7925899443) |
| 20:51:54 | `/merge` | merged #207 at d823e50 | [#204](https://github.com/Yusuprozimemet/bearing/issues/204#issuecomment-7926198690) |
| 21:07:55 | `/watch` | progress messages on | [#204](https://github.com/Yusuprozimemet/bearing/issues/204#issuecomment-7926611470) |
| 21:08:54 | `/quiet` | no progress messages until `/watch` | [#204](https://github.com/Yusuprozimemet/bearing/issues/204#issuecomment-7926639924) |
| 21:09:42 | `/status all` | answered (the switch log records it as `/status`) | [#204](https://github.com/Yusuprozimemet/bearing/issues/204#issuecomment-7926655670) |
| 21:10:10 | `/watch` | progress messages on | [#204](https://github.com/Yusuprozimemet/bearing/issues/204#issuecomment-7926671493) |
| 21:10:42 | `/stop` | killed the close's session at 21:10:56 (`halt: Telegram /stop; the session is stopped`), halted | [#204](https://github.com/Yusuprozimemet/bearing/issues/204#issuecomment-7926689857) |
| 21:12:01 | `/on` | park #208, `the project is on day-28/close-the-day, not on main` | [#208](https://github.com/Yusuprozimemet/bearing/issues/208#issuecomment-7926769635) |
| 21:14:00 | `close and on` on #208 | closed #208, `on` started; the close ran again | [close](https://github.com/Yusuprozimemet/bearing/issues/208#issuecomment-7926772998), [on](https://github.com/Yusuprozimemet/bearing/issues/209#issuecomment-7926827468) |
| 21:15:30 | `close and on` on #208, again | `#208 is not an open park`; the listener logged `no press answer: telegram: HTTP 400` | none |
| 21:30:54 | `/merge` | merged #210 at 26a43cb; the driver told `done: Day 28 closed, #210's evidence run is green` | [#209](https://github.com/Yusuprozimemet/bearing/issues/209#issuecomment-7927248336) |

## What the phone was told

From `on-25.log`, each `told:` line one message: for each of the four pull requests a `started:`,
an `opened: #` and a `ready: # … waits for your merge`; at the end `done: Day 28 closed, #210's
evidence run is green`. The merges were told by `/merge`'s own answer (`merged #205 at d06716b`
and so on, in `switches-25.jsonl`), not by a `told: merged: #` line: `driver/loop.py` tells
`merged: #` only for a merge that was not a `/merge` ("A /merge's own answer already told the
maintainer").

## At the PC

Each act at the PC, in order. Nobody else was at the PC: the maintainer was away and asked the
main session (this repository's Claude Code session) to act for them.

| At | Act | Why |
|---|---|---|
| 20:06 | `listen` | to start the day; started by the main session on the maintainer's word, not by the maintainer |
| 21:11:38 | `clear` | the `/stop`'s halt; asked by the maintainer |
| about 21:14, after park #208, before the step's start at 21:15:46 | `git switch main; git branch -D day-28/close-the-day` | park #208's own case: the project was left on the killed session's branch |

No `raise`: the level stayed 1. The listener was stopped at the PC after `done:`, on the
maintainer's word, at about 21:40.

## Steps and costs

From `run-25.jsonl`: Phase 19's end audit, $0.97 (`verdict: no plan change`); Track 0, $0.73, its
review $0.25, 0 blockers; Track A, $0.58, review $0.25, 0 blockers; Track B, $0.57, review $0.29,
0 blockers; the close killed by `/stop` after 16 minutes, no cost logged; the close again, $1.47,
review $0.43, 0 blockers. Logged in all: $5.54. Every review session had one refused `Bash` call
(`denials: 1`; a `git fetch` of the pull request's head, or a `sed` of a tool-output file).

Between steps: median 2m27s over 3. From a merge to the next step's `start`
(`runlog.gaps`): 2m20s after #205, 2m33s after #206 (the longest), 2m27s after #207. #210's merge
ended the day. None is under 2 minutes, so C25.19 is not met: Day 24's 8m28s and 8m32s came down
to about 2m30s, short of the aim (Hand-off H25.3: the next saving is the driver's own git
commands between a merge and a start).

## Departures

1. **C25.19 is not met**: three gaps, all over 120 s (above). `TrialTwentyFiveTest` keeps the
   criterion as written and expects it to fail.
2. **C25.18's `told: merged: #` line**: the driver does not send it after a `/merge`, by design
   (`driver/loop.py`, `merged()`); the phone got the merge in `/merge`'s answer. The test reads
   the merge as told when either line is there.
3. **C25.18's park command**: park #208 named no command (it says only "Close this issue to let
   the driver go on"), and the branch held the killed session's commit 428f4eb, so `git branch
   -d` would refuse it; `-D` was run, the maintainer's choice.
4. **`listen` was started by the main session**, and the main session watched the run, on the
   maintainer's request; the spec has the maintainer start it and the main session not watch.
   The main session reminded the maintainer once to send the `/stop`, which the spec's "Nobody
   tells the maintainer what to send" rules out.

## What the day turned up

1. **The gap is about 2m30s**: Day 24's 8m30s is gone, the 2-minute aim is not reached.
2. **A `/stop` park names no command**, though the project is on a branch with an unmerged
   commit: the maintainer has to know to switch and force-delete it.
3. **`/status all` is recorded as `/status`** in the switch log; only the issue's mirror tells
   them apart.
4. **A second press of `close and on`** answers "not an open park", and the press itself got
   `HTTP 400` from Telegram: harmless, but the phone shows nothing for it.
5. **`/status` is not mirrored while the audit runs** (20:08, 20:12: no issue yet), **nor on
   park #203** (20:18).
6. **The run's last issue, #209, stays open** after `done:`.
7. **The reviewer's refused `Bash` call** is still on every review (Day 24's finding 8).
