# Day 24 — Telegram: start and steer

**Phase:** 4 · **Depends on:** Day 23 · **Expected PRs:** 6 (the spec change, Track A, Track B1, Track B2, Track C, the close)

## Goal
From the maintainer's own Telegram bot, `/on` starts the driver while it is off, a park comes
to the phone with two buttons that answer it, `/merge` merges the pull request the driver waits
on as the maintainer's merge in both counts, and `/note` puts a line on the run's issue; each
command is mirrored on the run's issue when one exists and answered once acted on; and one day
of the trial's project runs with every command sent from Telegram (N45, N49, N50; Phase 4's
"Done when").

## Why
`plan.md` ("What to build", item 10; Phase 4, Day 24) makes the phone the way to start and
steer the driver, not only to watch and stop it, with GitHub still the record. After Day 23 the
bot is read only by a running driver, at its poll: a park ends the run, so nothing reads a
button pressed under it, and nothing reads `/on`. `plan.md` ("Course correction after Phase 3")
left four questions to this spec: what listens for `/on` with no autostart, whether a park's
button also starts `on`, whether `/merge` may merge a pull request that touches a human-only
path, and where a command sent while the driver is off is mirrored.

The maintainer chose, when asked at this spec's start (2026-12-18):
- **What listens:** a new `run-steps.py listen`, left running on the PC. It reads the bot only
  while no driver holds the lock, starts `on` for `/on`, and acts on a park's buttons; a running
  driver reads the bot as on Day 23, so the bot has one reader at a time.
- **`/merge`** merges only the pull request the driver is waiting on for the maintainer's merge,
  after its checks are green and its path check has passed, with `--match-head-commit`. A pull
  request the path check parks on (a human-only path, `plan.md`, `Oversized:`) stays a merge at
  GitHub.
- **A park's buttons:** two, `close` (closes the parked issue from the maintainer's account, as
  closing it at GitHub does) and `close and on` (closes it, then starts `on`).
- **`/note <text>`** is a comment on the run's issue, answered in Telegram; no session reads it.
- **The Done-when's day** is this Day's Track L, after Tracks A to C merge: the maintainer adds
  one Day to bearing and runs it from the phone; its record is evidence at this Day's close.
- **`plan.md`'s stale Phase 4 wording** (Day 23's Notes) stays for Phase 4's end, a departure
  here as it was there.

## In scope

### Track 0 — live checks, no PR
With the bot's file Day 23 wrote (`C:\Users\HackYourFuture\yusup\driver-secrets\driver-telegram.json`)
and a one-line `python -c` that reads it and prints no token. Each is an `Assumed` line in Notes
before the track it names (D24.18):
- Before Track A: `sendMessage` with `reply_markup` `{"inline_keyboard": [[{"text": "close",
  "callback_data": "close:1"}, {"text": "close and on", "callback_data": "on:1"}]]}` to the
  maintainer's chat returns `ok`, and the phone shows the two buttons. The maintainer presses
  `close`; one `getUpdates` holds an update with `callback_query` and no `message`, whose
  `callback_query` has `id`, `from.id` 7517198878, `message.chat.id` 7517198878, `data`
  `close:1`, and no `date` of its own; `answerCallbackQuery` with that `id` returns `ok`.
- Before Track A: `getUpdates` with `timeout` 25 and nothing sent returns an empty list after
  about 25 s; with a message sent during it, it returns at once. Two `getUpdates` in flight at
  once: which of them gets the `409`.
- Before Track B1: `answerCallbackQuery` on a press read 60 s and 15 min after it was made: `ok`,
  or the error's text ("query is too old"), since a running driver reads at `--poll`.
- Before Track C: on Windows, a `run-steps.py --dry-run` started with `DETACHED_PROCESS |
  CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW` from a terminal opens no console window for its
  `gh` and `git` children, and goes on after that terminal is closed. (Run with the flags as
  first written; Track C uses `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`, D24.24. The
  maintainer closes a terminal by hand on a listener-started run before Track L.)

Run 2026-12-19, before any track; what each found is an `Assumed` line in Notes, and two of
them changed the tracks below: a press is answered too late at 60 s (D24.23), and
`DETACHED_PROCESS` gives each console child a console of its own (D24.24).

### Track A — the client (C24.1-C24.2)
- **`driver/telegram.py`**: `read` (`driver/telegram.py:132-157`) keeps its signature and return,
  `(commands, reason)` with `(word, date)` pairs, so Day 23's tests pass unedited (D24.1). It
  becomes a wrapper of a new **`read_all(state, conf, since, timeout=0, unless=None)`**, which
  returns `(commands, buttons, reason)`: commands `(word, date, rest)`, `rest` the text after the
  command's first word, stripped (`""` when none); buttons `(action, number, query_id)` from
  a new `button(update, conf)`, for an update whose `callback_query` has `from.id` and
  `message.chat.id` both the conf's `chat_id` and `data` `close:<n>` or `on:<n>` (`n` a
  positive integer), else nothing. A button has no date filter (Track 0: it has none).
  - `since` filters commands as `command()` does today (`:126`, `date < since` dropped);
    `since=None` keeps a command of any date, which `bot_stop` passes, comparing each date
    with the lock's `started` itself (B1); `read` keeps its `since` (D24.25).
  - `timeout` is `getUpdates`' long poll, and the request's bound is `timeout +
    telegram.BOUND_SECONDS` (`:15`, `:90`), so a long poll is not a client timeout (D24.2).
  - `unless`, a callable read once the answer has come: when it returns true, `read_all` keeps
    nothing and leaves the offset file unchanged. Otherwise every update is acknowledged, kept
    or not, before the caller acts on any (D24.5).
- **`telegram.ask(conf, text, number)`**: `sendMessage` with Track 0's two buttons for the parked
  issue `number`; returns `None` or the reason, as `answer` does (`:160-169`).
- **`telegram.pressed(conf, query_id, text)`**: `answerCallbackQuery` with `text`; `None` or the
  reason. Nothing here raises; no reason holds the token (`hidden`, `:77-79`). It only stops
  the phone's spinner: Track 0 found a press answered 60 s after it was made refused (`400 Bad
  Request: query is too old ...`), so a press's answer is always also sent as a message
  (`answer`), and `pressed`'s reason is printed, never acted on (D24.23).
- Track A's diff is estimated at about 250 lines with its tests (D24.28).
- **`driver/tests/fake_telegram.py`** gains `press(update_id, chat_id, data, from_id=None)` and
  a `fail` set of method names it answers `{"ok": false}`, which `request` reports as
  `telegram: the answer is not ok` (`:103-104`; the real refusal is `telegram: HTTP 400`)
  (C24.5, D24.23),
  written with the tests before the red; it already answers every other method `ok` and records
  its body (`:119-123`, `:143-144`), and it serves an update with no `message` undated.

### Track B1 — the running driver's commands and buttons (C24.3-C24.6)
`once.bot_stop` (`driver/once.py:131-160`) reads with `read_all` at every poll, between steps
(`driver/loop.py:37`) and in a session (`driver/once.py:419`), with `since=None` (D24.25). Each
command and press before a `/stop` is acted on in `update_id` order; a command or a press that
follows the `/stop` is dropped, as today's commands are (D24.29).
- **A command older than the run** (its `date` before the lock's `started`) from the maintainer's
  chat is answered `dropped: sent before this run started` and acted on in no other way; another
  chat's is answered nothing (D24.13).
- **`/note <text>`**: a comment on the run's issue, `Telegram \`/note\` from the maintainer,
  sent <UTC stamp>: <text>`, through `mirror` (`driver/once.py:162-177`); answered `noted on
  #<n>`, or `not noted:` and the mirror's note. With no text, answered `/note takes a text` and
  nothing is commented. With no run's issue (the phase end's audit), answered `no run's issue to
  note on`.
- **`/on` while a run goes**: answered `a run is going: #<run's issue>`; mirrored.
- **Other text**: answered with one line, `this driver takes /status, /stop, /note, /merge and
  /on` (replaces C23.15's line).
- **A button read by a running driver**: `close:<n>` closes issue `n` when it is open, labelled
  `parked` and the maintainer's (`issues.open_issues`, `driver/issues.py:20-50`), with the
  comment `closed from Telegram at <stamp>`, answered `closed #<n>`; `on:<n>` does the same and
  answers `closed #<n>; a run is going, so nothing more starts`. An issue that is not an open
  park of the maintainer's is not touched: answered `#<n> is not an open park`. Each answer to
  a press is a message (`answer`), since a running driver reads at `--poll` and Track 0 found a
  press too old to answer at 60 s; `pressed` is sent too, a failure printed `telegram: no press
  answer: <reason>` (D24.23); the closing comment is the record. A run meets an open park only when one is opened during it (by
  hand) or the button is stale: `once.ready` ends a run at an open park (`driver/once.py:728-733`)
  (D24.11).
- **`/merge` before B2**: answered `no pull request waits for your merge`, merging nothing and
  mirroring nothing (B2 gives it its meaning and its mirror, D24.26).
- Every new parameter of `bot_stop`, `read_switches` or `poll` is keyword-only with a default,
  and `args.telegram` is read with `getattr`: frozen tests call them positionally on `args`
  with no `telegram` (D24.10).
- Track B1's diff is estimated at about 400 lines with its tests: an `Oversized:` line if over
  (D24.28).

### Track B2 — `/merge` and the park's buttons (C24.7-C24.9)
- **The wiring** (D24.9): `wait_merge`'s `read()` (`driver/loop.py:381-428`) sets
  `record["waited"] = (number, heads[0], head)`, `head` the head that read gave (`:385`), when the path check of an `OPEN` pull request has
  passed and the driver waits for the maintainer: with `level2` `None`, or with
  `level_2_merge` returning `None` and `asked[-1]` `False` (level 2 below its count,
  `:340-349`). It is removed on every return of `wait_merge`. `bot_stop` acts on `/merge` only
  while `record` holds `waited`; so a `/merge` acts at the poll after a path check passed
  (`read_switches` runs before `read()`, `:290-293`).
- **`/merge`** with `waited` `(n, h, now)`: when `now`, the head the newest read gave, is not `h`, answered
  and mirrored `not merged: #<n> moved after its checks went green`, nothing merged (D24.4).
  Else `github.merge(project, gh, n, h)` (`driver/github.py:359-368`); a failed merge is
  answered `not merged: <reason>` and the wait goes on; a merge marks the wait so that its next
  read, which sees `MERGED`, writes `runlog.merged(..., by="telegram")`
  (`driver/runlog.py:118-127`), never `"driver"`. Mirrored on the run's issue as `/merge` with
  `merged #<n> at <h[:7]>`, and answered the same. A `/merge` with no `waited` (in a session,
  between steps, while checks are not green, at level 2 at or over its count, in the audit, or
  at the poll of a pull request the path check parks on) is answered and mirrored `no pull
  request waits for your merge`. A text after `/merge` is answered as other text.
- **A park sends its buttons**: `once.park_issue` (`driver/once.py:103-121`), once the parked
  issue's number is known and `getattr(args, "telegram", None)`-style bot is given (a new
  keyword-only `telegram=None`, D24.10), sends `ask(conf, "<the park's line>\n#<n>", n)`; a
  failed send prints `telegram: no park message: <reason>` and the park is unchanged (D24.22).
- Track B2's diff is estimated at about 450 lines with its tests: an `Oversized:` line if so
  (D24.19).

### Track C — `run-steps.py listen` (C24.10-C24.17)
- A new command `listen` in `run-steps.py`'s choices (`run-steps.py:69`), its code in a new
  `driver/listen.py`: `listen.run(args, home, turns=None)` (`turns` bounds the loop for a test)
  and `listen.start_on(argv, log)` (the detached start, patched by tests). It reads
  `driver.json` as `on` does and exits 2 without `telegram` (`cannot listen: driver.json names
  no telegram file`), with the bot's file where `telegram.where` refuses (its line, as `on`
  prints it), or while another listener holds `<state>/listen.lock` (`cannot listen: a listener
  is already running (pid <p>)`), taken as `lock.take` takes the driver's and released at its end.
- **One reader at a time, and its `since`.** `since` is the listener's own start, whole UTC
  seconds: a command sent before it is dropped unanswered (D24.13). Each turn: when the
  driver's lock is held by a live driver (`lock.read`, `lock.lives`, `driver/lock.py:121-153`),
  it reads nothing and sleeps `--poll` seconds. Else `read_all(..., timeout=min(--poll, 25),
  unless=<the driver's lock is held>)`: the offset is written before anything is acted on, so a
  driver the listener starts never reads the same updates (D24.5); a read the lock overtook
  leaves them to the driver.
- **`/on`**: with the halt file present, answered `halted: clear at the PC first`, nothing
  starts. Else `start_on` runs `run-steps.py on` detached (`start_new_session` on POSIX;
  `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW` on Windows, without `DETACHED_PROCESS`, which
  Track 0 found gives each `git` and `gh` child a console of its own, D24.24) with the
  listener's own `--project`, `--config`, `--state`, `--gh`, `--docker`, `--claude`, `--model`,
  `--poll`, `--wait-minutes`, `--session-minutes` and
  `--limit-hours`, plus `--telegram-on <date>`, output appended to `<state>/on.log`; answered
  `on: started (pid <p>); its output in <state>/on.log`. A second `/on` in the same read is
  answered `a run is starting`.
- **`--telegram-on <date>`**, a new option of `on`: the comment `Telegram \`/on\` from the
  maintainer, sent <UTC stamp>: started` goes on the run's issue after its first `open_run`
  (`driver/issues.py:186-202`); when the run ends before a session, on the park's issue it opens
  (`once.park_issue`) or names (`wait: parked #<n>`, `driver/once.py:728-733`); a refusal before
  the lock (exit 2) mirrors nothing, and its line is in `on.log` (D24.12). A run started at the
  PC writes none.
- **The buttons**: as Track B1's, except that `on:<n>`, after the close, starts `on` as `/on`
  does (`--telegram-on` the time it was read, since a press has no date); answered `closed #<n>;
  on: started (pid <p>)`.
- **`/stop`**: writes the halt file with `Telegram /stop`, as `once.write_halt` does, with no
  session; answered `halted: nothing starts until clear at the PC`.
- **`/status`**: answered with `status.report_lines`' lines, as a running driver answers it.
- **`/note` and `/merge`**: answered `no run is going`.
- **Other text**: answered as Track B1's other text.
- **The switch log**: each command or press the listener acts on is one line `{"event":
  "telegram", "command": "<word or close:n / on:n>", "outcome": "<the answer's first line>"}`
  (`driver/switchlog.py:19`). A `/note`'s text is not written.
- **The switches table**: `plan.md`'s "Mode: on" row's "From the phone" cell names `/on` to the
  bot, with `run-steps.py listen` running at the PC.
- Track C's diff is estimated at about 700 lines with its tests (a new module, a new `on`
  option, nine criteria): it carries an `Oversized:` line, kept one track because every
  criterion needs `driver.listen` (D24.28).

### Track L — the day of the trial's project, from the phone (C24.18)
After Track C merges, before the close. The maintainer adds one Day spec to bearing by hand, as
Day 18's were. Bearing's `plan.md` ends at Phase 18, Day 26 (c29e381): a Day in a new phase
starts with the phase end's audit and its park, so the first `/on` is likely answered by a park
whose `close and on` button goes on (D24.12). The maintainer writes `telegram` into the trial's
`driver.json`, starts `run-steps.py listen` at the PC, and from then on sends every command from
Telegram: `/on`, `/status` once in a session, `/note` once, `/merge` for each pull request the
driver waits on, and a park's button. `raise` and `clear` stay at the PC (`plan.md`, Phase 4).
The trial's `driver.json` says level 2, lowered to 1 (`switchlog.lowered`'s line ends
`run-steps.py raise lifts it`; `status` prints `level 2: 3 of 15 ...`): at level 1 `/merge`
acts at any count, after a `raise` only below 15, so no `raise` before the day (D24.30).
The main session writes `docs/trial/day-24.md` (the run's issues, each command with its mirror
comment's link, what was done at the PC instead and why) and copies beside it, read with no
network: `run-24.jsonl` (the run log), `switches-24.jsonl` (the switch log) and
`issues-24.json` (`gh issue view <n> --repo Yusuprozimemet/bearing --json number,comments`, one
per run's issue).

## Out of scope
- A webhook, a listener started by the system (a scheduled task, a service), and more than one
  bot or driver: the listener is started by hand at the PC (the maintainer's choice).
- `/merge` of a pull request the path check parked on, or whose checks are not green, or whose
  head moved since they went green — the maintainer, at GitHub (their choice).
- Buttons for a park's other answers (approve a phase end, a plan change): every park has the
  same two buttons, and its issue's body says what it waits for.
- `/note` read by a session.
- `/stop` during the usage limit's wait (Hand-off H23.1) — the maintainer.
- `plan.md`'s Phase 4 wording (Day 23's Notes) — Phase 4's end.

## Tracks

| Track | Owner | Work |
|---|---|---|
| 0 | main session, maintainer | live checks of the buttons, the long poll and the detached start (no PR) |
| A | implementer | C24.1-C24.2 |
| B1 | implementer | C24.3-C24.6, C24.19 (its owner: B1 and B2 change the waits) |
| B2 | implementer | C24.7-C24.9 |
| C | implementer | C24.10-C24.17, C24.20 |
| L | maintainer, main session | C24.18: the live day on bearing, its record and test in the close |

A, then B1, B2, C, each from fresh `main`; L after C. Holds already checkable are proved in this
spec-change PR by a recorded break (C24.6, C24.19); C24.7's test lands in Track B2, which
records its break (D24.27); C24.20 is `new`, its test red at Track C's start (D24.6, D24.31). A test imports what its track adds inside its tests, in the form that
gives the criterion's red (`import driver.listen`: `ModuleNotFoundError: No module named
'driver.listen'`), as Day 23's did (D23.35).

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [ ] C24.1 **new** — `telegram.read_all` on the fake server holding, in order, `/note hello
      world` from the maintainer's chat, a press `close:7` from the maintainer, a press
      `close:8` whose `from.id` is another user, and a press with `data` `drop:9`: it returns
      commands `[("/note", <date>, "hello world")]`, buttons `[("close", 7, "<query id>")]`,
      reason `None`, and the offset file holds the last `update_id` plus one; with `unless`
      returning true, it returns nothing and the offset file is unchanged; with `timeout` 25,
      the request's query holds `timeout` 25 and a fake that answers after 12 s is no failure;
      `telegram.read` on the same server returns `([("/note", <date>)], None)`; a command dated
      before `since` is dropped, and with `since=None` it is returned. Red today:
      `AttributeError: module 'driver.telegram' has no attribute 'read_all'`.
      Test: `TelegramButtonsTest.test_read_all` (`driver/tests/test_telegram_buttons.py`).
      Plan: N50 "`/on`, the park's answers as buttons, `/merge` and `/note`"
- [ ] C24.2 **new** — `telegram.ask(conf, "park: x\n#7", 7)` sends one `sendMessage` whose
      `reply_markup` is Track 0's two buttons for 7; `telegram.pressed(conf, "q1", "closed #7")`
      sends one `answerCallbackQuery` with `callback_query_id` `q1`; against the `refused` fake
      both return a reason that does not hold the token. Red today: `AttributeError` (no `ask`).
      Test: `TelegramButtonsTest.test_ask_and_pressed`.
      Plan: N50 "the park's answers as buttons"
- [ ] C24.3 **new** — During a session, `/note hello world`: the fake gh logs one comment on
      the run's issue whose body is `Telegram \`/note\` from the maintainer, sent <stamp>: hello
      world`, and the answer is `noted on #<n>`; `/note` alone comments nothing and is answered
      `/note takes a text`. Red today: `AssertionError` (no comment; C23.15's answer).
      Test: `TelegramSteerTest.test_note_on_the_runs_issue` (`driver/tests/test_telegram_steer.py`).
      Plan: N50 "`/note`"; N45 "each mirrored to"
- [ ] C24.4 **new** — Replaces C23.15's answer: a `/stop` dated one second before the lock's
      `started` is answered `dropped: sent before this run started`, a `/stop` from another
      chat is answered nothing, and `hello` from the maintainer's chat is answered `this driver
      takes /status, /stop, /note, /merge and /on`; no halt, no comment, the offset past all
      three; a `/on` during the session is answered `a run is going: #<n>` and mirrored. Red
      today: `AssertionError` (one answer, the old line).
      Test: `TelegramStatusTest.test_old_foreign_and_other_text` (`driver/tests/test_telegram_status.py`,
      edited), `TelegramSteerTest.test_on_while_a_run_goes`.
      Replaces: C23.15 — was: only `hello` answered, with `this driver takes /status and /stop`.
      Plan: N50 "`/on`"; N54 "until Day 24's listener a command sent before the run started is dropped"
- [ ] C24.5 **new** — A running driver reads a press `close:<n>` on an open park of the
      maintainer's, added to the fake gh's `fake.json` after the session starts (as
      `test_telegram_stop.py:328-333` adds its `STOP` issue): the fake gh logs `issue close <n>`
      with the comment `closed from Telegram at <stamp>`, one `answerCallbackQuery`, a message
      `closed #<n>` (`sendMessage`), and the run goes on; with `answerCallbackQuery` in
      the fake's `fail`, the close and the message are the same and stdout holds
      `telegram: no press answer: ` (D24.23); a press `on:<n>` closes it and is answered `closed #<n>; a run is going, so
      nothing more starts`; a press `close:<m>` for an issue that is not an open park is
      answered `#<m> is not an open park` and closes nothing. Red today: `AssertionError` (no
      close). Test: `TelegramParkTest.test_buttons_while_a_run_goes` (`driver/tests/test_telegram_park.py`).
      Plan: N50 "the park's answers as buttons"
- [ ] C24.6 **hold** — Day 23's Telegram tests pass, unedited but for C24.4's
      (`test_old_foreign_and_other_text`) and C24.17's (`PlanSwitchesTest`, extended by Track C
      after B1's edit) in `test_telegram_status.py`, whose
      `test_status_answered_during_a_session` (C23.14) is held unedited too: `test_telegram.py`,
      `test_telegram_config.py`, `test_telegram_off.py`, `test_telegram_secret.py`,
      `test_telegram_stop.py`, `test_telegram_why.py`.
      Plan: N54 "`/stop` halts as a `STOP` issue does"
      broken: (this PR) `chat.get("id") != conf["chat_id"]` made `==` in `driver/telegram.py` → AssertionError: 0 != 2
- [ ] C24.7 **hold** — A `merged` line with `"by": "telegram"` is the maintainer's merge in both
      counts: `status.level_2_run` on three container-opened merges with `changed` false, the
      last with `"by": "telegram"`, counts 3, and a level 3 span holding it does not count
      (`driver/status.py:598`). True today: `level_2_run` reads no `by` (`:525-541`), the span
      reads `by != "driver"` (auditor run 1, D24.3). Track B2 adds its test and records its
      break (D24.27).
      Test: `TelegramMergeTest.test_merge_counts_as_the_maintainers` (`driver/tests/test_telegram_merge.py`).
      Plan: N49 "is the maintainer's merge in both counts: it counts toward level 2's 15"
      broken: (Track B2) `!= "driver"` made `not in ("driver", "telegram")` at `driver/status.py:598` → AssertionError: telegram merge counted
- [ ] C24.8 **new** — At level 1, a `/merge` read at the poll after the waited pull request's
      path check passed, its head unchanged since the green: the fake gh logs one `pr merge <n>
      --merge --match-head-commit <h>`; the views (positional, the last repeated,
      `test_github.py:28-29`) give `OPEN` until the merge and `MERGED` after it; the run log's
      `merged` line for `<n>` has `"by": "telegram"`; the run's issue has the mirror `merged #<n>
      at <h[:7]>`, the answer says the same, and the run goes on to `main` pulled and the
      evidence wait. With the head moved after the green: no `pr merge`, answered and mirrored
      `not merged: #<n> moved after its checks went green`. Red today: `AssertionError` (no `pr
      merge`; the run ends when the views give `MERGED`, with no `by`).
      Test: `TelegramMergeTest.test_merge_the_waited_pr`.
      Plan: N49 "it breaks level 3's"; N50 "`/merge`"
- [ ] C24.9 **new** — A `/merge` read during a session, one read between steps, and one read at
      the poll of a pull request whose path check parks (a human-only path): no `pr merge`; each
      answered and mirrored `no pull request waits for your merge`; the park as today (C20.7).
      A park with a bot sends one `sendMessage` with the two buttons for its issue, its text
      starting with the park's line; with the fake server refused, the park's issue and line are
      as without a bot and stdout holds `telegram: no park message: `. Red at Track B2's start:
      `AssertionError` (B1 answers `/merge` but mirrors nothing; no `sendMessage` at a park)
      (D24.26).
      Test: `TelegramMergeTest.test_merge_only_when_waited`, `TelegramParkTest.test_park_sends_its_buttons`.
      Plan: N50 "the park's answers as buttons, `/merge`"
- [ ] C24.10 **new** — `run-steps.py listen` with no `telegram` in `driver.json` exits 2 with
      `cannot listen: driver.json names no telegram file`; with the bot's file under the state
      folder, exits 2 with `telegram.where`'s line; with a second listener holding
      `<state>/listen.lock`, exits 2 with `cannot listen: a listener is already running (pid
      <p>)`. Red today: exit 2 with `invalid choice: 'listen'` (the text differs).
      Test: `ListenTest.test_refusals` (`driver/tests/test_listen.py`).
      Plan: N50 "`/on`"
- [ ] C24.11 **new** — `listen.run` with no driver lock reads `/on`: `start_on` (patched) is
      called once with `run-steps.py on`, the listed options and `--telegram-on <date>`, the
      answer is `on: started (pid <p>); its output in <state>/on.log`, a second `/on` in the
      same read is answered `a run is starting`; with the halt file present, `/on` is answered
      `halted: clear at the PC first` and nothing starts; an `/on` dated before the listener's
      start is answered nothing and starts nothing. Red today: `ModuleNotFoundError: No module
      named 'driver.listen'`. Test: `ListenTest.test_on_starts_the_driver`.
      Plan: N50 "`/on`"
- [ ] C24.12 **new** — One reader at a time: with a live driver lock (the test's own pid and
      `started`), `listen.run(turns=3)` makes no `getUpdates`; with a gate that takes the lock
      and returns true standing for a read in flight, it acts on nothing and the offset file is
      unchanged, and a `telegram.read_all` after it gets the same updates; after the listener
      handles a press `on:<n>`, a `read_all` gets no update. Red today: `ModuleNotFoundError`.
      Test: `ListenTest.test_one_reader_at_a_time`.
      Plan: N54 "the running driver reads the bot at its poll"
- [ ] C24.13 **new** — `on --telegram-on <date>` on a clean project with a step: the run's issue
      gets, after `open_run`'s body, the comment `Telegram \`/on\` from the maintainer, sent
      <stamp>: started`; with an open park, the run ends `wait: parked #<n>` and the comment is
      on `#<n>`; `on` without the option writes none. Red today: exit 2, `unrecognized
      arguments: --telegram-on`. Test: `ListenTest.test_on_is_mirrored`.
      Plan: N45 "each mirrored to"
- [ ] C24.14 **new** — The listener's buttons: `close:<n>` on an open park closes it with
      C24.5's comment; `on:<n>` closes it and starts `on` as C24.11's, answered `closed #<n>;
      on: started (pid <p>)`; a press on an issue that is not an open park closes nothing and
      starts nothing. Red today: `ModuleNotFoundError`. Test: `ListenTest.test_buttons_while_off`.
      Plan: N50 "the park's answers as buttons"
- [ ] C24.15 **new** — The listener's other commands: `/stop` writes the halt file with
      `Telegram /stop` and is answered `halted: nothing starts until clear at the PC`;
      `/status` is answered with `status.report_lines`' lines; `/note x` and `/merge` are
      answered `no run is going`; each is one switch-log line `telegram` with its command and
      outcome, and no line of the switch log holds `x`. Red today: `ModuleNotFoundError`.
      Test: `ListenTest.test_commands_while_off`.
      Plan: N54 "`/stop` halts as a `STOP` issue does"; N45 "each mirrored to"
- [ ] C24.16 **new** — `listen.start_on` starts its program detached: on POSIX with
      `start_new_session`, on Windows with `creationflags` `CREATE_NEW_PROCESS_GROUP |
      CREATE_NO_WINDOW` (0x200 | 0x8000000) and no `DETACHED_PROCESS` (0x8) bit (D24.24; the
      `Popen` patched to record its keywords), stdout and stderr appended to the log it is given. Red today:
      `ModuleNotFoundError`. Test: `ListenTest.test_start_on_detaches`.
      Plan: N50 "`/on`"
- [ ] C24.17 **new** — `plan.md`'s "The switches" table names `/on` in "Mode: on"'s "From the
      phone" cell, and the C23.18 cells still name `/stop` and `/status`. Red today:
      `AssertionError` (the cell is empty, `plan.md:247`).
      Test: `PlanSwitchesTest.test_phone_cells_name_the_commands` (`driver/tests/test_telegram_status.py`, extended).
      Plan: none — Phase 4 asks each Telegram Day to bring the column up to its commands; the
      behaviour is C24.11's.
- [ ] C24.18 **new** — A day of bearing ran with every command sent from Telegram: on the copies
      of Track L (no network), the run's issues hold at least one `Telegram \`/on\` ...: started`,
      one `/status` mirror and one `/note` comment, and each `merged` line of the run log has
      `"by": "telegram"` and a `/merge` mirror for its pull request; `docs/trial/day-24.md` says
      what was done at the PC and why. Red today: `AssertionError: docs/trial/day-24.md does not
      exist` (its `self.fail`, as `test_trial_eighteen.py:85`'s, reading `day-24.md` first) (D24.32).
      Test: `TrialTwentyFourTest.test_every_command_from_the_phone` (`driver/tests/test_trial_twenty_four.py`),
      as Day 18's `test_trial_eighteen.py` reads its copies.
      Plan: N45 "each mirrored to"; N50 "`/on`, the park's answers as buttons, `/merge` and `/note`"
- [ ] C24.19 **hold** — Without `telegram` in `driver.json`, nothing changes: C13.17's tests
      (`LevelMergeTest.test_level_1_never_merges`, `OnTest.test_merge_waits_on_the_fixed_pr`,
      `MergeWaitTest.test_merged_pulled_evidence_waited`) and C20.7's pass unedited.
      Plan: N15 "the level 2 merge is switched on in a run, and refuses otherwise"
      broken: (this PR) `if level2 is not None and state == "OPEN" and not asked:` made `if state == "OPEN" and not asked:` in `driver/loop.py` → FAILED (errors=1)
- [ ] C24.20 **new** — After a run with a `telegram` file whose token is a known string, in
      which a `/note`, a `/merge` and a press were acted on, and a listener run with `/on` and
      `/stop`: no file under the state folder (`on.log` and `listen.lock` included), no fake gh
      call and no printed line holds the token. Its test is new in Track C, beside C23.17's,
      unedited, and broken once there (the token written into `on.log`). Red at Track C's
      start: `ModuleNotFoundError: No module named 'driver.listen'` (D24.31).
      Test: `TelegramSecretTest.test_steer_and_listen_keep_the_token` (`driver/tests/test_telegram_secret.py`).
      Plan: N54 "the bot's token is never in the container's secrets file nor in a folder the"

## Verify
```bash
python tooling/gates/test-parallel.py "test_telegram*.py"
python tooling/gates/test-parallel.py "test_listen.py"
python tooling/gates/test-parallel.py "test_trial_twenty_four.py"
python tooling/gates/test-parallel.py "test_once_stop.py"
python tooling/gates/test-parallel.py "test_wait.py"
python tooling/gates/test-parallel.py "test_on.py"
python tooling/gates/test-parallel.py "test_merge_wait.py"
python tooling/gates/test-parallel.py "test_gated_merge.py"
python tooling/gates/test-parallel.py "test_level_2_merge.py"
python tooling/gates/test-parallel.py "test_path_check.py"
python tooling/gates/test-parallel.py "test_park_body.py"
python tooling/gates/test-parallel.py "test_level_2_sentence.py"
python tooling/gates/test-parallel.py "test_status*.py"
python tooling/gates/plan-links.py
```

## Notes
- **Departure** — `plan.md`'s Phase 4 wording, as in Day 23's Notes: "Done when" names Days 19
  to 22, and Day 23's Track 0 "makes" the bot. Left for Phase 4's end, by the maintainer's
  choice of 2026-12-18.
- **Departure** — N45 says each command is mirrored on the run's issue. A command the listener
  acts on while the driver is off has no run's issue: `/on` and `close and on` are mirrored on
  the issue of the run they start, or the park it ends at; `/stop`, `/status`, `/note` and
  `/merge` sent while off are a switch-log line on the PC only, and a press's `close` is recorded
  by the parked issue's closing comment. `plan.md` left this to the spec.
- **Departure** — a `/stop` while the driver is off writes the halt file at once, where a `STOP`
  issue opened while off halts at the next `on`'s start (`once.ready`, `driver/once.py:694`,
  its `STOP` check `:703-709`). Both end with nothing starting until `clear` at the PC.
- **Departure** — N54's drop of a command older than the run is kept "until Day 24's listener";
  with the listener, such a command is now answered `dropped: sent before this run started`
  (C24.4), not acted on: it was either read by no one (the listener had not started) or left by
  the listener to a driver that started under it.
- **Risk** — the listener and the driver share the bot's offset file (`telegram.OFFSET`); the
  lock decides who reads. A press has no date, so a stale press is acted on: the parked
  issue's state, read at the press, decides.
- **Risk** — `/merge` runs `gh pr merge` on the host with the maintainer's own `gh`, the only
  command from the phone that changes `main`. Its gates: green checks, the path check, and the
  head the checks saw (`--match-head-commit`).
- **Defect** D24.1 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · `read`'s new 3-tuple broke C23.6/C23.7's tests held unedited; `read` kept, `read_all` added.
- **Defect** D24.2 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · a long poll of 25 s under `read`'s `timeout: 0` and a 10 s bound could not work; `read_all`'s `timeout`.
- **Defect** D24.3 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · C24.7 (then numbered so) passes on `main`: retagged `hold`, broken in this PR.
- **Defect** D24.4 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · `/merge` with the newest head could merge a commit pushed after the green; `heads[0]` and a moved-head answer.
- **Defect** D24.5 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · the listener acted before writing the offset, so a driver it started read the same press again.
- **Defect** D24.6 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · C24.19 and C24.20 had no track, and C24.20's test could not be green on `main`.
- **Defect** D24.7 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · C24.18 had no test, and its Day 18 precedent was wrong (`test_trial_eighteen.py`).
- **Defect** D24.8 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · C24.1's red text was wrong (now `read_all`'s `AttributeError`).
- **Defect** D24.9 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · how `/merge` reaches `wait_merge` was unsaid, and two line references were wrong.
- **Defect** D24.10 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · frozen tests call `park_issue` and `wait_merge` positionally on `args` with no `telegram`.
- **Defect** D24.11 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · a run never meets an open park at its start (`once.ready`); C24.5's test adds it after the start.
- **Defect** D24.12 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · a run that ends before a session had no `/on` mirror, and bearing's next Day starts a phase.
- **Defect** D24.13 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · a command left to the driver was dropped unanswered, and the listener's `since` was unsaid.
- **Defect** D24.14 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · the listener tests' reds are `ModuleNotFoundError`, no function was named, and `where`'s refusal had no criterion.
- **Defect** D24.15 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · Verify ran neither `test_on.py` nor three files that call what Track B changes.
- **Defect** D24.16 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · `test_telegram_status.py` is edited by two tracks; the hold named one edit.
- **Defect** D24.17 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · the bot's file path was wrong.
- **Defect** D24.18 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · the press's expiry, the `409`'s side and Windows' detached start were relied on, not in Track 0.
- **Defect** D24.19 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · no size estimate; Track B split into B1 and B2.
- **Defect** D24.20 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · `once.ready`'s and `mirror`'s line references were stale.
- **Defect** D24.21 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · the fake already answers every method and its gates do not hold a request open.
- **Defect** D24.22 — found: auditor · at: audit · cause: spec · made: Day 24 · catchable: auditor · the park's message would have read `parked: park: ...`; it now starts with the park's line.
- **Assumed** — Track 0's live checks, 2026-12-19, by the main session with a scratch script
  that read the bot's file and printed no token, the maintainer at the phone; no driver read the
  bot meanwhile. `getUpdates` with `timeout` 25 and nothing sent: `ok`, no update, after 25.0 s;
  a message sent during one: back after 3.0 s, an update with `message`. Two in flight, the
  second started 2 s after the first: the **first** got `409` (`Conflict: terminated by other
  getUpdates request ...`) after 2.1 s, the second `ok` after 20.0 s, so the newer reader wins.
  `sendMessage` with Track 0's `inline_keyboard`: `ok`, and the phone showed the two buttons.
  Three presses of `close`: each an update with `callback_query` and no `message`, query keys
  `chat_instance`, `data`, `from`, `id`, `message`, `from.id` and `message.chat.id`
  7517198878, `data` `close:1`, no `date`. `answerCallbackQuery` at once: `ok`; at 60 s and at
  900 s: `400 Bad Request: query is too old and response timeout expired or query ID is
  invalid` (D24.23).
- **Assumed** — Windows' detached start, 2026-12-19: a child started by a parent that exits at
  once, then running `git --version`, `gh --version` and a Python grandchild. With
  `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`, the grandchild had a console
  of its own (`GetConsoleWindow` non-zero, not visible on this PC; whether one shows depends on
  the default terminal); with `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`, none. Both went on
  after their parent's shell ended (D24.24). Closing a terminal window by hand was not tried:
  the maintainer tries it before Track L.
- **Defect** D24.23 — found: spec-change PR · at: spec-change PR · cause: spec · made: Day 24 · catchable: spec-change PR · a running driver answered a press with `answerCallbackQuery` alone, which Track 0 found refused at 60 s; the answer is now a message.
- **Defect** D24.24 — found: spec-change PR · at: spec-change PR · cause: spec · made: Day 24 · catchable: spec-change PR · Track C's Windows flags held `DETACHED_PROCESS`, which gives each `git` and `gh` child a console; it is dropped.
- **Defect** D24.25 — found: auditor · at: recheck · cause: spec · made: Day 24 · catchable: auditor · the `since` `bot_stop` passes to `read_all` was unsaid, and `read_all` would have dropped a command older than the run unanswered.
- **Defect** D24.26 — found: auditor · at: recheck · cause: spec · made: Day 24 · catchable: auditor · B1 answered `/merge` with C24.9's line, so C24.9's red at B2's start was unsaid; B1 now mirrors nothing.
- **Defect** D24.27 — found: auditor · at: recheck · cause: spec · made: Day 24 · catchable: auditor · C24.7's break was recorded "(this PR)", but its test lands in Track B2.
- **Defect** D24.28 — found: auditor · at: recheck · cause: spec · made: Day 24 · catchable: auditor · only Track B2 had a size estimate; A, B1 and C now have one, C with an `Oversized:` line.
- **Defect** D24.29 — found: auditor · at: recheck · cause: spec · made: Day 24 · catchable: auditor · the order of a press after a `/stop` in one read was unsaid.
- **Defect** D24.30 — found: auditor · at: recheck · cause: spec · made: Day 24 · catchable: auditor · Track L did not say the trial's level is 1 lowered from 2, so `/merge` acts only with no `raise`.
- **Defect** D24.31 — found: auditor · at: recheck · cause: spec · made: Day 24 · catchable: auditor · C24.20 was a `hold` whose test needs `driver.listen`; now `new`.
- **Defect** D24.32 — found: auditor · at: recheck · cause: spec · made: Day 24 · catchable: auditor · C24.18's red was `FileNotFoundError`; its precedent's `self.fail` gives `AssertionError`.
- **Defect** D24.33 — found: auditor · at: recheck · cause: spec · made: Day 24 · catchable: auditor · `waited` held no head to compare a moved head with; `start_on` forwarded no `--claude`; C24.6's recorded report was another test's; C24.6 left `test_status_answered_during_a_session` unheld; the `STOP` check's lines were stale.
- **Defect** D24.34 — found: auditor · at: recheck · cause: spec · made: Day 24 · catchable: auditor · C24.6's recorded break did not run the test it newly holds (re-recorded with it); C24.16 still named the dropped `DETACHED_PROCESS`; Track L's level note and the fake's `fail` reason were misquoted; C24.18 did not say the test reads `day-24.md` first.
- **Departure** — my own, 2026-12-19: I ran `break.py` on `driver/loop.py` while the spec-auditor's recheck was breaking the same line, then restored the file and deleted its `.break-active` while its break was live; its first run crashed at removing the lock and it reran clean. Breaks wait for any auditor that may run them.
