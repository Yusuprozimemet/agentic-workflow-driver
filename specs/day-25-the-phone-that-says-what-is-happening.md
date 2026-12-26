# Day 25 — The phone that says what is happening

**Phase:** 5 · **Depends on:** Day 24 · **Expected PRs:** 8 (the spec change, Tracks A1, A2, B1, B2, C, D, the close)

## Goal
The driver tells the maintainer's phone each thing that changes what they can do, reads the bot
before every start, leaves a stopped session's end in the run log and one park that names its
command, answers `/status` in a few lines, writes every phone command to the switch log and
starts the next step sooner after a merge; and one more Day of the trial's project runs from the
phone with nobody at the PC (N58 to N64; Phase 5's "Done when").

## Why
Day 24's trial ran from the phone, but the main session at the PC told the maintainer each
moment: when a pull request was ready, when a step had started, what to send next (H24.1). A
`/stop` sent during the read before a step did not stop the step from starting (H24.6), and
the stopped session left two parks behind (H24.7). `/status` listed every step since Day 13
(H24.2), `/status` and `/note` during a run were not in the switch log (H24.3), and 7.5 to 10
minutes passed before each step. `plan.md` ("What to build", item 11; Recovery, "What a stop
leaves"; "Course correction after Phase 4") decided what each becomes, on 2026-12-20. This spec
takes issue #399's items 1 to 5 and 12, with H23.1 and H24.10.

What this spec decided where `plan.md` left it to the spec (each is in the spec-change PR's
"Where to look", for the maintainer to overrule):
- **`halt` at the PC writes no end line.** N61 names a `/stop` and a `STOP` issue. `halt` is
  run at the PC, where the park it leaves is answered; taking it in would replace C04.12 and
  release the frozen `test_once_halt.py`. It stays as it is (Hand-off H25.1).
- **`/quiet` mutes the progress messages, not a park's message nor a halt's.** A park's message
  carries the buttons that answer it (C24.8), and a halt needs `clear` at the PC: muting them
  would strand a run.
- **The bot is not read while `spec-drift.py` runs,** as P20 says. It is read when that read
  ends, before the session starts, so a `/stop` sent during the read is answered when the read
  ends.
- **A merge made by `/merge` is told once,** by the command's own answer.
- **`/status all` is sent in as many messages as it needs,** each within Telegram's 4,096
  characters, since one message cut there is not "the full list".
- **The line for other text stays** `this driver takes /status, /stop, /note, /merge and /on`:
  C24.4 pins it, and naming `/quiet` and `/watch` there takes a `Replaces:` of its own
  (Hand-off H25.2).
- **"A step's end" is the run log's `merged` line,** written when the driver sees the merge, so
  the maintainer's wait is before it. The trial's waits were counted the same way.
- **The read's command changes, and C21.4 is replaced for it.** `plan.md` says a fix "has to
  stay inside C21.4 and N53 (the read runs in the box)": the read stays in the box, but C21.4
  also pins the command after the image, and the read on a copy needs another (C25.16).
- **`still running` is sent in every wait, the wait for the maintainer's merge included,** every
  20 minutes until `/quiet`.
- **One message more than the plan lists:** `waiting: the usage limit, until <HH:MM>Z` when a
  usage limit's wait begins, so that `still running` does not name a session that is not running
  for up to six hours.
- **The park's command is a comment on its issue, not a line of its body:** C07.15 pins the
  body whole.

## In scope

### Track 0 — measured before this spec, no PR
Run 2026-12-20 by this spec's session, with reads only: Docker 29.9.3, image
`agentic-workflow-driver-session:2.1.322`, bearing clean on `main` at `4d9f6c5` (152
first-parent commits), `git status --porcelain` and `HEAD` the same before and after. It is not
a row of the Tracks table: a Track 0 with no pull request made `spec-drift.py` name it as the
next step all of Day 24.
- The driver's own command for the read (`driver/preflight.py:56-79`), with an empty `/out`:
  530.1 s. Again with the same `/out`, so with the cache the first run wrote (6.5 MB): 364.6 s.
  Both exit 0 and give the same `now.next_step`. The driver gives each read a new temporary
  folder (`driver/preflight.py:88`), so today every read is the cold one.
- Where the cold run's time goes, from a wrapper that times each child process: 328.6 s
  blocked on the one `git cat-file --batch` (34,724 reads, about 9.4 ms each), 84.2 s in 153
  `git grep`, 34.8 s in 604 `git diff --numstat`, 19.0 s in 459 `git ls-tree`, 19.0 s in one
  `gh run list --limit 5000`, 18.1 s in Python itself. Warm, the `cat-file` reads are still
  327.3 s: the script's cache holds the other git calls and not those reads.
- One read of a file version through that pipe took 7 to 19 ms in the box and 0.75 to 1.6 ms
  on the host: the project is a bind mount of a Windows folder
  (`type=bind,source=<project>,target=/work`, `driver/preflight.py:56-79`).
- A container that runs `git --version`: 0.80 s, 0.95 s, 2.01 s (min, median, max of five);
  `git status --porcelain` in `/work`: 1.49 s, 1.58 s, 1.61 s.
- Read from the code, not timed: from a merge seen to the next step's `start` line the driver
  runs the read once (`driver/loop.py:676`), 23 git commands in a container each
  (`run-steps.py:44-49` three times, `driver/tree.py:44-50`, `driver/preflight.py:168-171`), a
  probe container (`driver/box.py:40-48`) and a `claude --version` container
  (`driver/once.py:1054`). `plan.md` says the driver reads twice there; the second read
  (`driver/once.py:880`) runs only when the start itself moves the checkout
  (`driver/once.py:872-878`), which after a merge it does not (Notes).
- The same read on a copy of the checkout inside the container, bearing mounted read-only
  (`sh -c 'cp -a /work /tmp/w && cd /tmp/w && python scripts/spec-drift.py --out
  /out/spec-drift.json --cache /out/cache.json'`): 144.8 s cold, of which the copy 29.7 s (21 MB,
  2,373 files), and 79.9 s and 81.0 s with the cache kept, of which the copy 39.1 s and 41.2 s.
  The 34,724 `cat-file` reads take about 6 s there. Warm, the script's 40 s are 18.3 s in `gh
  run list`, 12.8 s in Python and 5.9 s in `cat-file`. The parsed `spec-drift.json` equals the
  mounted read's in every key but `now.generated`, and every `gh` call exits 0 (153 pull
  requests, 1,234 runs).

### Track A1 — the messages (C25.1-C25.4)
- **A new `driver/notify.py`**, plain code, no session and no agent. `tell(args, text)` sends
  `text` with `telegram.answer` (`driver/telegram.py:247-249`, which cuts at 4,096 characters
  and returns a reason, never raising) when `args.telegram` is set and `<state>/quiet` is not
  there; it prints `told: <the text's first line>` when sent and `telegram: no message:
  <reason>` when not, the token hidden (`telegram.hidden`, `driver/telegram.py:81`); it catches
  every exception and always returns `None`, so nothing can be decided from it. With the file
  there it sends and prints nothing. With no `telegram` key (`args.telegram` is `None`,
  `driver/once.py:668-673`), and on an `args` with no `telegram` attribute at all (the
  `SimpleNamespace` of the frozen `driver/tests/test_wait.py:67`), it makes no request and
  prints nothing.
- **The events and their texts.** Each is sent beside the run-log write or the print it
  names, after it:

  | Event | Where | Text |
  |---|---|---|
  | a step's session starts | after `runlog.start` in `begin` (`driver/once.py:1057`) | `started: <step>` then `/status shows it; /stop halts` |
  | the session opened its pull request | `driver/loop.py:793`, and `--once`'s `opened:` outcome | `opened: #<n>` then `nothing to send yet` |
  | checks red, a fix starts | after the fix's `runlog.fix` (`driver/loop.py:104`), from `wait_pr` (`driver/loop.py:159-172`) | `checks red: #<n>, fix round <r> of 2` then `nothing to send yet` |
  | the reviewer has blockers, a fix starts | after the fix's `runlog.fix` (`driver/loop.py:104`), from `wait_reviewed` (`driver/loop.py:246-254`) | `review: #<n>, blockers <b>, fix round <r> of 2` then `nothing to send yet` |
  | the pull request waits for the maintainer's merge | the first time `wait_merge` sets `record["waited"]` for a head (`driver/loop.py:427-428` sets it at every poll): once a head | `ready: #<n> waits for your merge` then `/merge merges it` |
  | the merge is seen | after `runlog.merged` (`driver/loop.py:382`), unless `by` is `telegram` | `merged: #<n>` |
  | a `STOP` issue halts | in `stop_session` before the kill (`driver/once.py:288-333`), in `read_switches` (`driver/loop.py:47-58`) and in the usage limit's wait (Track B1) | `halted: STOP issue #<n>` |
  | the Day's closing pull request merged and its evidence run is green | after `wait_evidence` (`driver/loop.py:452`), when the step's sentence is `Day NN: the closing PR` (`driver/steps.py:73`) | `done: Day <NN> closed, #<n>'s evidence run is green` |

  The text's two lines are joined by a newline. A park's message is Day 24's (`park_issue`,
  `driver/once.py:131-141`: the line, `#<n>` and the two buttons) and a `/stop`'s answer is
  Day 23's (`halted: Telegram /stop`, `driver/once.py:280-285`): both are sent with or without
  `<state>/quiet`, and so is `halted: STOP issue #<n>`, which goes through `telegram.answer`
  and not through `tell`. A start refused because a `STOP` issue is open (`ready()`,
  `driver/once.py:816-818`: `cannot start: halted: ...`, exit 2) sends nothing: no run began.
- **No message** for the start of a reviewer's or an audit's session (their start lines carry
  the prefix `review` or `audit`, `driver/review.py:140`, `driver/audit.py:116`), for a pull
  request found open at a start, for a level 3 chain, nor for a second round's park, which is a
  park.
- **Days 23 and 24's tests.** With messages on, 14 of their tests fail (the spec-auditor ran a
  stand-in): `test_file_in_a_mounted_folder_refused`, `test_merge_only_when_waited`,
  `test_merge_the_waited_pr`, both tests of `test_telegram_park.py`,
  `test_token_in_no_file_call_or_line`, `test_old_foreign_and_other_text`,
  `test_status_answered_during_a_session`, `test_note_on_the_runs_issue`,
  `test_on_while_a_run_goes`, `test_stop_between_steps`, `test_stop_during_a_session`,
  `test_stop_in_the_merge_wait` and `test_stop_with_issue_calls_failing`. Each gets
  `<state>/quiet` in its set-up and keeps every assertion (C25.4): with the mute in, all 31
  tests of `test_telegram*.py` and the 7 of `test_listen.py` pass.

### Track A2 — still running, `/quiet` and `/watch` (C25.5-C25.6)
- **`notify.still(args, now=None)`**: when `notify.STILL_SECONDS` (1200) have passed since
  the last text `tell` sent, or since the last `still running`, it sends through `tell`
  `still running: <m>m since "<the first line of the last text tell sent>"`, `<m>` the whole
  minutes since that text. Before any text was sent in this run it sends nothing. A command's
  answer is not such a text and does not restart the count. It is called at each poll of a
  session (`driver/once.py:499-548`), of `wait_pr` and `poll` (`driver/loop.py:137`, `:290`),
  and of `wait_limit` (`driver/once.py:1131-1144`). The count is kept on `args`, so it ends
  with the run.
- **The usage limit's wait is told when it begins** (`usage_limit`, `driver/once.py:1166-1171`):
  `tell` sends `waiting: the usage limit, until <HH:MM>Z`, the reset's time in UTC, so the
  `still running` lines of that wait quote it.
- **`/quiet` and `/watch`**, for a running driver (`command_answer`, `driver/once.py:196-218`)
  and for the listener (`act`, `driver/listen.py:115-166`). `/quiet` writes `<state>/quiet`
  and is answered `quiet: no progress messages until /watch; parks and halts still come`;
  `/watch` removes it and is answered `watch: progress messages are on`. During a run each is
  mirrored on the run's issue as Day 24's commands are (`mirror`, `driver/once.py:262-277`),
  with the outcomes `quiet` and `watch`. The file stays between runs, so a run started while it
  is there is muted from its start. `clear` does not remove it. A second `/quiet`, and a
  `/watch` with no file, get the same answers and leave things as they are.

### Track B1 — the bot before a start, and in the usage limit's wait (C25.7-C25.8)
- **Before a session starts, in `on`.** The top of the loop reads the switches
  (`read_switches`, `driver/loop.py:30-62`: the halt file, the bot, the `STOP` issues) at
  `:672`, and only `if record is not None`, so not on a run's first pass. It then reads the
  project (`kit_lines`, `:676`), which takes minutes, and from there to the session's start
  nothing reads the bot (`ready` at `:684` reads the halt file and the `STOP` issues,
  `driver/once.py:806-818`). From this track the loop reads the switches once more after the
  project's read and before `once.ready`, on every pass that has a record. What that read
  finds ends the run as the same thing read between two steps does today: a `/stop` writes
  the halt file with `Telegram /stop`, closes the run's issue with its report, is mirrored and
  answered `halted: Telegram /stop`, and the run ends `halt: Telegram /stop; nothing more
  starts`, exit 1 (`driver/loop.py:37-42`); a `STOP` issue ends it `halt: the STOP issue #<n>
  is open; nothing more starts` (`:47-58`), with Track A1's message. No `start` line is
  written, no branch made and no session started. The other commands waiting there are
  answered as in a wait.
- **On a run's first pass there is no record** and `read_switches` cannot run: it reads
  `record["issue"]` (`driver/loop.py:37`, `:40`, `:52`, `:59`). There the new read is the bot
  alone (`bot_stop`, `driver/once.py:153`), and the halt file and the `STOP` issues stay
  `ready`'s, with its lines: the frozen `OnWaitsTest.test_halt_file_ends_the_wait` and
  `test_stop_ends_the_wait` (C07.9, `driver/tests/test_recovery_table.py:199`, `:206`) pin
  `cannot start: halted: ...` and exit 2 for them. A `/stop` found writes the halt file with
  `Telegram /stop`, is answered `halted: Telegram /stop (no run's issue to mirror on)`
  (`mirror`, `driver/once.py:265-266`), and the pass prints `halt: Telegram /stop; nothing
  more starts` and returns 1, with no `finish`, which needs a record too
  (`driver/once.py:1249`).
- **In `--once`** (`once.checked`, `driver/once.py:749-785`), which has no loop: the bot is read
  once, with `bot_stop`, right after `ready`, so before the phase-end audit's session
  (`driver/once.py:760-771`) as before `begin` (`:777`); a `/stop` there gives the same halt
  file, the first pass's answer and line, and exit 1. A `STOP` issue open at a `--once` start
  is refused by `ready` as today (`cannot start: halted: the STOP issue #<n> is open; ...`,
  exit 2).
- **Before the phase-end audit's session** in `on` (`driver/loop.py:705-715`) the loop's new
  read stands. A fix's resume and the reviewer's session start in the same pass of a
  wait that has just read the switches (`driver/loop.py:137`, `:290`), with no long act
  between, so nothing is added there.
- **In the usage limit's wait** (H23.1). `wait_limit(args, reset, session)`
  (`driver/once.py:1131-1144`) reads only the halt file; its one caller is
  `driver/once.py:1171`. It is given the project and the run's issue and reads the bot and the
  `STOP` issues at each poll. A `/stop` returns `halt: Telegram /stop during the wait for the
  usage limit (session `<id>`)`, a `STOP` issue `halt: the STOP issue #<n> is open during the
  wait for the usage limit (session `<id>`)`; each writes the halt file and the switch log's
  `halt` line with the session; the `/stop` is mirrored and answered, and the `STOP` issue
  gets Track A1's `halted: STOP issue #<n>`. The session's `end` line is already written
  before the wait (`driver/once.py:1170`), and a resume after the reset is as today.
- **The other long waits read the bot already**: a session's poll (`driver/once.py:519`), the
  waits on checks, on the merge and on the evidence run (`read_switches`, `driver/loop.py:37`).
- **A `/stop` dated before the lock's `started` is dropped and answered so** (C24.4), as today:
  one sent in the seconds between an `/on` and the driver's own start is of that kind.
### Track B2 — what a stop leaves (C25.9-C25.11)
- **The end line.** `stop_session` (`driver/once.py:288-333`) writes the halt file and the
  switch log's line, prints its line, reports on the run's issue, answers a `/stop`, then
  kills. It gains one act, right after the halt file and before the report and the kill:
  `runlog.end(state, session, <the line it prints>, None, 0)`, so the outcome is `halt: the
  STOP issue #<n> is open; the session is stopped` or `halt: Telegram /stop; the session is
  stopped` (`driver/once.py:295`, `:298`). On POSIX the kill ends the driver itself
  (`driver/once.py:333`), which is why the line is written first. The session is the one being
  stopped, whichever it is: a step's; a fix's or a limit's resume, whose session then has a
  second `end` line (`status` prints the last, `driver/status.py:356-379`); a reviewer's; or
  the phase-end audit's, which C17.7 left with no end line and this replaces. The stopped
  session's cost is not known to the driver and is not in the line. `status` counts every
  audit's `end` line as an audit (`driver/status.py:440-455`, C17.8): one whose outcome starts
  `halt: ` is left out of that count, since it gave no verdict because it was stopped.
- **The next start.** With the end line there, `runlog.open_session`
  (`driver/runlog.py:301-315`) names no session, so the start no longer parks on `park: the
  run log names session ... with no end` (`driver/once.py:916-917`), the second of Day 24's
  two parks (bearing #196). The first stays: the checkout is on the session's branch, and
  `decide` (frozen, unedited) parks `park: the project is on <name>, not on main`
  (`driver/decide.py:50-51`; bearing #195), or, with the checkout back on `main` and the
  branch still there, `park: a branch of this step exists: <name>` (`:62-66`). For either
  park, when `<name>` is a branch of the step, local and not on the remote, and has no commit
  of its own, the driver adds one comment to the park's issue:

  ```
  The branch <name> holds no commit of its own and the tree is clean. To remove it, at the PC, in the project's folder:

      git switch main; git branch -d <name>
  ```

  and the park's Telegram message gains a third line, `at the PC first: git switch main; git
  branch -d <name>`. "No commit of its own" is a read of its own in `ready`: `git merge-base
  --is-ancestor <name> main` exits 0, a command the driver already runs on `HEAD`
  (`driver/tree.py:39`). The tree is clean whenever either park is reached: a dirty tree parks
  first, on its paths (`driver/decide.py:46-47`). In any other case the park is as today, and
  a comment that fails prints a line and leaves the park as it is. The issue's body does not
  change: C07.15 stands, and `ParkBodyTest.test_branch_of_the_step`, which compares the body
  whole, reads only the bodies that hold the closing sentence
  (`driver/tests/test_park_body.py:118`). The driver runs neither command: rule 7 stands.
- **The freeze.** `driver/tests/test_once_stop.py` leaves C22.22's byte freeze, for the one
  list of `test_stop_during_session` (`:137`); every other line of it stays (C25.11).
  `driver/tests/test_switch_log.py:49` and `driver/tests/test_phase_audit.py`, neither frozen,
  change the same list for their own stops.
### Track C — the short `/status`, the switch log, H24.10 (C25.12-C25.15)
- **`/status` on Telegram.** A new `status.short(lines)` in `driver/status.py` takes
  `report_lines`' lines (`driver/status.py:62-106`) and returns the lines before `steps:`
  (the header: mode, level, halt, the run's issue, open parks, in progress and its lines),
  then, when there are more than 5 step lines (`_steps`, `driver/status.py:356-379`), `steps:
  the last 5 of <n>`, the last 5 of them and `/status all sends the full list`; with 5 or
  fewer, `steps:` and all of them; with `steps: none` (`driver/status.py:358`), the header and
  that line; with no steps line at all (a run log that cannot be read), every line as it is.
  The lines after the steps (parks, audits, refusals, cost, the reviewer, the levels' counts)
  are in `/status all` only. Both `/status` handlers use it
  (`driver/once.py:200-204`, `driver/listen.py:152-155`); `status` at the PC is unchanged.
- **`/status all`.** A new `telegram.parts(text)` cuts a text at line ends into pieces of at
  most `telegram.LIMIT` characters (`driver/telegram.py:21`); `/status all` sends every line
  of `report_lines`, one message a piece, in order. It is mirrored as `/status all`; the note
  of a mirror that failed ends the last piece, as it ends today's answer.
- **The switch log.** The listener writes one `telegram` line for each command it answers
  (`driver/listen.py:162`: the command's word, or `close:<n>` and `on:<n>` for a button, and
  the answer's first line). A running driver writes none, but a `/stop`'s `halt` line
  (`driver/once.py:150`). From this track `bot_stop` (`driver/once.py:153-195`) writes the same
  line for every command and every button it answers, a dropped one and a `/stop` included,
  the `/stop`'s after its `halt` line. A `/note`'s text is not in it, as on Day 24 (C24.15).
- **H24.10.** `driver/tests/test_telegram_off.py:74-89` patches `telegram.read`, which the
  driver no longer calls. The patch moves to `telegram.read_each`, and C23.9's recorded break
  (`specs/breaks/day-23.json`, `if conf is None:` to `if False:` in `driver/once.py`) is run
  again.

### Track D — the time between steps (C25.16-C25.17)
- **The read runs on a copy inside the container.** `drift_in_box`
  (`driver/preflight.py:56-79`) mounts the project read-only at `/work` and runs, after the
  image: `sh`, `-c`, `cp -a /work /tmp/w && cd /tmp/w && exec python "$@"`, `sh`,
  `scripts/spec-drift.py`, `--out`, `/out/spec-drift.json`, `--cache`, `/out/cache.json`. The
  command still ends as today's does, which `driver/tests/test_box_helpers.py:151` and `:329`
  match on. The read is still in the box (C21.4's rule, N53), still named
  `driver-drift-<hex>` and bounded at 900 s (C22.8), and the project is still not written:
  the mount now refuses it (C02.3). `driver/tests/fake_docker.py:59-62` runs a boxed command
  only when it is `git ...` or `python scripts/spec-drift.py ...`; it is edited to run this
  form as it runs the second, in the project's folder (the fake has no `/tmp/w`, and Windows
  no `sh`). `BoxGitTest.test_box_checked_first` (C21.8, `driver/tests/test_box_git.py:199-204`,
  `:368`) counts the boxed runs whose command starts `python`; with `sh` first it would count
  none and pass for another reason, so it is edited to count the `sh` run.
- **The read's cache is kept.** `run_drift` (`driver/preflight.py:82-126`) keeps its temporary
  folder for `/out`. When the box has a state folder (`boxgit.current.state`,
  `driver/preflight.py:100`), it copies `<state>/drift-cache.json`, if there is one, to that
  folder's `cache.json` before the run, and after a read that exits 0 and gives its JSON it
  copies `cache.json` back, written beside and renamed. The host copies the file's bytes and
  never parses them. A read that fails with a kept cache is run once more without it, and the
  kept file is removed: two runs at most, each under the 900 s bound. A script that writes no
  `cache.json` keeps none, and that is no failure. With no state folder, and unboxed
  (`driver/preflight.py:96`), no cache is kept, as today.
- **The gap, counted.** A new `runlog.gaps(records)` (`driver/runlog.py`) returns, for each
  `merged` line, the seconds to the next `start` line of a step (a prefix that is not `review`
  nor `audit`), when no `park` line stands between them and that `start` names the same run's
  issue (`issue`) as the last step's `start` before the `merged` line: a merge and a start of
  two runs are not a gap, the maintainer's `clear` and `/on` lie between. The trial's record
  and its test use it (C25.19). `status` does not print it: the frozen
  `driver/tests/test_status.py` and `test_status_trial.py` compare its output on logs that
  hold `merged` lines.
- **What Track 0 leaves to the trial.** Read from the code and from Track 0's times, the gap
  after Track D is about 80 s for the read, about 36 s for the 23 git commands at 1.58 s each,
  and about 10 s for the probe, `claude --version` and the `gh` calls: about 125 s, at the
  aim's edge and not under it. After a closing pull request the wait for its evidence run is
  in the gap too. Track L measures it; over 120 s, C25.19 stays unticked and the Day records
  the departure, with the next saving named (Hand-off H25.3).
### Track L — one more Day of the trial's project, with nobody at the PC (C25.18-C25.19)
After Track D merges, before the close. Bearing has no Day left: the maintainer adds one, by
hand, as Day 27 was. At the PC the maintainer starts `run-steps.py listen` and from then on
sends everything from Telegram; the PC is touched again only for `clear`, for `raise`, and for
the command a stop's park names. The level in force is 1 (`driver.json` says 2, lowered to 1,
D24.30). The day includes, once each: `/quiet` then `/watch`; a `/stop` sent while a session
runs, then `clear` and `/on`, the one park, its command at the PC and its `close and on`
button; `/status` and `/status all`. Nobody tells the maintainer what to send: the main session
does not watch the run, and reads its record after. It writes `docs/trial/day-25.md` (the run's
issues, each command, each message the phone got, each act at the PC and why) and copies
beside it, read with no network: `run-25.jsonl`, `switches-25.jsonl`, `on-25.log` (the
listener-started run's output, which holds the `told:` lines) and `issues-25.json`.

## Out of scope
- Issue #399's items 6, 7 and 8 (the audit's verdict line, the reviewer's `git fetch`, the
  false `EXE002`) — #374, each a short spec or a Day (`plan.md`, "Course correction after
  Phase 4").
- An end line for a session `halt` kills at the PC — the maintainer, at this Day's stop
  (Hand-off H25.1).
- Reading the bot while `spec-drift.py` runs — P20 says it is not read there.
- A change to the kit or to bearing's `scripts/spec-drift.py` — the maintainer's decision of
  2026-12-20: the driver only.
- The split of `driver/once.py` and `driver/loop.py` (#374, Z4) — decided at this Day's stop.
- Putting the project back on `main` after a stop, or deleting a branch — rule 7 and P48 stand.
- Messages for a level 3 chain and for a level 2 merge's refusal — the level in force is 1.
- `/quiet` and `/watch` in the line for other text — Hand-off H25.2.

## Tracks

| Track | Owner | Work |
|---|---|---|
| A1 | implementer | C25.1-C25.4 |
| A2 | implementer | C25.5-C25.6 |
| B1 | implementer | C25.7-C25.8 |
| B2 | implementer | C25.9-C25.11 |
| C | implementer | C25.12-C25.15 |
| D | implementer | C25.16-C25.17 |
| L | maintainer, main session | C25.18-C25.19: the live Day on bearing, its record and tests in the close |

In this order, each from fresh `main`; L after D. C25.11's freeze is proved in this spec-change
PR by a recorded break; C25.4's and C25.15's breaks are recorded by the track that makes them
checkable (A1, C). A test imports what its track adds inside its tests, in the form that gives
the criterion's red (`import driver.notify`: `ModuleNotFoundError: No module named
'driver.notify'`), as Day 24's did (D23.35). A new parameter of `park_issue` or `wait_merge` is
keyword-only: `driver/tests/test_level_2_sentence.py:31` and
`driver/tests/test_level_2_merge.py:185`, both frozen, call them by position (D24.10). Days 23
and 24's tracks measured 199 to 987 changed lines, five of eight over 400: A1 and C are likely
to carry an `Oversized:` line.

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [x] C25.1 **new** — A step is told from its start to its merge. `on` at level 1 with a bot,
      on fakes: one step whose session opens #5, its checks green, the reviewer with no
      blocker, the maintainer's merge seen at GitHub. The fake server's `sendMessage` texts
      are, in order, `started: <step>\n/status shows it; /stop halts`, `opened: #5\nnothing to
      send yet`, `ready: #5 waits for your merge\n/merge merges it`, `merged: #5`; stdout holds
      `told: started: <step>`, `told: opened: #5`, `told: ready: #5 waits for your merge` and
      `told: merged: #5`, in that order; the run log's events are those of the same run with no
      `telegram` key. Red today: `ModuleNotFoundError: No module named 'driver.notify'`.
      Test: `NotifyTest.test_a_step_told` (`driver/tests/test_notify.py`).
      Plan: N59 "The driver sends a short message for each event that changes what the maintainer can do"
      Evidence: `NotifyTest.test_a_step_told` passes on `main` at `0743a469`; it landed in #404 (`419ff9cc`), seen red there on `main`'s code: `FAILED (errors=8)`, each `ModuleNotFoundError: No module named 'driver.notify'`.
      broken: C25.1 ready told at every poll → AssertionError: C25.1: differs: texts, told
- [x] C25.2 **new** — The other events are told. Checks red once: `checks red: #5, fix round 1
      of 2\nnothing to send yet`, after `opened: #5` and before `ready:`. A reviewer with two
      blockers: `review: #5, blockers 2, fix round 1 of 2\nnothing to send yet`. A merge made
      by `/merge`: its answer `merged #5 at <sha7>` and no `merged: #5`. A `STOP` issue #9
      during a session: `halted: STOP issue #9`, sent before the session's tree is killed, and
      the same text for a `STOP` issue read in a wait. A step whose sentence is `Day 03: the
      closing PR`, merged as #7 with its evidence run green: `merged: #7`, then `done: Day 03
      closed, #7's evidence run is green`. A reviewer's session, started with the prefix
      `review`, sends no `started:`. Red today: `ModuleNotFoundError: No module named
      'driver.notify'`.
      Test: `NotifyTest.test_red_checks_and_blockers_told`,
      `NotifyTest.test_merge_by_telegram_told_once`, `NotifyTest.test_stop_issue_told`,
      `NotifyTest.test_day_done_told`.
      Plan: N59 "a reviewer blocker with its fix round, checks red, merged, a park, a halt, the Day done"
      Evidence: `NotifyTest`'s four tests named pass on `main` at `0743a469`, landed in #404 (`419ff9cc`), seen red there with C25.1's (`ModuleNotFoundError`).
      broken: C25.2 done told after a red evidence run → AssertionError: C25.2: differs: red evidence
- [x] C25.3 **new** — A message that fails stops nothing, nothing is decided from one, and the
      mute leaves parks and halts. C25.1's run on a fake server that answers every
      `sendMessage` with an error: the exit, the last stdout line and the run log's events are
      those of the run with no `telegram` key; stdout holds four lines starting `telegram: no
      message: ` and none holds the token; no `told:` line is printed. `notify.tell` returns
      `None` when the message is sent, when it fails, when `<state>/quiet` is there, when
      `args.telegram` is `None` and when `args` has no `telegram` attribute, and in the last
      three it prints nothing; with `telegram.answer` patched to raise `RuntimeError` it still
      returns `None` and prints `telegram: no message: RuntimeError`. With `<state>/quiet`
      there, a run sends no `started:` and prints no `told:` line, and a park's message with
      its two buttons, `halted: Telegram /stop` and `halted: STOP issue #9` are still sent. Red
      today: `ModuleNotFoundError: No module named 'driver.notify'`.
      Test: `NotifyTest.test_a_failing_bot_stops_nothing`, `NotifyTest.test_tell_returns_nothing`,
      `NotifyTest.test_parks_and_halts_come_when_quiet`.
      Plan: N59 "a message that fails stops nothing, and nothing is decided from one"
      Evidence: `NotifyTest`'s three tests named pass on `main` at `0743a469`, landed in #404 (`419ff9cc`), seen red there with C25.1's (`ModuleNotFoundError`).
      broken: C25.3 quiet mutes nothing → AssertionError: C25.3: differs: park, texts, told
- [x] C25.4 **hold** — With `<state>/quiet` there, a run sends what Day 24's sent: the Telegram
      tests of Days 23 and 24 pass (`driver/tests/test_telegram*.py`, `test_listen.py`,
      `test_trial_twenty_four.py`) with every assertion they have at `cba0bea`. From Track A1
      the 14 that fail with messages on (In scope, Track A1) hold the file in their set-up;
      beyond that, `test_telegram_off.py`'s patch moves (C25.15), `test_commands_while_off`
      changes for C25.13, and tests are added. Track A1's pull request names each test it
      edited.
      Replaces: C24.6 — was: "Day 23's Telegram tests pass, unedited but for C24.4's (`test_old_foreign_and_other_text`) and C24.17's (`PlanSwitchesTest` ...) in `test_telegram_status.py`".
      Plan: none — keeps Days 23 and 24's criteria in force under the new messages; it serves no commitment of its own
      Evidence: `driver/tests/test_telegram*.py`, `test_listen.py` and `test_trial_twenty_four.py` pass on `main` at `0743a469`; #404 names the 14 tests it gave `<state>/quiet` in their set-up, #411 moved `test_telegram_off.py`'s patch and edited `test_commands_while_off` (C25.13). Broken once (below).
      broken: C25.4 quiet mutes nothing, Day 23-24 tests → AssertionError: differs: 3
- [x] C25.5 **new** — `still running` after 20 minutes with no message, then every 20.
      `notify.STILL_SECONDS == 1200`. After `tell` sent `started: Day 01 Track A: C01.1` at
      time `t`: `notify.still(args, now=t + 1199)` sends nothing; `now=t + 1200` sends `still
      running: 20m since "started: Day 01 Track A: C01.1"`; `now=t + 2399` nothing; `now=t +
      2400` sends `still running: 40m since "started: Day 01 Track A: C01.1"`; after `tell`
      sent `opened: #5` at `u`, `now=u + 1199` sends nothing and `now=u + 1200` sends `still
      running: 20m since "opened: #5"`. Before any `tell`, and with `<state>/quiet` there, it
      sends nothing. With `STILL_SECONDS` patched to 1, a fake session of 3 s at `--poll 0.5`
      and then a wait on checks that stay pending for 3 s each give at least one message
      starting `still running: 0m since "started: ` and one starting `still running: 0m since
      "opened: #5"`. A session that ends in the usage limit, its reset at 03:10:00Z: `tell`
      sends `waiting: the usage limit, until 03:10Z` before the wait. Red today, on Track A1's
      code: `AttributeError: module 'driver.notify' has no attribute 'still'`, and for
      `test_limit_wait_told` an `AssertionError` (no `waiting:` message is sent).
      Test: `StillRunningTest.test_every_twenty_minutes`, `StillRunningTest.test_in_a_session_and_in_a_wait`,
      `StillRunningTest.test_limit_wait_told` (`driver/tests/test_notify_still.py`).
      Plan: N59 "after 20 minutes with no message it sends"
      Evidence: `StillRunningTest`'s three tests pass on `main` at `0743a469`, landed in #405 (`aa0df14c`); seen red there on A1's code, each alone with `seen-red.py`: `AttributeError: module 'driver.notify' has no attribute 'still'` (two) and `AssertionError: C25.5: differs: waiting told`. `still` sends through a private `_send`, not `tell` (#405, a departure below).
      broken: C25.5 still counted from the quoted text only → AssertionError: C25.5: differs: texts
      broken: C25.5 the usage limit's wait not told → AssertionError: C25.5: differs: waiting told
      broken: C25.5 still not called in wait_pr → AssertionError: C25.5: differs: in the wait
      broken: C25.5 still not called at a session's poll → AssertionError: C25.5: differs: in the session
      broken: C25.5 still not called in poll → AssertionError: C25.5: differs: poll
      broken: C25.5 still not called in the usage limit's wait → AssertionError: C25.5: differs: wait_limit
- [x] C25.6 **new** — `/quiet` mutes the progress messages and `/watch` turns them back on.
      During a session of a run with a bot: `/quiet` is answered `quiet: no progress messages
      until /watch; parks and halts still come`, `<state>/quiet` exists, and the run's issue
      has the comment ``Telegram `/quiet` from the maintainer, sent <date>: quiet``; a second
      `/quiet` gets the same answer; the session then opens #5 and no `opened:` nor `ready:`
      message is sent, and no `told:` line printed; `/watch`, sent while #5 waits for the
      merge, is answered `watch: progress messages are on`, the file is gone, the comment ends
      `: watch`, and the merge then sends `merged: #5`; a `/watch` with no file gets the same
      answer. The listener, with no driver: `/quiet` and `/watch` get the same answers and
      write and remove the file, with a `telegram` line each in the switch log and no comment;
      a run started after `/quiet` sends no `started:`. Red today: `AssertionError` (each is
      answered `this driver takes /status, /stop, /note, /merge and /on`).
      Test: `QuietTest.test_quiet_then_watch_during_a_run`, `QuietTest.test_quiet_while_off`
      (`driver/tests/test_notify_quiet.py`).
      Plan: N59 "`/quiet` mutes them and `/watch` turns them back on"
      Evidence: `QuietTest.test_quiet_then_watch_during_a_run` and `QuietTest.test_quiet_while_off` pass on `main` at `0743a469`, landed in #405 (`aa0df14c`), seen red there: `AssertionError: C25.6: differs: ...` (each answered with the line for other text). Track L sent `/quiet` then `/watch` from the phone (`docs/trial/switches-25.jsonl`).
      broken: C25.6 /quiet writes no file → AssertionError: C25.6: differs: file, run started told, run told
      broken: C25.6 /watch leaves the file → AssertionError: C25.6: differs: file
- [x] C25.7 **new** — A stop waiting when a step is about to start halts with no session.
      `on` with a bot, on fakes: step 1's pull request merges, and the fake server holds a
      `/stop` back until the project's `spec-drift.py` has been read for step 2. The run log
      has no `start` line for step 2; `<state>/halt` holds `Telegram /stop`; the answer
      `halted: Telegram /stop` is sent and mirrored on the run's issue, which is closed with
      its report; stdout's last line is `halt: Telegram /stop; nothing more starts` and the
      exit 1; the fake claude recorded step 1's sessions only; the checkout is on `main` with
      no branch of step 2; after `clear`, a new `on` starts step 2 with no park. A `STOP`
      issue #9 opened in that same window, no `/stop`: no `start` line for step 2,
      `<state>/halt` holds `STOP issue #9`, and the last line is `halt: the STOP issue #9 is
      open; nothing more starts`. A `/stop` dated after the lock's `started` and waiting
      before the first step of an `on`, and before `--once`'s step: no `start` line, the
      answer `halted: Telegram /stop (no run's issue to mirror on)`, the same last line, exit
      1. The same `/stop` waiting before a phase-end audit: no `start` line with the prefix
      `audit`. Red today: `AssertionError` (step 2's `start` line is there: the `/stop` is read
      at the session's first poll, `driver/once.py:519`); `test_stop_issue_before_the_next_step`
      is red on its last line and exit alone (today `cannot start: halted: ...`, exit 2, from
      `ready`): no `start` line and the halt file are true already.
      Test: `BeforeStartTest.test_stop_before_the_next_step`, `BeforeStartTest.test_stop_issue_before_the_next_step`,
      `BeforeStartTest.test_stop_before_the_first_step`, `BeforeStartTest.test_stop_before_once`,
      `BeforeStartTest.test_stop_before_the_audit` (`driver/tests/test_before_start.py`).
      Plan: N60 "a `/stop` found there halts with no session started and is answered at once"; N54 "`/stop` halts as a `STOP` issue does"
      Evidence: `BeforeStartTest`'s five tests pass on `main` at `0743a469`, landed in #408 (`5dc1c219`), seen red there, each alone with `seen-red.py`: `AssertionError: differs: ...` on each.
      broken: C25.7 no read before ready with a record → AssertionError: differs: 5, 6
      broken: C25.7 no bot read on a run's first pass → AssertionError: differs: 0, 2, 3, 4, 5
      broken: C25.7 --once reads no bot before its step → AssertionError: differs: 0, 2, 3, 4, 5
- [x] C25.8 **new** — The usage limit's wait reads the bot and the `STOP` issues.
      `once.wait_limit` with `--poll 0.2`, a reset 5 s ahead, the project and the run's issue:
      with a `/stop` waiting it returns within 2 s `halt: Telegram /stop during the wait for
      the usage limit (session `<uuid>`)`, `<state>/halt` holds `Telegram /stop`, the switch
      log's `halt` line names the session, and `halted: Telegram /stop` is sent and mirrored;
      with an open `STOP` issue #9 it returns `halt: the STOP issue #9 is open during the wait
      for the usage limit (session `<uuid>`)`, the halt file holds `STOP issue #9` and `halted:
      STOP issue #9` is sent; with neither it returns `None` once the reset has passed. Red
      today: `TypeError` (`wait_limit()` takes 3 positional arguments).
      Test: `LimitWaitTest.test_stop_in_the_wait`, `LimitWaitTest.test_stop_issue_in_the_wait`,
      `LimitWaitTest.test_no_stop_waits_out` (`driver/tests/test_limit_wait.py`).
      Plan: N60 "the wait for the usage limit included"; N54 "`/stop` halts as a `STOP` issue does"
      Evidence: `LimitWaitTest`'s three tests pass on `main` at `0743a469`, landed in #408 (`5dc1c219`), seen red there: `TypeError: wait_limit() takes 3 positional arguments but 5 were given`.
      broken: C25.8 the limit wait reads no bot → AssertionError: differs: 0, 1, 2, 3, 4, 5
      broken: C25.8 the limit wait reads no STOP issue → AssertionError: differs: 0, 1, 2, 3, 4
- [x] C25.9 **new** — A session the driver stops has its end line, written before the kill.
      `OnceStopTest`'s set-up (a `STOP` issue #9 added once the fake session's pids are
      written): the run log's events are `["start", "pid", "end"]`; the `end` line's session
      is the `start` line's, its outcome `halt: the STOP issue #9 is open; the session is
      stopped`, its `cost_usd` null and its `denials` 0; `<state>/switches.jsonl` still holds
      exactly one line, event `halt`, why `STOP issue #9`, the same session and an `at` stamp;
      every other assertion of `test_stop_during_session` stands, and `OnceStopTest`'s other
      three tests pass unedited. The same set-up with a `/stop` from the bot: outcome `halt:
      Telegram /stop; the session is stopped`. `stop_session` with a stand-in process whose
      kill records the run log's events at that moment: `["start", "pid", "end"]`. A `STOP`
      during a phase-end audit's session: the audit's session has that `end` line too, and
      every other assertion of `PhaseAuditTest.test_audit_failures_park` stands; `status` on
      that log prints the `phase-end audits:` line it prints for the same log without the
      stopped audit's lines (C17.8 counts the audits that ended). After a stop
      of a step's session, `runlog.open_session` names no session for the step's prefix and
      `status` prints the step's line with that outcome, not `no end`. Red today:
      `AssertionError: Lists differ: ['start', 'pid'] != ['start', 'pid', 'end']`.
      Test: `OnceStopTest.test_stop_during_session` (edited), `OnceStopTest.test_refuses_after_stop`,
      `OnceStopTest.test_stop_when_report_fails`, `OnceStopTest.test_failed_poll_skipped`,
      `SwitchLogTest.test_stop_during_session_names_the_session` (edited),
      `PhaseAuditTest.test_audit_failures_park` (edited),
      `StopLeavesTest.test_telegram_stop_writes_the_end`, `StopLeavesTest.test_end_is_written_before_the_kill`,
      `StopLeavesTest.test_a_stopped_audit_is_not_counted` (`driver/tests/test_stop_leaves.py`).
      Replaces: C05.11 — was: after a `STOP` during a session "the run log has the `start` line and no `end`".
      Replaces: S-switch-log.1 — was: "The run log still holds `start`, `pid` only."
      Replaces: C17.7 — was: "a `STOP` during it halts with no park issue, the audit session has no end line".
      Plan: N61 "the driver writes the end line of any session it kills itself"; N54 "`/stop` halts as a `STOP` issue does"
      Evidence: The nine tests named pass on `main` at `0743a469`; landed in #409 (`76949412`), seen red there on a worktree of `main`: `AssertionError: Lists differ: ['start', 'pid'] != ['start', 'pid', 'end']`. `StopLeavesTest.test_telegram_stop_writes_the_end` had one assertion edited in #411 for C25.14's line after the halt (a departure below). Track L's killed session has its `end` line, `halt: Telegram /stop; the session is stopped` (`docs/trial/run-25.jsonl`).
      broken: C25.9 a stopped session gets no end line → AssertionError: Lists differ: ['start', 'pid'] != ['start', 'pid', 'end']
      broken: C25.9 a stopped audit counted → AssertionError: Tuples differ: (False, True) != (True, True)
- [x] C25.10 **new** — After a stop the next start parks once, and the park names the branch
      and its command. A planted project left as C25.9's stop leaves it: checked out on
      `day-01/track-b-x`, a local branch of the step with no commit of its own, not on the
      remote, the tree clean, the run log ending with C25.9's `end` line, no halt file.
      `--once` exits 1 with the last stdout line `park: the project is on day-01/track-b-x, not
      on main`; the fake gh holds one new `parked` issue, its body C07.15's, and one comment on
      it: `The branch day-01/track-b-x holds no commit of its own and the tree is clean. To
      remove it, at the PC, in the project's folder:`, an empty line, and `    git switch main;
      git branch -d day-01/track-b-x`; with a bot, the park's message is the line, `#<n>` and
      `at the PC first: git switch main; git branch -d day-01/track-b-x`, with the two buttons;
      the git commands the driver ran are reads, none of them `switch` or `branch`. With the
      checkout on `main` and that branch beside it: `park: a branch of this step exists:
      day-01/track-b-x`, the same comment and third line. With a commit of its own on the
      branch, with the branch also on the remote, and checked out on `day-09/other`, not a
      branch of the step: the park line as today, no comment, and a message of two lines. With
      an untracked file in the tree: `park: the project's tree is not clean (1 paths)` and no
      comment. `ParkBodyTest.test_branch_of_the_step` (C07.15) passes unedited. Red today:
      `AssertionError` (the park's issue has no comment).
      Test: `StopLeavesTest.test_one_park_names_the_command`, `StopLeavesTest.test_on_main_beside_the_branch`,
      `StopLeavesTest.test_no_command_when_work_is_there`.
      Plan: N61 "a branch of the step with no commit of its own still parks, and that park names the branch and the one command that removes it";
      P48 "never `reset`, a checkout of a path, `clean`, `stash`, `branch -D`, a forced push or the deletion of a branch"
      Evidence: `StopLeavesTest`'s three tests named and `ParkBodyTest.test_branch_of_the_step`, unedited, pass on `main` at `0743a469`; landed in #409 (`76949412`), seen red there: `AssertionError` (the park's issue has no comment); `test_no_command_when_work_is_there` is red on `main` only in its `"comment fails"` sub-test, its other four cases being the park as today.
      broken: C25.10 the park names no command → AssertionError: differs: 3
      broken: C25.10 a branch on the remote named → AssertionError: 1 != 0 : comments on the park
- [x] C25.11 **hold** — These files stay unchanged since `7cf5924`: `driver/__init__.py`,
      `driver/decide.py`, `driver/home.py`, `driver/settings.py`, `driver/tests/test_once.py`,
      `driver/tests/test_status.py`, `driver/tests/test_status_trial.py`,
      `driver/tests/test_trial_record.py`, `driver/tests/test_trial_ten.py`,
      `docs/trial/day-08.md`, `docs/trial/day-10.md` and `docs/trial/run.jsonl`;
      `tooling/test_token_usage.py` keeps its lines but `HERE = `, wherever it lives; so do the
      thirty-eight files of Verify's fourth line, and `driver/tests/test_level_2_merge.py` since
      `59eb96d`. `driver/tests/test_once_stop.py` leaves the list and keeps every line but
      one: Verify's fifth line passes when the file has no change since `7cf5924`, or one line
      removed and one added, the added one holding the list `["start", "pid", "end"]`.
      Test: Verify's first, third and fourth lines, each a `git diff`, and its second and fifth lines.
      Replaces: C22.22 — was: the same files, and `driver/tests/test_once_stop.py`, unchanged since `7cf5924`.
      Plan: none — a freeze keeps other Days' criteria in force; it serves no commitment of its own
      Evidence: Verify's first to fifth lines pass on this branch (base `main` at `0743a469`); its breaks were recorded in the spec-change PR #403 (`ebea1dc4`) and replayed since. C22.22's break retired, pinned at `5dc1c21` (#409).
      broken: C25.11 a frozen driver file changed → +"""The driver: reads a project's state and decides its step (plan.md)."""
      broken: C25.11 a frozen test file changed → +    unittest.main()  #
      broken: C25.11 a second line of test_once_stop.py changed → no output
- [x] C25.12 **new** — `/status` on Telegram is the header and the last 5 steps, and `/status
      all` the whole list. With a run log of seven ended steps and a session running:
      `status.short(lines)` of `report_lines`' lines is the lines before `steps:`, then `steps:
      the last 5 of 8`, the last five step lines and `/status all sends the full list`; with
      five step lines it is the lines before `steps:`, `steps:` and the five, with no last
      line. A `/status` during that session is answered with `status.short`'s lines joined by
      newlines, in one message; `/status all` with every line of `report_lines`, and with a run
      log of 120 steps in more than one message, each of at most 4,096 characters and ending at
      a line's end, which joined by newlines equal the lines joined by newlines. Each is
      mirrored, `/status all` as ``Telegram `/status all` from the maintainer, sent <date>:
      answered``. `status.short` of lines whose steps line is `steps: none` is the lines up to
      and with it, and of lines with no steps line, the lines unchanged. The rest of C23.14
      stands: `TelegramStatusTest.test_status_answered_during_a_session` passes with
      `<state>/quiet` in its set-up (C25.4) and its assertions unedited, the lines it reads
      being header lines (two `/status` in one read, two answers and two comments, the
      session going on to its end with no halt file). Red today: `AttributeError: module
      'driver.status' has no attribute 'short'`.
      Test: `ShortStatusTest.test_short_lines`, `ShortStatusTest.test_status_is_short`,
      `ShortStatusTest.test_status_all_is_whole` (`driver/tests/test_telegram_short_status.py`),
      `TelegramStatusTest.test_status_answered_during_a_session`.
      Replaces: C23.14 — was: "A `/status` during a session is answered with the lines `status.report_lines` returns, joined by newlines".
      Plan: N62 "`/status` sends the header lines and the last 5 steps"
      Evidence: `ShortStatusTest`'s three tests and `TelegramStatusTest.test_status_answered_during_a_session` pass on `main` at `0743a469`; landed in #411 (`d968df52`), seen red there: `AttributeError: module 'driver.status' has no attribute 'short'`.
      broken: C25.12 /status sends every step → AssertionError: differs: eight
      broken: C25.12 /status all sent as one cut message → AssertionError: differs: line ends, lines, messages
- [x] C25.13 **new** — The listener's commands while the driver is off: `/status` is answered
      with `status.short`'s lines and `/status all` with every line of `report_lines`; `/stop`
      writes the halt file with `Telegram /stop` and is answered `halted: nothing starts until
      clear at the PC`; `/note x` and `/merge` are answered `no run is going`; each is one
      switch-log line `telegram` with its command and outcome, and no line of the switch log
      holds `x`. Red today: `AssertionError` (the `/status` answer holds every step line).
      Test: `ListenTest.test_commands_while_off` (edited).
      Replaces: C24.15 — was: "`/status` is answered with `status.report_lines`' lines".
      Plan: N62 "`/status` sends the header lines and the last 5 steps"; N54 "`/stop` halts as a `STOP` issue does";
      N64 "the switch log holds every command from the phone"
      Evidence: `ListenTest.test_commands_while_off` (edited) passes on `main` at `0743a469`; landed in #411 (`d968df52`), seen red there: `AssertionError` (the `/status` answer held every step line).
      broken: C25.13 the listener's /status sends every line → AssertionError: differs: answers
- [x] C25.14 **new** — The switch log holds every command a running driver answers. During one
      session of a run with a bot the maintainer's chat sends, in order: a `/stop` dated
      before the lock's `started`, `/status`, `/status all`, `/note x y`, `/quiet`, `/watch`,
      `/on`, `hello`, `/merge`, a press `close:7`, and `/stop`; another chat sends `/status`.
      `<state>/switches.jsonl` holds, in order, eleven `telegram` lines whose commands are
      `/stop`, `/status`, `/status`, `/note`, `/quiet`, `/watch`, `/on`, `hello`, `/merge`,
      `close:7`, `/stop`, each with an `at` stamp and an `outcome` that is its answer's first
      line (the first `dropped: sent before this run started`, the last `halted: Telegram
      /stop`), and one `halt` line, why `Telegram /stop`, just before the last; no line holds
      `x y`, and none is from the other chat. Red today: `AssertionError` (the switch log
      holds the `halt` line only).
      Test: `SwitchLogPhoneTest.test_every_command_during_a_run` (`driver/tests/test_switch_log_phone.py`).
      Plan: N64 "the switch log holds every command from the phone"
      Evidence: `SwitchLogPhoneTest.test_every_command_during_a_run` passes on `main` at `0743a469`; landed in #411 (`d968df52`), seen red there: `AssertionError` (the switch log held the `halt` line only). Track L's switch log holds 17 `telegram` lines, one for each command and press from the phone (`docs/trial/switches-25.jsonl`).
      broken: C25.14 a running driver logs no command → AssertionError: differs: lines, outcomes
      broken: C25.14 the halting /stop not logged → AssertionError: differs: lines, outcomes
- [x] C25.15 **hold** — With no `telegram` key, a `--once` run and an `on` run make the same gh
      and docker calls as with the bot's reads taken out, the fake server gets no request, and
      the state folder holds no `telegram-offset` (C23.9, as it stands).
      `driver/tests/test_telegram_off.py` passes with its patch on `telegram.read_each`, the
      function the driver reads with (H24.10).
      Plan: none — keeps every driver without a bot as it is; no commitment names that.
      Evidence: `driver/tests/test_telegram_off.py` passes on `main` at `0743a469` with its patch on `telegram.read_each` (#411). C23.9's break, run again in #411 and not recorded there, is recorded under C25.15 by this close (the close's rehearsal found it had no `broken:` line, D25.109); it now errors in `halted_answer` before the test's own assertions (#411, a known limit below).
      broken: C25.15 the bot read with no telegram key → FAILED (errors=2)
- [x] C25.16 **new** — Boxed, the project's `spec-drift.py` runs on a copy inside the box, and
      its cache is kept between reads. The planted checkout's `scripts/spec-drift.py` appends
      `spec-drift box` or `spec-drift host`, and writes into its `--cache` file what it found
      there. Boxed, with a state folder, `preflight.run_drift(project)` twice: each returns
      the drift and no reason; the fake `docker`'s `box.jsonl` holds two `sh` runs, whose
      command after the image is `sh`, `-c`, `cp -a /work /tmp/w && cd /tmp/w && exec python
      "$@"`, `sh`, `scripts/spec-drift.py`, `--out`, `/out/spec-drift.json`, `--cache`,
      `/out/cache.json`, with the project's mount ending `,target=/work,readonly` and one more
      mount at `/out`; `spec-drift box` is written twice and no `host`; the first run found no
      cache and the second found what the first wrote; `<state>/drift-cache.json` holds the
      second's. With a kept cache the script exits 3 on: it is run a second time with no
      cache, the drift is returned, and the kept file is the new one. A `spec-drift.py` that
      exits 3 each time gives "cannot read the project: scripts/spec-drift.py exited 3" and
      leaves no kept file, and one that writes no JSON gives "cannot read the project:
      scripts/spec-drift.py wrote no JSON", today's lines. Boxed with no state folder, two
      reads keep no cache: the second finds none; a script that writes no `cache.json` returns
      its drift and leaves no kept file. `BoxGitTest.test_box_checked_first` (C21.8), edited
      to count the `sh` run, passes. `HelperBoundTest.test_drift_bounded` (C22.8)
      and `DryRunTest.test_project_is_unchanged` (C02.3) pass unedited. Red today:
      `AssertionError` (the run is `python scripts/spec-drift.py ...` on `/work`, and the
      second read finds no cache).
      Test: `DriftCopyTest.test_read_on_a_copy_with_the_cache_kept`, `DriftCopyTest.test_a_bad_cache_is_dropped`,
      `DriftCopyTest.test_failures_keep_their_lines`, `DriftCopyTest.test_no_state_keeps_no_cache`
      (`driver/tests/test_drift_copy.py`); `BoxDriftTest.test_spec_drift_in_the_box` (edited for the command and the mount),
      `BoxGitTest.test_box_checked_first` (edited).
      Replaces: C21.4 — was: "one `python` run, whose command after the image is `python scripts/spec-drift.py --out /out/spec-drift.json --cache /out/cache.json`, with the project mounted at `/work`".
      Plan: N63 "Track 0 measures where a boxed read's time goes and the spec sets the criterion after it";
      N53 "no hook and no key of the checkout's `.git/config` runs a program on the host"
      Evidence: `DriftCopyTest`'s four tests, `BoxDriftTest.test_spec_drift_in_the_box` and `BoxGitTest.test_box_checked_first` (both edited), `HelperBoundTest.test_drift_bounded` and `DryRunTest.test_project_is_unchanged` pass on `main` at `0743a469`; landed in #412 (`0743a469`), seen red there: `AssertionError` (the run was `python scripts/spec-drift.py` on `/work`). On bearing the exact command took 182 s cold, 75 s warm (#412). C21.4's break retired, pinned at `d968df5`, and recorded again under C25.16 (#412).
      broken: C25.16 the cache not copied in → AssertionError: Tuples differ: (True, True, 2, True, True, True, True, True, 2, True, False, True) != (True, True, 2, True, True, True, True, True, 2, True, True, True)
      broken: C25.16 a failed read not run again → AssertionError: Tuples differ: (True, True, False, 1, 1, False, True, True) != (True, True, True, 2, 2, True, True, True)
      broken: C25.16 the project mounted writable → AssertionError: Tuples differ: (True, True, 2, True, True, True, False, True, 2, True, True, True) != (True, True, 2, True, True, True, True, True, 2, True, True, True)
      broken: C25.16 a script that deletes its cache keeps the old one → AssertionError: Tuples differ: (True, True, True, True, True, False, 4) != (True, True, True, True, True, True, 4)
      broken: C25.16 the boxed read run on the host → AssertionError: Tuples differ: (True, True, 0, False, False, False, False, False, 2, True, True, True) != (True, True, 2, True, True, True, True, True, 2, True, True, True)
- [x] C25.17 **new** — The time from a merge seen to the next step's start is counted from the
      run log. `runlog.gaps(records)` on a planted log: a `merged` line at `T`, a `start` with
      the prefix `review` at `T + 20`, a step's `start` at `T + 95` gives `[95]`; a second
      `merged` followed by a `park` line and then a step's `start` adds nothing; a third
      followed by a `start` with the prefix `audit` and then a step's `start` 130 s after it
      adds `130`; a fourth, after a step whose `start` names the run's issue 3, followed by a
      step's `start` that names issue 4, adds nothing; a last `merged` with no `start` after it
      adds nothing: `[95, 130]`. On
      `docs/trial/run-24.jsonl` it gives `[508, 512]`, the 8 min 28 s and 8 min 32 s of
      `docs/trial/day-24.md`. Red today: `AttributeError: module 'driver.runlog' has no
      attribute 'gaps'`.
      Test: `GapsTest.test_gaps_from_a_planted_log`, `GapsTest.test_day_24s_gaps` (`driver/tests/test_gaps.py`).
      Plan: N63 "The minutes are a measured figure beside the cost baseline, not a gate"
      Evidence: `GapsTest.test_gaps_from_a_planted_log` and `GapsTest.test_day_24s_gaps` pass on `main` at `0743a469`; landed in #412 (`0743a469`), seen red there: `AttributeError: module 'driver.runlog' has no attribute 'gaps'`.
      broken: C25.17 a gap across two runs' issues → AssertionError: Lists differ: [95, 130, 60] != [95, 130]
      broken: C25.17 a park does not end the gap → AssertionError: Lists differ: [95, 100, 130] != [95, 130]
- [x] C25.18 **new** — A Day of bearing ran from the phone with nobody at the PC. On the copies
      under `docs/trial/` (`run-25.jsonl`, `switches-25.jsonl`, `on-25.log`,
      `issues-25.json`): every step of the Day has a `start` line and its pull request a
      `merged` line; `on-25.log` holds a `told: started: `, a `told: opened: #`, a `told:
      ready: #` and a `told: merged: #` line for each pull request the run's sessions opened,
      and a `told: done: Day ` line; the switch log holds a `telegram` line for `/on`,
      `/merge`, `/status`, `/quiet`, `/watch` and `/stop`; the session the `/stop` killed has
      an `end` line whose outcome starts `halt: Telegram /stop`, and between that line and the
      step's next `start` the run log holds one `park` line, which starts `park: the project
      is on `; `docs/trial/day-25.md` has a table "At the PC" whose rows are each one of
      `listen`, `clear`, `raise` and the park's `git switch main; git branch -d`. Red today:
      `FileNotFoundError` (`docs/trial/run-25.jsonl`).
      Test: `TrialTwentyFiveTest.test_the_day_ran_from_the_phone` (`driver/tests/test_trial_twenty_five.py`).
      Plan: N58 "touched only to start `listen`, for `clear` and `raise`, and for the one command a stop's park names"
      Evidence: `TrialTwentyFiveTest.test_the_day_ran_from_the_phone` passes on `day-25/close-the-day` (this PR), on the copies of bearing Day 28's run (#203 to #210): `docs/trial/day-25.md`, `run-25.jsonl`, `switches-25.jsonl`, `on-25.log`, `issues-25.json`; seen red on `main` at the close's start (`seen-red.py`): `FAILED (errors=2, expected failures=1)`, `FileNotFoundError`. Two departures, accepted by the maintainer on 2026-12-21 and read by the test (the record's "Departures" 2 and 3): a `/merge` is told by its own answer, `merged #<n> at <sha7>`, as C25.2 has it, not by a `told: merged: #` line; and the park after the `/stop` named no command, as C25.10 has it for a branch with a commit of its own (the killed session's `428f4eb`), so the row at the PC is `git branch -D`, run on the maintainer's word (D25.107, D25.108). `listen` was started, and the run watched, by the main session on the maintainer's request (a departure below).
      broken: C25.18 the killed session's end line not the /stop's → AssertionError: C25.18: the killed session ended 'halt: by hand; the session is stopped'
      broken: C25.18 an act at the PC the day keeps it not for → AssertionError: C25.18: '`git push`' is not an act the PC is kept for
- [ ] C25.19 **new** — On the trial's run the next step starts under 2 minutes after a merge.
      `runlog.gaps` of `docs/trial/run-25.jsonl` gives at least two gaps, each under 120;
      `docs/trial/day-25.md` has the line `Between steps: median <m>m<ss>s over <n>`, with the
      median and the count of those gaps, and names the longest. Red today: `FileNotFoundError`
      (`docs/trial/run-25.jsonl`).
      Test: `TrialTwentyFiveTest.test_under_two_minutes_between_steps`.
      Plan: N63 "under 2 minutes between one step's end and the next step's start"
      Evidence: on this branch's copies (this PR), `TrialTwentyFiveTest.test_the_record_names_the_gaps` passes and `TrialTwentyFiveTest.test_under_two_minutes_between_steps` is an expected failure; seen red on `main` with C25.18's: `FileNotFoundError`.
      Not proven: the run's three gaps are 140, 153 and 147 s (`runlog.gaps` of `docs/trial/run-25.jsonl`), each over 120; the record's line is `Between steps: median 2m27s over 3`, the longest 2m33s after #206. `TrialTwentyFiveTest.test_under_two_minutes_between_steps` keeps the criterion as written and is an expected failure; `test_the_record_names_the_gaps` checks the record's line and passes (broken once, below). Day 24's 8m28s and 8m32s came down to about 2m30s (H25.3).
      broken: C25.19 the record's median not the gaps' → AssertionError: C25.19: the record has no line 'Between steps: median 2m27s over 3'

## Verify
```bash
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/__init__.py driver/decide.py driver/home.py driver/settings.py driver/tests/test_once.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_trial_record.py driver/tests/test_trial_ten.py docs/trial/day-08.md docs/trial/day-10.md docs/trial/run.jsonl
python -c "import subprocess,sys,os; p=[f for f in ('tooling/test_token_usage.py','tooling/tests/test_token_usage.py') if os.path.exists(f)]; k=lambda s:[l.rstrip('\r') for l in s.splitlines() if not l.startswith('HERE = ')]; old=subprocess.check_output(['git','show','7cf5924:tooling/test_token_usage.py'],text=True,encoding='utf-8'); sys.exit(0 if len(p)==1 and k(old)==k(open(p[0],encoding='utf-8').read()) else 1)"
git -c core.safecrlf=false diff --exit-code 59eb96d -- driver/tests/test_level_2_merge.py
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/tests/test_once_outcome.py driver/tests/test_once_run.py driver/tests/test_runlog.py driver/tests/test_runlog_end.py driver/tests/test_once_halt.py driver/tests/test_halt_race.py driver/tests/test_session_bound.py driver/tests/test_box_command.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_level_2_sentence.py driver/tests/test_on.py driver/tests/test_contract.py driver/tests/test_decide.py driver/tests/test_dry_run.py driver/tests/test_tree.py driver/tests/test_config.py driver/tests/test_halt.py driver/tests/test_halt_report.py driver/tests/test_home.py driver/tests/test_hooks.py driver/tests/test_off.py driver/tests/test_once_park_issues.py driver/tests/test_once_parks.py driver/tests/test_preflight.py driver/tests/test_recovery_table.py driver/tests/test_lock_takeover.py driver/decide.py driver/home.py driver/tests/test_failures.py driver/tests/test_runlog_fix.py driver/tests/test_wait.py driver/tests/test_kit_copy.py driver/tests/test_lock.py driver/tests/test_live_cli.py driver/tests/test_live_once.py driver/tests/test_usage_limit.py driver/tests/test_issues.py
python -c "import subprocess,sys; d=subprocess.check_output(['git','-c','core.safecrlf=false','diff','-U0','7cf5924','--','driver/tests/test_once_stop.py'],text=True).splitlines(); a=[l for l in d if l[:1]=='+' and l[:3]!='+++']; r=[l for l in d if l[:1]=='-' and l[:3]!='---']; sys.exit(0 if (not a and not r) or (len(a)==1 and len(r)==1 and '[start, pid, end]' in a[0].replace(chr(34),'')) else 1)"
python tooling/gates/test-parallel.py "test_notify*.py"
python tooling/gates/test-parallel.py "test_telegram*.py"
python tooling/gates/test-parallel.py "test_listen.py"
python tooling/gates/test-parallel.py "test_trial_twenty_four.py"
python tooling/gates/test-parallel.py "test_before_start.py"
python tooling/gates/test-parallel.py "test_limit_wait.py"
python tooling/gates/test-parallel.py "test_usage_limit.py"
python tooling/gates/test-parallel.py "test_once_stop.py"
python tooling/gates/test-parallel.py "test_stop_leaves.py"
python tooling/gates/test-parallel.py "test_phase_audit.py"
python tooling/gates/test-parallel.py "test_switch_log*.py"
python tooling/gates/test-parallel.py "test_recovery_holds.py"
python tooling/gates/test-parallel.py "test_park_body.py"
python tooling/gates/test-parallel.py "test_status*.py"
python tooling/gates/test-parallel.py "test_drift_copy.py"
python tooling/gates/test-parallel.py "test_box_drift.py"
python tooling/gates/test-parallel.py "test_box_helpers.py"
python tooling/gates/test-parallel.py "test_dry_run.py"
python tooling/gates/test-parallel.py "test_gaps.py"
python tooling/gates/test-parallel.py "test_trial_twenty_five.py"
python tooling/gates/plan-links.py
```

## Notes
- **`plan.md` says the driver reads twice between two steps; after a merge it reads once.**
  "Course correction after Phase 4" has "between two steps the driver reads twice, once in
  `driver/loop.py` and once in `driver/once.py`, the second added by C22.1". The second
  (`driver/once.py:880`) runs only `if moved` and the branch or `main` changed
  (`driver/once.py:872-878`); after a merge `wait_merge` has already moved the checkout
  (`driver/loop.py:446`), so `ready()`'s `to_main` runs nothing (`driver/tree.py:42-43`). The
  line is the plan's to correct at this Day's stop.
- **The read's cache is not where the time is.** `plan.md` names the discarded cache; Track 0
  found the cache saves 165 s of 530 and leaves 365 s, 327 s of them in file reads the cache
  does not hold.
- **What a stopped session cost is not in its end line** (C25.9): the driver kills it before
  it replies, so `status` prints `$0.00` for it. Day 24's record has the same gap ("no `end`
  line and no cost", `docs/trial/day-24.md:74`).
- **A `/stop` sent during the read before a step is answered when the read ends** (C25.7), so
  it waits as long as that read takes; P20 says the bot is not read there.
- **The command a stop's park names is two git commands on one line** (`git switch main; git
  branch -d <name>`), and the maintainer runs it with the host's git on a `.git` a session
  wrote: N53 keeps the driver from that, not the maintainer, and H20.1 is the standing note on
  what such a `.git` can make git run. `-d`, not `-D`: git refuses it for a branch with a
  commit `main` has not. `RecoveryRulesTest.test_no_command_that_can_lose_work`
  (`driver/tests/test_recovery_holds.py:46-49`) compares whole string constants with `-d`, so
  the comment's text passes it whatever it says: rule 7 is kept by C25.10's list of the git
  commands run.
- **Known limit: the end line is written before the kill, so a kill that fails leaves a
  session the log calls ended** (C25.9). `runlog.live_session` and `live_container`
  (`driver/runlog.py:318-358`) take an `end` line as closed. On Windows the driver waits for
  the killed process before it exits (`driver/once.py:322-331`), holding the lock; a boxed
  session whose `docker kill` fails would run on unseen after `clear`. `plan.md` asks for the
  line before the kill, and on POSIX nothing can be written after it.
- **A `/stop` sent in the seconds between an `/on` and the driver's start is dropped,** with
  the answer `dropped: sent before this run started` (C24.4): the maintainer sends it again.
- **A read that fails with a kept cache runs twice,** each under the 900 s bound (C25.16).
- **C25.11's third break is recorded on `main`'s `test_once_stop.py`**: Track B2 changes that
  file, so its pull request records the break again.
- **Between this spec's merge and this Day's close no byte freeze is in force on C22.22's
  files**: a merged `Replaces:` lifts the old freeze and C25.11 holds only once ticked
  (`tooling/gates/invariants.py:85-87`), as at each of the eleven rewrites before.
- **`still running` is sent while a pull request waits for the maintainer's merge too**, every
  20 minutes until `/quiet`: the wait is the driver's `poll` like any other (C25.5).
- **`tooling/counts/driver-runs.py` and the dashboard's run graph read an `end` line's
  outcome**; one that starts `halt: ` is new to them. Track B2's brief checks what they print
  for it.
- **Assumed** — `git branch -d` deletes a branch with no commit of its own and refuses one
  with a commit `main` lacks: in a scratch repository, `git switch main; git branch -d
  day-01/track-b-x` → `Deleted branch day-01/track-b-x (was <sha>).`; for a branch with one
  commit of its own → `error: the branch 'day-01/track-b-y' is not fully merged` (git
  2.54.0.windows.1, 2026-12-20).
- **Assumed** — `;` runs two commands on one line in Windows PowerShell 5.1 and in Git Bash,
  the second whatever the first returned; with `git switch main` refused, `git branch -d` of
  the checked-out branch is refused too: not run: the maintainer, at Track L, on the park's
  own command.
- **Assumed** — the boxed read's timings and where they go: Track 0, above (Docker 29.9.3,
  image `agentic-workflow-driver-session:2.1.322`, 2026-12-20).
- **Assumed** — in the session's image `sh -c '<script> && exec python "$@"' sh <arguments>`
  runs Python in the folder the script moved to, with the arguments after the second `sh`:
  `docker run --rm <image> sh -c 'mkdir /tmp/w && cd /tmp/w && exec python "$@"' sh -c
  'import os,sys; print(os.getcwd(), sys.argv[1:])' --out /out/spec-drift.json --cache
  /out/cache.json` → `/tmp/w ['--out', '/out/spec-drift.json', '--cache',
  '/out/cache.json']`, exit 0 (2026-12-20). The whole command on bearing, with `cp -a`, was
  timed by Track 0 with `python scripts/spec-drift.py` written out in the script, not as
  `"$@"`: not run in this form: the main session, before Track D's brief.
- **Assumed** — Telegram's `sendMessage` takes a text of up to 4,096 characters:
  `driver/telegram.py:21` and Day 24's Track 0; a longer `/status all` in several messages was
  not sent to the real bot: not run: the maintainer, at Track L.
- **Defect** D25.1 — found: spec-change PR · at: spec-change PR · cause: spec · made: Day 25 · catchable: spec-change PR · three `Plan:` lines named one commitment twice (C25.7, C25.12, C25.18), which `plan-links.py` refuses; one quote each now.
- **Defect** D25.2 — found: spec-change PR · at: spec-change PR · cause: spec · made: Day 25 · catchable: spec-change PR · C25.5's `Plan:` quote held quotation marks of its own, which `plan-links.py` cannot read; a shorter quote.
- **Defect** D25.3 — found: spec-change PR · at: spec-change PR · cause: spec · made: Day 25 · catchable: spec-change PR · the draft put the measured gap in `status`, whose frozen tests compare its output on logs with `merged` lines; it is `runlog.gaps` and the trial's record (C25.17).
- **Defect** D25.4 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · C25.10 and C25.18 named the park after a stop as `a branch of this step exists`; on the session's branch `decide` parks `the project is on <name>, not on main` first (`driver/decide.py:50-51`); both lines are named now.
- **Defect** D25.5 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · C25.10 said an untracked file gives "the same park line"; it gives `the project's tree is not clean (1 paths)`.
- **Defect** D25.6 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · C25.10's Red today said two parks; one `--once` opens one park, and the red is the missing comment.
- **Defect** D25.7 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · the park's command was two lines of its body, which C07.15 pins whole (`ParkBodyTest.test_branch_of_the_step`); it is a comment on the issue.
- **Defect** D25.8 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · C25.9 gave an audit's stopped session an end line while C17.7, in force, says it has none; C25.9 replaces that half and names the test.
- **Defect** D25.9 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · C25.16's `sh -c` command is one `driver/tests/fake_docker.py` does not run, 72 failures in 21 test files on a stand-in; the fake's edit is in scope now.
- **Defect** D25.10 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · C25.16 said `HelperBoundTest.test_drift_bounded` passes unedited; it matches the command's tail, which the first form changed; the command keeps the tail.
- **Defect** D25.11 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · C25.9 replaced C05.11 and named one of its four tests, leaving three with no criterion; all four are named.
- **Defect** D25.12 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · C25.12 replaced C23.14 with its old test in the prose only, and called it unedited though it counts two messages; it is in `Test:`, with the quiet file.
- **Defect** D25.13 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · C25.4 and C25.15 edit tests that C24.6, in force, holds unedited, with no `Replaces:`; C25.4 replaces it.
- **Defect** D25.14 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · Track B1 said a `/stop` before a start "ends as a `STOP` issue's does" at `ready()`, which is `cannot start: halted:` and exit 2, not C25.7's line and exit 1; the read is `read_switches` once more.
- **Defect** D25.15 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · C25.7 gave `--once` "the same answer"; no run's issue exists before `begin`, so the answer ends `(no run's issue to mirror on)`.
- **Defect** D25.16 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · the first step of an `on`, the closing of the run's issue and a `STOP` issue found before a start or in the limit's wait were left unsaid; C25.7 and C25.8 say them.
- **Defect** D25.17 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · `QuietTest.test_parks_and_halts_come_when_quiet` was green at Track A2's start, Track A1 having built what it reads; it is A1's, in C25.3.
- **Defect** D25.18 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · the end line before the kill hides a session whose kill failed from `live_session`; a known limit in Notes.
- **Defect** D25.19 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · a second `end` line for a session stopped in a resume, and a stopped reviewer's session, were unsaid; Track B2 says them.
- **Defect** D25.20 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · Track B1 said the frozen `test_usage_limit.py` calls `wait_limit`; no test does, and the three-argument half of C25.8 served nothing; both gone.
- **Defect** D25.21 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · in a usage limit's wait `still running` would quote `started:` for up to six hours; the wait's start is told (C25.5).
- **Defect** D25.22 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · the kept cache had no state folder unboxed, nor in a box with none; it is kept only where the box has one.
- **Defect** D25.23 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · `runlog.gaps` counted a merge and the next run's first start, the maintainer's `clear` and `/on` between; a gap stays within one run's issue.
- **Defect** D25.24 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · `status.short` on `steps: none` and on lines with no steps line was unsaid.
- **Defect** D25.25 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · a second `/quiet` and a `/watch` with no file were unsaid.
- **Defect** D25.26 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · `tell` on an `args` with no `telegram` attribute, as frozen tests build it, and what it prints when quiet, were unsaid.
- **Defect** D25.27 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · `ready:` was tied to `record["waited"]`, set at every poll; it is sent once a head.
- **Defect** D25.28 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · where the note of a failed mirror goes in a `/status all` of several messages was unsaid.
- **Defect** D25.29 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · C25.15 said the state folder holds no `quiet`, which no assertion reads; gone.
- **Defect** D25.30 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · three choices were not in the list of what the spec decided: C21.4 replaced, `still running` through the merge's wait, a failed read run twice.
- **Defect** D25.31 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · the park's buttons were cited as C24.8; they are C24.9's, and the citation is gone with the sentence's rewrite.
- **Defect** D25.32 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · `runlog.fix` was cited inside `wait_pr` and `wait_reviewed`; it is at `driver/loop.py:104`.
- **Defect** D25.33 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · the "no commit of its own" read was cited as `driver/tree.py:39`'s, whose result never reaches `ready`; it is a read of its own.
- **Defect** D25.34 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · the spec said the park's text is built so that no constant equals `-d`; the test passes for any text, and the Note says what keeps rule 7.
- **Defect** D25.35 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · Verify's fifth line took any one changed line of `test_once_stop.py`; the added line must hold `end`, and the break is recorded again.
- **Defect** D25.36 — found: auditor · at: audit · cause: spec · made: Day 25 · catchable: auditor · no track's size was weighed against Days 23 and 24's, five of eight over 400 lines; the Tracks section says so.
- **Defect** D25.37 — found: auditor · at: recheck · cause: spec · made: Day 25 · catchable: auditor · the fix for D25.14 read the switches before `ready` on a run's first pass too, where `read_switches` has no record and the frozen `OnWaitsTest` (C07.9) pins `ready`'s lines; that pass reads the bot alone.
- **Defect** D25.38 — found: auditor · at: recheck · cause: spec · made: Day 25 · catchable: auditor · the fix for D25.8 gave a stopped audit an `end` line that `status` counts as an audit (C17.8); it is left out of the count.
- **Defect** D25.39 — found: auditor · at: recheck · cause: spec · made: Day 25 · catchable: auditor · with `sh` first, `BoxGitTest.test_box_checked_first` (C21.8) counts no boxed `python` run and passes for another reason; it is named as edited.
- **Defect** D25.40 — found: auditor · at: recheck · cause: spec · made: Day 25 · catchable: auditor · C25.16's command, `exec python "$@"`, was not the form Track 0 ran; run in the image since (Assumed).
- **Defect** D25.41 — found: auditor · at: recheck · cause: spec · made: Day 25 · catchable: auditor · a `spec-drift.py` that writes no `cache.json` was unsaid in C25.16.
- **Defect** D25.42 — found: auditor · at: recheck · cause: spec · made: Day 25 · catchable: auditor · C25.5 and C25.7 each gave one Red for tests that are red for different reasons (`test_limit_wait_told`, `test_stop_issue_before_the_next_step`).
- **Defect** D25.43 — found: auditor · at: recheck · cause: spec · made: Day 25 · catchable: auditor · Verify's fifth line took any added line holding `end`; it takes the list itself.
- **Defect** D25.44 — found: auditor · at: recheck · cause: spec · made: Day 25 · catchable: auditor · `--once`'s read stood "after `ready` and before `begin`", which skips the audit's session; it is right after `ready`.
- **Hand-off** H25.1 → the maintainer, at this Day's stop: a session `run-steps.py halt` kills
  still has no `end` line (C04.12, `driver/tests/test_once_halt.py`, frozen), so `clear` and
  `on` after it park twice, as a `/stop` did before this Day.
- **Hand-off** H25.2 → the maintainer, at this Day's stop: the line for other text does not
  name `/quiet` and `/watch` (C24.4 pins it, in the driver and in the listener).
- **Hand-off** H25.3 → the maintainer, at this Day's stop: if the trial's gaps are over 120 s
  (C25.19), the next saving in the driver is its own git commands, 22 or 23 containers between
  a merge and a start (`run-steps.py:44-49` runs six, three times); the copy inside the box is
  30 to 41 s of each read, and `gh run list --limit 5000`, 18 s, is the kit's.
- **Defect** D25.45 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 25 · catchable: track-reviewer · `test_stop_issue_told`'s kill-order design patched `subprocess.run` whole with a run's issue set, so `issues.report`'s git calls landed in the list before the answer, and `os.killpg` was patched without `create=True` (missing on Windows); now `number=None`, only `taskkill` calls recorded, `create=True`.
- **Defect** D25.46 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief pointed at `ReviewCase.reviewed`, which rewrites the pull request to #12 and its views to `[OPEN, MERGED]`, so the reviewer takes the OPEN read and no `ready:` is ever sent; now `fake_review` and `rewrite` directly, at #5, with the views counted per read.
- **Defect** D25.47 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 25 · catchable: track-reviewer · "one line in each test's set-up" for C25.4's 14 tests missed that `once_build` makes no state folder and that several tests reach it only through helpers; now each write's place is named (`session`, `bot`, `between`, `pressed`, `parked`, four bodies), with a `mkdir` first.
- **Defect** D25.48 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 25 · catchable: track-reviewer · `--once`'s `opened:` message was placed in `run`; the lines are in `checked` (`driver/once.py:749-785`).
- **Defect** D25.49 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief's runs left out `test_trial_twenty_four.py`, which C25.4 names.
- **Defect** D25.50 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief invited building `test_merge_by_telegram_told_once` at #12 against the spec's #5, a departure the fake gh did not need (its views ignore the number).
- **Defect** D25.51 — found: track-reviewer · at: Track A1 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · no test read OPEN twice in the merge wait with a bot, so `ready:`'s once-a-head guard could be deleted unseen.
- **Defect** D25.52 — found: track-reviewer · at: Track A1 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · `--once`'s `opened:` message had no test: its only bot run parked, quiet.
- **Defect** D25.53 — found: track-reviewer · at: Track A1 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · C25.3's "none holds the token" could not fail: the fake's failure text never held the token.
- **Defect** D25.54 — found: track-reviewer · at: Track A1 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · `notify.halted`'s failure and exception branches were never reached by a test.
- **Defect** D25.55 — found: track-reviewer · at: Track A1 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · `done:`'s green-evidence guard was untested: no closing step had a red evidence run.
- **Defect** D25.56 — found: track-reviewer · at: Track A1 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · the quiet run of `test_parks_and_halts_come_when_quiet` dropped its code and events, so a run that ended before `begin` passed it.
- **Defect** D25.57 — found: track-reviewer · at: Track A1 diff · cause: process · made: Day 25 · catchable: self · the PR body listed steer's two tests as edited while `test_telegram_steer.py` was not in the diff (they are muted through a borrowed helper).
- **Defect** D25.58 — found: track-reviewer · at: Track A2 brief · cause: process · made: Day 25 · catchable: track-reviewer · `test_every_twenty_minutes` asserted `STILL_SECONDS` and patched `notify.time` before touching `still`, so its red would have been another `AttributeError` than the spec's.
- **Defect** D25.59 — found: track-reviewer · at: Track A2 brief · cause: process · made: Day 25 · catchable: track-reviewer · `test_in_a_session_and_in_a_wait` touched `still` only in its subprocess, so on `main` it would have been red on an `AssertionError`, not the spec's `AttributeError`.
- **Defect** D25.60 — found: track-reviewer · at: Track A2 brief · cause: process · made: Day 25 · catchable: track-reviewer · the `-c` wrapper that sets `STILL_SECONDS = 1` imported `driver` from the current folder, the repository, not the copy `run-steps.py` runs from.
- **Defect** D25.61 — found: track-reviewer · at: Track A2 brief · cause: process · made: Day 25 · catchable: track-reviewer · the general rule "a use of what the test needs" clashed with `QuietTest`'s red, an `AssertionError`, which needs no new name touched before the assertion.
- **Defect** D25.62 — found: track-reviewer · at: Track A2 brief · cause: process · made: Day 25 · catchable: track-reviewer · `test_quiet_while_off` left open how the listener and the `on` run share a state folder, how the file is seen after each update, and pointed `test_limit_wait_told` at a file with no in-process call.
- **Defect** D25.63 — found: track-reviewer · at: Track A2 brief · cause: process · made: Day 25 · catchable: self · the brief sent `still` through `_send`, not `tell` as the spec says, without asking for the departure to be recorded.
- **Defect** D25.64 — found: review · at: Track A2 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · `test_in_a_session_and_in_a_wait` passed with `wait_pr`'s `still` call removed: the merge and evidence waits each send one at their first turn; it now needs three or more over 6 s of pending checks.
- **Defect** D25.65 — found: track-reviewer · at: Track A2 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · `poll`'s and `wait_limit`'s `still` calls could be deleted with every test green (`test_limit_wait_told` mocks `wait_limit` away); `test_still_at_each_wait` now sees both, and three breaks are recorded.
- **Defect** D25.66 — found: track-reviewer · at: Track A2 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · `test_in_a_session_and_in_a_wait` bounded its run at 60 s, half `OnCase.on`'s 120, so CI load could give a red about time alone; it is 120 now.
- **Defect** D25.67 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief ran `test_stop_before_once` through `self.run_steps`, which reads `self.secrets` only the box builders set, and in-process `--once` reaches `os.killpg` on POSIX; a subprocess now.
- **Defect** D25.68 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief said today's red ends stdout with `halt: Telegram /stop; the session is stopped`; in `on` `halt: reported on #<n>` follows it, which would have stopped the implementer for nothing.
- **Defect** D25.69 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 25 · catchable: track-reviewer · the audit case matched the `audit` prefix on a start line's session or outcome; it is the line's `prefix` field, and the `on` and `--once` runs need a build each (the offset survives `clear`).
- **Defect** D25.70 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 25 · catchable: track-reviewer · `first_stop` read the bot with a halt file standing, overwriting its reason and exiting 1 where `ready` refuses with exit 2; it now returns None when the halt file exists.
- **Defect** D25.71 — found: track-reviewer · at: Track B1 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · `test_limit_wait.py`'s docstring said no compared value holds the session's uuid; the halt lines compared hold it.
- **Defect** D25.72 — found: track-reviewer · at: Track B1 diff · cause: process · made: Day 25 · catchable: track-reviewer · the PR draft said all five C25.7 tests gate the bot on the project's read for step 2; only one does.
- **Defect** D25.73 — found: track-reviewer · at: Track B1 diff · cause: process · made: Day 25 · catchable: track-reviewer · the PR draft said `test_no_stop_waits_out` leans on `still`'s 20 minutes; `still` returns at once there, the test's args holding no `told_last`.
- **Defect** D25.74 — found: track-reviewer · at: Track B1 diff · cause: process · made: Day 25 · catchable: track-reviewer · the PR draft said a second `on` with `steps_per_night` 2 would start step 2 again, as seen; it was read, not run.
- **Defect** D25.75 — found: CI · at: Track B1 PR · cause: implementation · made: Day 25 · catchable: review · the new read before `ready` repeated `if record is not None:` in `loop.py`, the find of two Day 06 breaks (C06.9), which then occurred twice; written `if record is None:` first now.
- **Defect** D25.76 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief said `test_park_body.py`'s drift is Day 01 Track B; its `DASHED` is Track A, so the planted branch would not be a branch of the step.
- **Defect** D25.77 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 25 · catchable: track-reviewer · the `day-09/other` sub-case had no branch of the step beside it, so `tree.to_main` moves to main and a session starts instead of the park.
- **Defect** D25.78 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 25 · catchable: track-reviewer · the Telegram `/stop` test was to reuse `OnceStopTest.start`, which cannot name the bot before the Popen, and C25.7's `first_stop` would halt before any start line.
- **Defect** D25.79 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 25 · catchable: track-reviewer · `GIT_TRACE` was to be passed to `once()`, which takes no env and is frozen; a substring parse would match temp folder names.
- **Defect** D25.80 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief said `_audits` counts a stopped audit as a `none` verdict; it counts it in the total only.
- **Defect** D25.81 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief let `runlog.end` share the report's `try`, so an end-line failure would print as a failed report.
- **Defect** D25.82 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 25 · catchable: track-reviewer · the comment failure's line had no test and printed `exited None` on a timeout.
- **Defect** D25.83 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 25 · catchable: track-reviewer · `test_notify.py:247` calls `stop_session` with no session; the brief would have written an end line with session null.
- **Defect** D25.84 — found: track-reviewer · at: Track B2 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · `lone_branch` read a git timeout (exit None) as no commit of its own, so a branch never read would get the comment; it now needs exit 0, as `tree.to_main` does.
- **Defect** D25.85 — found: track-reviewer · at: Track B2 diff · cause: implementation · made: Day 25 · catchable: track-reviewer · the `"comment fails"` sub-test checked the exit and the lines only, not that the park's issue and message stayed as they are.
- **Defect** D25.86 — found: track-reviewer · at: Track B2 diff · cause: process · made: Day 25 · catchable: track-reviewer · the PR body's draft said 377 changed lines (391 before the breaks), five cases with no command (four), and claimed a git list no test asserts.
- **Defect** D25.87 — found: review · at: Track B2 diff · cause: implementation · made: Day 25 · catchable: break on purpose · the remote case's `[]` comparison printed a value unittest shortens, which `break.py` refuses to record; it compares a count now.
- **Defect** D25.88 — found: CI · at: Track B2 PR · cause: process · made: Day 25 · catchable: track-reviewer · C22.22's recorded break diffs `test_once_stop.py` against 7cf5924, which this track changes as C25.11 allows; it was not retired, and the Linux replay failed on it.
- **Defect** D25.89 — found: track-reviewer · at: Track C brief · cause: spec · made: Day 25 · catchable: spec-change PR · C25.14 adds a `telegram` `/stop` line after the halt, which `StopLeavesTest.test_telegram_stop_writes_the_end` (C25.9's `Test:`, not marked edited) refuses with its halt-only switch log; the brief edits that one assertion, a departure.
- **Defect** D25.90 — found: track-reviewer · at: Track C brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief had `test_commands_while_off` build its expectation with `status.short`, which on `main` errors at the call instead of giving C25.13's `AssertionError`.
- **Defect** D25.91 — found: track-reviewer · at: Track C brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief let C25.12's red come from "the code that uses" `short`; the driver is a subprocess that swallows the error, so each test must call `short` itself.
- **Defect** D25.92 — found: track-reviewer · at: Track C brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief offered to freeze `lock.now` in a test whose driver is a subprocess, and left out the `quiet` file without which Track A1's messages add `sendMessage`s.
- **Defect** D25.93 — found: track-reviewer · at: Track C brief · cause: process · made: Day 25 · catchable: track-reviewer · C25.14's set-up left the fake's states open: a read before the session (`first_stop`) would halt with no run's issue, `serve` cannot date or press, the other chat's `/status` after the last `/stop` is never read, and an `on` run adds an `on` line.
- **Defect** D25.94 — found: track-reviewer · at: Track C brief · cause: process · made: Day 25 · catchable: track-reviewer · the brief named neither the `same()` keys two recorded C24.15 breaks report nor C23.9's break, which the `read_each` patch changes and Track C records again.
- **Defect** D25.95 — found: track-reviewer · at: Track C brief · cause: process · made: Day 25 · catchable: track-reviewer · `test_telegram_off.py`'s module docstring also names `telegram.read`; the brief fixed only line 73's comment.
- **Defect** D25.96 — found: track-reviewer · at: Track C diff · cause: implementation · made: Day 25 · catchable: track-reviewer · `SwitchLogPhoneTest` checked each outcome only against the set of first lines sent, so one outcome written for every command passed; it compares the eleven outcomes as literals now.
- **Defect** D25.97 — found: track-reviewer · at: Track C diff · cause: process · made: Day 25 · catchable: track-reviewer · the PR body's draft said no line after the steps is indented; the parks' and refusals' items are, and `short` rests on the unindented `parks by reason:` line.
- **Defect** D25.98 — found: track-reviewer · at: Track D brief · cause: process · made: Day 25 · catchable: track-reviewer · Track D's brief left out C21.4's recorded break (`specs/breaks/day-21.json`), whose find is in `run_drift` and whose report the edited `test_spec_drift_in_the_box` changes; CI's replay would fail. The brief keeps the find line once; the PR retires the break.
- **Defect** D25.99 — found: track-reviewer · at: Track D brief · cause: process · made: Day 25 · catchable: track-reviewer · Track D's brief had `test_no_state_keeps_no_cache` read what each run found from the cache, which without a state folder lives only in a deleted temporary folder; the planted script now appends it to `found.jsonl`.
- **Defect** D25.100 — found: track-reviewer · at: Track D brief · cause: process · made: Day 25 · catchable: track-reviewer · Track D's brief read `<state>/drift-cache.json` unguarded, which on `main` raises `FileNotFoundError` instead of the red `AssertionError`.
- **Defect** D25.101 — found: track-reviewer · at: Track D brief · cause: process · made: Day 25 · catchable: track-reviewer · Track D's brief kept a copied-in cache the script never wrote, against the spec's "a script that writes no `cache.json` keeps none", untested; recorded as a departure and pinned by a test, and the spec's no-state case moved back where the spec puts it.
- **Defect** D25.102 — found: track-reviewer · at: Track D brief · cause: process · made: Day 25 · catchable: track-reviewer · Track D's brief reran a failed read in the same temporary folder, so a second run could read the first's stale `spec-drift.json`; each run has its own folder now.
- **Defect** D25.103 — found: track-reviewer · at: Track D brief · cause: process · made: Day 25 · catchable: track-reviewer · Track D's brief counted a gap between two starts with no issue (`None == None`), against the spec's "names the same run's issue"; an issue is required on both.
- **Defect** D25.104 — found: track-reviewer · at: Track D diff · cause: process · made: Day 25 · catchable: track-reviewer · Track D retired C21.4's break and recorded none in its place, so nothing broke the boxed read back onto the host; a C25.16 break `boxed = False` is recorded now.
- **Defect** D25.105 — found: track-reviewer · at: Track D diff · cause: implementation · made: Day 25 · catchable: track-reviewer · no test reached `run_drift`'s removal of the kept cache after a read that left no `cache.json`; a script that deletes its cache is tested and broken on purpose now.
- **Defect** D25.106 — found: track-reviewer · at: Track D diff · cause: implementation · made: Day 25 · catchable: track-reviewer · `preflight._forget` shared its name with `containers._forget`, which does another thing; renamed `_remove`.
- **Defect** D25.107 — found: Track L · at: Track L build · cause: spec · made: Day 25 · catchable: auditor · C25.18 asks for a `told: merged: #` line for each pull request of the run, but C25.2 has a merge made by `/merge` told by its answer and "no `merged: #5`", and every merge of a Day from the phone is a `/merge`; the test reads either as the merge told (the maintainer accepted it, 2026-12-21).
- **Defect** D25.108 — found: Track L · at: Track L build · cause: spec · made: Day 25 · catchable: auditor · C25.18's row at the PC is "the park's `git switch main; git branch -d`", but C25.10 names no command when the branch holds a commit of its own, which a `/stop` during a session that has committed leaves (Track L: `428f4eb` on `day-28/close-the-day`, park #208 with no command); `-d` refuses such a branch, and `-D` was run on the maintainer's word.
- **Defect** D25.109 — found: rehearsal · at: rehearsal · cause: process · made: Day 25 · catchable: track-reviewer · C25.15, a `hold`, had no `broken:` line: Track C ran C23.9's break again and recorded none for it (#411); this close records it.
- **Track L, the day from the phone** (C25.18, C25.19): bearing's Day 28 (Phase 20, `--data` a file) ran on 2026-12-21, from `listen` at 20:06Z to `done:` at 21:31Z, through #203 to #210: the phase-end audit, Track 0, Tracks A and B and the close, each merged by `/merge`. A `/stop` killed the close's session after it committed; `clear` at the PC, `/on`, park #208, the branch removed at the PC, and `close and on` resumed it. Its record is `docs/trial/day-25.md`, with its copies `run-25.jsonl`, `switches-25.jsonl`, `on-25.log` and `issues-25.json`, and the tests and copies landed in this close, as the spec's Track L said. Logged cost $5.54; the stopped close's session has no cost (spec Notes, C25.9).
- **Departure** — C25.19 is not met: three gaps, 140, 153 and 147 s, median 2m27s, all over 120. The box is left unticked with `Not proven:`, and its test is an expected failure, as the maintainer accepted (2026-12-21). Day 24's 8m28s and 8m32s are gone; the next saving is H25.3's.
- **Departure** — Track L was not run with nobody at the PC as the spec has it: the maintainer, away, asked the main session to start `listen` and to watch the run, and it reminded the maintainer once to send the `/stop`, which "Nobody tells the maintainer what to send" rules out. `clear` and the branch's removal were run by the main session on the maintainer's word. Recorded in the record's "Departures" 4 and "At the PC".
- **Departure** — the tracks' small ones, each in its PR's "Where to look": a pull request found open at a start sends no `opened:` but its `ready:`, `merged:` and `done:` (#404); `still` sends through a private `_send`, not `tell`, a failing server is tried once each 20 minutes, `/quiet` and `/watch` ignore trailing text, and a fourth test `test_still_at_each_wait` beyond the spec's three (#405); `checked` reads the bot only before a session or the phase-end park, not on every `ready` (#408); a stop with no session in its record writes no end line (#409); `StopLeavesTest.test_telegram_stop_writes_the_end` (C25.9) edited in one assertion for C25.14's `telegram` line after the halt, and `/status <other text>` is the short answer (#411); a cache the script leaves untouched is kept, though C25.16 says "a script that writes no `cache.json` ... leaves no kept file" of a read with none copied in (#412).
- **Departure** — an area PR merged while the Day was open: #406 (the README, 2026-12-20), which unblocked no step (`CLAUDE.md`, "While a Day is open"); and the README's "Why: no more babysitting" section with `docs/images/driver-diagram.png`, written by the maintainer, comes in this close at their request, not as a light area PR after it.
- **Departure** — breaks retired and pinned, each said in its PR: Day 06's "the switches are not read between steps" (#408), C22.22's "a frozen test file changed" at `5dc1c21` (#409), C21.4's at `d968df5`, recorded again under C25.16 (#412).
- **Known limit: branches no test fails without.** Track A1: the POSIX branch of `test_stop_issue_told` (run only in CI) (#404). Track A2: `still`'s own quiet check and its `told_last` guard (#405). Track B1: `checked`'s condition and `first_stop`'s halt-file guard (#408). Track B2: the comment's timeout and exception lines, `halt: no end line: ...`, `lone_branch`'s remote and kind checks, the no-session guard in `stop_session`; `on`'s park comment is tested through `--once` only (#409). Track C: the listener's `/status all` in more than one piece, a failing piece, a line over 4,096 characters (#411). Track D: the fake does not enforce `readonly` (#412).
- **Known limit: C23.9's break (C25.15)** now fails by an error in `halted_answer` before the test's own assertions; its recorded report, `FAILED (errors=2)`, is unchanged, so it still replays, but it no longer proves C23.9's assertions themselves (#411).
- **Known limit: the trial's `/status all` is recorded as `/status`** in the switch log (`docs/trial/day-25.md`, "What the day turned up" 3): C25.14's line holds the command's word, so only the issue's mirror tells them apart.
- **Hand-off** H25.4 → the maintainer, at this Day's stop: a `/stop` during a session that has committed leaves a branch C25.10's park names no command for, and `git branch -d` refuses it (D25.108); whether the park should say so, or the driver keep the branch's commit somewhere first, is theirs (P48 forbids `branch -D` to the driver).
- **Hand-off** H25.5 → the maintainer, at this Day's stop: the record's other findings, `docs/trial/day-25.md` "What the day turned up" 4 to 7: a second press of `close and on` gets `HTTP 400` and shows nothing; `/status` is not mirrored while the audit runs, nor on a park; the run's last issue (#209) stays open after `done:`; the reviewer's refused `Bash` call is on every review (Day 24's finding 8).
- **Hand-off** H25.6 → the maintainer, at this Day's stop: the README gained a "Why: no more babysitting" section and the diagram `docs/images/driver-diagram.png` in this close, written by the maintainer; its figures line (25 Days specified, 24 closed) is not updated by this PR.
- **Settled outside a Day** (added 2026-12-26, after this Day's close; the maintainer asked for four of them closed, and H23.2 is the session's addition): five hand-offs of earlier Days were answered where no other Day's spec cites them, so the dashboard still drew them open. H18.1: `plan.md` dropped the level 3 Day ("Course correction after Phase 3", #354). H20.2: decided at Day 20's close, where it became H20.3, and the pattern it asked for is in `tooling/counts/driver-runs.py` since #429. H23.2: Day 07's break is pinned with an `at` since #429. H24.5: closed by bearing's D27.1 (bearing #199), as its own line says. H24.11: `plan.md` settled the freeze list (#401) and the rewrites ring was redrawn (#402); the list file is not built, as `plan.md` says there. Nothing is built by this line: it is the citation the dashboard's hand-off ledger reads.
