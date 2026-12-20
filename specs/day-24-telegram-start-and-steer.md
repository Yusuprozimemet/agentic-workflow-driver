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

- [x] C24.1 **new** — `telegram.read_all` on the fake server holding, in order, `/note hello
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
      Evidence: `TelegramButtonsTest.test_read_all` passes on `main` at `59c4b6ba` (#395); seen red at Track A's start: `FAILED (errors=1)` (the spec's `AttributeError`, no `read_all`).
      broken: C24.1 a press by another person kept → AssertionError: Lists differ: [('close', 7, 'q2'), ('close', 8, 'q3'), ('on', 3, 'q5')] != [('close', 7, 'q2'), ('on', 3, 'q5')]
      broken: C24.1 a press in another chat kept → AssertionError: Lists differ: [('close', 7, 'q2'), ('on', 3, 'q5'), ('close', 6, 'q6')] != [('close', 7, 'q2'), ('on', 3, 'q5')]
      broken: C24.1 a long poll bounded as a short read → AssertionError: Tuples differ: ([], [], 'telegram: timed out') != ([('/status', 1765000001, '')], [], None)
      broken: C24.1 read with no run start keeps any date → AssertionError: Lists differ: [('/note', 1765000005)] != []
      broken: C24.1 unless never read → AssertionError: Lists differ: [('close', 7, 'q2'), ('on', 3, 'q5')] != []
- [x] C24.2 **new** — `telegram.ask(conf, "park: x\n#7", 7)` sends one `sendMessage` whose
      `reply_markup` is Track 0's two buttons for 7; `telegram.pressed(conf, "q1", "closed #7")`
      sends one `answerCallbackQuery` with `callback_query_id` `q1`; against the `refused` fake
      both return a reason that does not hold the token. Red today: `AttributeError` (no `ask`).
      Test: `TelegramButtonsTest.test_ask_and_pressed`.
      Plan: N50 "the park's answers as buttons"
      Evidence: `TelegramButtonsTest.test_ask_and_pressed` passes on `main` at `59c4b6ba` (#395); seen red at Track A's start: `FAILED (errors=1)` (the spec's `AttributeError`, no `ask`).
      broken: C24.2 ask sent no buttons → AssertionError: Lists differ: ['chat_id', 'text'] != ['chat_id', 'reply_markup', 'text']
- [x] C24.3 **new** — During a session, `/note hello world`: the fake gh logs one comment on
      the run's issue whose body is `Telegram \`/note\` from the maintainer, sent <stamp>: hello
      world`, and the answer is `noted on #<n>`; `/note` alone comments nothing and is answered
      `/note takes a text`. Red today: `AssertionError` (no comment; C23.15's answer).
      Test: `TelegramSteerTest.test_note_on_the_runs_issue` (`driver/tests/test_telegram_steer.py`).
      Plan: N50 "`/note`"; N45 "each mirrored to"
      Evidence: `TelegramSteerTest.test_note_on_the_runs_issue` passes on `main` at `0dea5447` (#396); seen red at Track B1's start: `AssertionError: Tuples differ: ([], ['another text', 'another text'], 0, None) != ([True], ['noted', 'no text'], 0, None)`.
      broken: C24.3 a /note with no text commented → AssertionError: Tuples differ: ([True, False], ['noted', 'noted'], 0, None) != ([True], ['noted', 'no text'], 0, None)
- [x] C24.4 **new** — Replaces C23.15's answer: a `/stop` dated one second before the lock's
      `started` is answered `dropped: sent before this run started`, a `/stop` from another
      chat is answered nothing, and `hello` from the maintainer's chat is answered `this driver
      takes /status, /stop, /note, /merge and /on`; no halt, no comment, the offset past all
      three; a `/on` during the session is answered `a run is going: #<n>` and mirrored. Red
      today: `AssertionError` (one answer, the old line).
      Test: `TelegramStatusTest.test_old_foreign_and_other_text` (`driver/tests/test_telegram_status.py`,
      edited), `TelegramSteerTest.test_on_while_a_run_goes`.
      Replaces: C23.15 — was: only `hello` answered, with `this driver takes /status and /stop`.
      Plan: N50 "`/on`"; N54 "until Day 24's listener a command sent before the run started is dropped"
      Evidence: both tests pass on `main` at `0dea5447` (#396); seen red at Track B1's start: `AssertionError: Lists differ: [(42, 'another text')] != [(42, 'dropped'), (42, 'commands')]` and `AssertionError: Tuples differ: ([], ['another text'], 0, None) != ([True], ['going'], 0, None)`.
      broken: C24.4 a command sent before the run acted on → AssertionError: Lists differ: [(42, 'another text')] != [(42, 'dropped'), (42, 'commands')]
- [x] C24.5 **new** — A running driver reads a press `close:<n>` on an open park of the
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
      Evidence: `TelegramParkTest.test_buttons_while_a_run_goes` and, added by the track-reviewer's diff read (D24.49), `TelegramSteerTest.test_press_after_stop_dropped` pass on `main` at `0dea5447` (#396); seen red at Track B1's start: `AssertionError: Lists differ: ['1'] != ['41', '43', '1']` and `AssertionError: Lists differ: [] != [('q10', '#99 is not an open park')]`.
      broken: C24.5 a press closes an open issue that is no park → AssertionError: Lists differ: ['41', '43', '42', '1'] != ['41', '43', '1']
      broken: C24.5 presses answered before the commands of their read → AssertionError: Lists differ: [('q10', '#99 is not an open park'), ('q12', '#98 is not an open park')] != [('q10', '#99 is not an open park')]
- [x] C24.6 **hold** — Day 23's Telegram tests pass, unedited but for C24.4's
      (`test_old_foreign_and_other_text`) and C24.17's (`PlanSwitchesTest`, extended by Track C
      after B1's edit) in `test_telegram_status.py`, whose
      `test_status_answered_during_a_session` (C23.14) is held unedited too: `test_telegram.py`,
      `test_telegram_config.py`, `test_telegram_off.py`, `test_telegram_secret.py`,
      `test_telegram_stop.py`, `test_telegram_why.py`.
      Plan: N54 "`/stop` halts as a `STOP` issue does"
      Evidence: the seven files pass on `main` at `692351e4` (#398), unedited since the spec's merge (`git diff fe3fe3d 692351e4`) but for C24.4's and C24.17's edits in `test_telegram_status.py` and C24.20's method in `test_telegram_secret.py` (Notes); broken once (below).
      broken: C24.6 chat id test inverted → AssertionError: 0 != 2
- [x] C24.7 **hold** — A `merged` line with `"by": "telegram"` is the maintainer's merge in both
      counts: `status.level_2_run` on three container-opened merges with `changed` false, the
      last with `"by": "telegram"`, counts 3, and a level 3 span holding it does not count
      (`driver/status.py:598`). True today: `level_2_run` reads no `by` (`:525-541`), the span
      reads `by != "driver"` (auditor run 1, D24.3). Track B2 adds its test and records its
      break (D24.27).
      Test: `TelegramMergeTest.test_merge_counts_as_the_maintainers` (`driver/tests/test_telegram_merge.py`).
      Plan: N49 "is the maintainer's merge in both counts: it counts toward level 2's 15"
      Evidence: `TelegramMergeTest.test_merge_counts_as_the_maintainers` passes on `main` at `a883be18` (#397), and on `main` before it (a hold: Track B2 added the test, the code was already right); broken once (below).
      broken: C24.7 a telegram merge counted at level 3 → AssertionError: telegram merge counted
- [x] C24.8 **new** — At level 1, a `/merge` read at the poll after the waited pull request's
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
      Evidence: `TelegramMergeTest.test_merge_the_waited_pr` passes on `main` at `a883be18` (#397); seen red at Track B2's start: `AssertionError: differs: told`.
      broken: C24.8 a moved head merged → AssertionError: differs: merges, told
      broken: C24.8 a telegram merge written without by → AssertionError: differs: by
      broken: C24.8 waited kept after the wait → AssertionError: differs: left
- [x] C24.9 **new** — A `/merge` read during a session, one read between steps, and one read at
      the poll of a pull request whose path check parks (a human-only path): no `pr merge`; each
      answered and mirrored `no pull request waits for your merge`; the park as today (C20.7).
      A park with a bot sends one `sendMessage` with the two buttons for its issue, its text
      starting with the park's line; with the fake server refused, the park's issue and line are
      as without a bot and stdout holds `telegram: no park message: `. Red at Track B2's start:
      `AssertionError` (B1 answers `/merge` but mirrors nothing; no `sendMessage` at a park)
      (D24.26).
      Test: `TelegramMergeTest.test_merge_only_when_waited`, `TelegramParkTest.test_park_sends_its_buttons`.
      Plan: N50 "the park's answers as buttons, `/merge`"
      Evidence: both tests pass on `main` at `a883be18` (#397); seen red at Track B2's start: `AssertionError: differs: told` and `AssertionError: differs: length 0 for 1`.
      broken: C24.9 a /merge with a text taken as /merge → AssertionError: differs: answers, mirrors
      broken: C24.9 a park sends no buttons → AssertionError: differs: length 0 for 1
- [x] C24.10 **new** — `run-steps.py listen` with no `telegram` in `driver.json` exits 2 with
      `cannot listen: driver.json names no telegram file`; with the bot's file under the state
      folder, exits 2 with `telegram.where`'s line; with a second listener holding
      `<state>/listen.lock`, exits 2 with `cannot listen: a listener is already running (pid
      <p>)`. Red today: exit 2 with `invalid choice: 'listen'` (the text differs).
      Test: `ListenTest.test_refusals` (`driver/tests/test_listen.py`).
      Plan: N50 "`/on`"
      Evidence: `ListenTest.test_refusals` passes on `main` at `692351e4` (#398); seen red at Track C's start: `AssertionError: differs: bot in the state, no bot, second listener`.
      broken: C24.10 a listener with no telegram file not refused → AssertionError: differs: no bot
      broken: C24.10 a second listener reads the driver's lock → AssertionError: differs: second listener
- [x] C24.11 **new** — `listen.run` with no driver lock reads `/on`: `start_on` (patched) is
      called once with `run-steps.py on`, the listed options and `--telegram-on <date>`, the
      answer is `on: started (pid <p>); its output in <state>/on.log`, a second `/on` in the
      same read is answered `a run is starting`; with the halt file present, `/on` is answered
      `halted: clear at the PC first` and nothing starts; an `/on` dated before the listener's
      start is answered nothing and starts nothing. Red today: `ModuleNotFoundError: No module
      named 'driver.listen'`. Test: `ListenTest.test_on_starts_the_driver`.
      Plan: N50 "`/on`"
      Evidence: `ListenTest.test_on_starts_the_driver` passes on `main` at `692351e4` (#398); seen red at Track C's start: `FAILED (errors=1)` (the spec's `ModuleNotFoundError`).
      broken: C24.11 a second /on in a read starts again → AssertionError: 2 != 1
      broken: C24.11 an /on sent before the listener acted on → AssertionError: differs: 0, 1
- [x] C24.12 **new** — One reader at a time: with a live driver lock (the test's own pid and
      `started`), `listen.run(turns=3)` makes no `getUpdates`; with a gate that takes the lock
      and returns true standing for a read in flight, it acts on nothing and the offset file is
      unchanged, and a `telegram.read_all` after it gets the same updates; after the listener
      handles a press `on:<n>`, a `read_all` gets no update. Red today: `ModuleNotFoundError`.
      Test: `ListenTest.test_one_reader_at_a_time`.
      Plan: N54 "the running driver reads the bot at its poll"
      Evidence: `ListenTest.test_one_reader_at_a_time` passes on `main` at `692351e4` (#398); seen red at Track C's start: `FAILED (errors=1)` (the spec's `ModuleNotFoundError`).
      broken: C24.12 the listener reads while a driver runs → FAILED (errors=1)
      broken: C24.12 a read the driver overtook kept → AssertionError: differs: left to the driver, overtaken read, press
- [x] C24.13 **new** — `on --telegram-on <date>` on a clean project with a step: the run's issue
      gets, after `open_run`'s body, the comment `Telegram \`/on\` from the maintainer, sent
      <stamp>: started`; with an open park, the run ends `wait: parked #<n>` and the comment is
      on `#<n>`; `on` without the option writes none. Red today: exit 2, `unrecognized
      arguments: --telegram-on`. Test: `ListenTest.test_on_is_mirrored`.
      Plan: N45 "each mirrored to"
      Evidence: `ListenTest.test_on_is_mirrored` passes on `main` at `692351e4` (#398); seen red at Track C's start: `AssertionError: differs: park, step`.
      broken: C24.13 the /on not mirrored on the run's issue → AssertionError: differs: step
      broken: C24.13 the /on not mirrored on the park waited on → AssertionError: differs: park
- [x] C24.14 **new** — The listener's buttons: `close:<n>` on an open park closes it with
      C24.5's comment; `on:<n>` closes it and starts `on` as C24.11's, answered `closed #<n>;
      on: started (pid <p>)`; a press on an issue that is not an open park closes nothing and
      starts nothing. Red today: `ModuleNotFoundError`. Test: `ListenTest.test_buttons_while_off`.
      Plan: N50 "the park's answers as buttons"
      Evidence: `ListenTest.test_buttons_while_off` passes on `main` at `692351e4` (#398); seen red at Track C's start: `FAILED (errors=1)` (the spec's `ModuleNotFoundError`).
      broken: C24.14 close and on starts nothing → AssertionError: differs: answers, starts
      broken: C24.14 an on press on no open park starts on → AssertionError: differs: answers
- [x] C24.15 **new** — The listener's other commands: `/stop` writes the halt file with
      `Telegram /stop` and is answered `halted: nothing starts until clear at the PC`;
      `/status` is answered with `status.report_lines`' lines; `/note x` and `/merge` are
      answered `no run is going`; each is one switch-log line `telegram` with its command and
      outcome, and no line of the switch log holds `x`. Red today: `ModuleNotFoundError`.
      Test: `ListenTest.test_commands_while_off`.
      Plan: N54 "`/stop` halts as a `STOP` issue does"; N45 "each mirrored to"
      Evidence: `ListenTest.test_commands_while_off` passes on `main` at `692351e4` (#398); seen red at Track C's start: `FAILED (errors=1)` (the spec's `ModuleNotFoundError`).
      broken: C24.15 /stop writes no halt → AssertionError: differs: halt
      broken: C24.15 a /note's text in the switch log → AssertionError: differs: log, note's text
- [x] C24.16 **new** — `listen.start_on` starts its program detached: on POSIX with
      `start_new_session`, on Windows with `creationflags` `CREATE_NEW_PROCESS_GROUP |
      CREATE_NO_WINDOW` (0x200 | 0x8000000) and no `DETACHED_PROCESS` (0x8) bit (D24.24; the
      `Popen` patched to record its keywords), stdout and stderr appended to the log it is given. Red today:
      `ModuleNotFoundError`. Test: `ListenTest.test_start_on_detaches`.
      Plan: N50 "`/on`"
      Evidence: `ListenTest.test_start_on_detaches` passes on `main` at `692351e4` (#398); seen red at Track C's start: `FAILED (errors=1)` (the spec's `ModuleNotFoundError`).
      broken: C24.16 DETACHED_PROCESS set on Windows → AssertionError: differs: windows
      broken: C24.16 on started with the held git settings → AssertionError: differs: held env
- [x] C24.17 **new** — `plan.md`'s "The switches" table names `/on` in "Mode: on"'s "From the
      phone" cell, and the C23.18 cells still name `/stop` and `/status`. Red today:
      `AssertionError` (the cell is empty, `plan.md:247`).
      Test: `PlanSwitchesTest.test_phone_cells_name_the_commands` (`driver/tests/test_telegram_status.py`, extended).
      Plan: none — Phase 4 asks each Telegram Day to bring the column up to its commands; the
      behaviour is C24.11's.
      Evidence: `PlanSwitchesTest.test_phone_cells_name_the_commands` passes on `main` at `692351e4` (#398); seen red at Track C's start: `AssertionError: Tuples differ: (True, True, False) != (True, True, True)`. Its third field changed C23.18's report, so C23.18's break was recorded again on this code (D24.73), below.
      broken: C24.17 the on row's phone cell empty → AssertionError: Tuples differ: (True, True, False) != (True, True, True)
      broken: C23.18 the phone cell names no /stop (three cells) → AssertionError: Tuples differ: (False, True, True) != (True, True, True)
- [x] C24.18 **new** — A day of bearing ran with every command sent from Telegram: on the copies
      of Track L (no network), the run's issues hold at least one `Telegram \`/on\` ...: started`,
      one `/status` mirror and one `/note` comment, and each `merged` line of the run log has
      `"by": "telegram"` and a `/merge` mirror for its pull request; `docs/trial/day-24.md` says
      what was done at the PC and why. Red today: `AssertionError: docs/trial/day-24.md does not
      exist` (its `self.fail`, as `test_trial_eighteen.py:85`'s, reading `day-24.md` first) (D24.32).
      Test: `TrialTwentyFourTest.test_every_command_from_the_phone` (`driver/tests/test_trial_twenty_four.py`),
      as Day 18's `test_trial_eighteen.py` reads its copies.
      Plan: N45 "each mirrored to"; N50 "`/on`, the park's answers as buttons, `/merge` and `/note`"
      Evidence: `TrialTwentyFourTest.test_every_command_from_the_phone` passes on `day-24/close-the-day` at `7e67ce37` (this PR), on the copies of bearing Day 27's run (#192 to #200): `docs/trial/day-24.md`, `run-24.jsonl`, `switches-24.jsonl`, `issues-24.json`; seen red on `main` at the close's start (`seen-red.py`): `AssertionError: docs/trial/day-24.md does not exist`. Its three `merged` lines (bearing #194, #198, #199) are each `"by": "telegram"`.
      broken: C24.18 a merge at GitHub in the copied run log → AssertionError: C24.18: #194's merged line is by 'maintainer', not telegram
- [x] C24.19 **hold** — Without `telegram` in `driver.json`, nothing changes: C13.17's tests
      (`LevelMergeTest.test_level_1_never_merges`, `OnTest.test_merge_waits_on_the_fixed_pr`,
      `MergeWaitTest.test_merged_pulled_evidence_waited`) and C20.7's pass unedited.
      Plan: N15 "the level 2 merge is switched on in a run, and refuses otherwise"
      Evidence: C13.17's three tests and C20.7's four (six in all, `test_merged_pulled_evidence_waited` in both) pass on `main` at `692351e4` (#398), their files unedited by the Day; broken once (below).
      broken: C24.19 level 2 guard dropped → FAILED (errors=1)
- [x] C24.20 **new** — After a run with a `telegram` file whose token is a known string, in
      which a `/note`, a `/merge` and a press were acted on, and a listener run with `/on` and
      `/stop`: no file under the state folder (`on.log` and `listen.lock` included), no fake gh
      call and no printed line holds the token. Its test is new in Track C, beside C23.17's,
      unedited, and broken once there (the token written into `on.log`). Red at Track C's
      start: `ModuleNotFoundError: No module named 'driver.listen'` (D24.31).
      Test: `TelegramSecretTest.test_steer_and_listen_keep_the_token` (`driver/tests/test_telegram_secret.py`).
      Plan: N54 "the bot's token is never in the container's secrets file nor in a folder the"
      Evidence: `TelegramSecretTest.test_steer_and_listen_keep_the_token` passes on `main` at `692351e4` (#398), beside C23.17's `test_token_in_no_file_call_or_line`, unchanged; seen red at Track C's start: `FAILED (errors=1)` (the spec's `ModuleNotFoundError`).
      broken: C24.20 the token written into on.log → AssertionError: Lists differ: ['folder/state/on.log'] != []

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
- **Track L, the day from the phone** (C24.18): bearing's Day 27 ran on 2026-12-19 and 20 with
  every command from Telegram: `/on`, `/status`, `/note`, three `/merge` (#194, #198, #199) and
  the park buttons (#192, #195, #196, #200). Its record is `docs/trial/day-24.md`, with its
  copies `run-24.jsonl`, `switches-24.jsonl` and `issues-24.json`; what was done at the PC (the
  set-up, park #188 closed by hand, `clear` after the `/stop`, the session's branch removed) is in
  its "What was done at the PC, and why". The first run was stopped from the phone (`/stop`,
  #193) and resumed. The test and its copies landed in this close, as the spec's Track L said.
- **Departure** — C24.6 holds `test_telegram_secret.py` "unedited", but Track C added C24.20's
  method to it and rewrote its module docstring and an import line (#398, "Where to look");
  C23.17's `test_token_in_no_file_call_or_line` is unchanged. C24.20 asked for the method there.
- **Departure** — the tracks' small ones, each in its PR's "Where to look": `read_each` for the
  spec's `read_all` in the running driver and the listener, for D24.29's order (#396, #398); a
  press whose issues read or close fails is answered `#<n> not closed: <reason>` (#396);
  `waited` is set only when the wait's first read gave a head, a failed `/merge` is answered
  `not merged: <reason>` and not mirrored, and the refused-send park is compared with a run whose
  send succeeded (#397); `stopped` mirrors on the first number of `wait: parked #a, #b`,
  `on:<n>` while halted answers `closed #<n>; halted: clear at the PC first`, and `on:<n>`'s
  answer is `closed #<n>; ` and then start's whole answer (#398).
- **Known limit: branches no test fails without.** Track A: a `/note` with spaces round its text,
  a press with an empty id, `ask`'s cut, the fake's `fail` (#395). Track B1: `/note` and `/on`
  with no run's issue, `if started is None` in `bot_stop`, `/note`'s `not noted:` answer, `/on`'s
  mirror note, a failed issues read or close on a press (#396). Track B2: the level 2 guard on
  `waited`, the failed-read drop of `waited` (D24.60), a park from `stopped` sending its buttons;
  the "at the poll of a gated pull request" case passes on any code (#397). Track C: the boxed
  listener (bearing's set-up, so Track L was its first run, and it worked), `/on` mirrored on a
  park the run opens itself, a press while halted or while a run starts, other text, `on: not
  started`, a failed read, an unreadable `listen.lock`, `--telegram-on` with `--once`, and the
  sleep after an empty read with `--poll` under 1 s (D24.72) (#398).
- **Known limit: the listener's races, not fixed** (#398): `starting` lasts one read, so a second
  `/on` in the next read, before the started run takes the driver's lock, starts a second `on`
  that refuses at the lock in `on.log` while the phone was told `on: started`; a `/stop` read
  after the started run took the lock is dropped by the run as sent before it started. A press
  has no date, so an `on:<n>` press queued before the listener starts is acted on: a spec gap.
- **Known limit: Day 07's "the guard opened without O_EXCL"** (C07.6's race line, D07.19) is
  pinned at `a883be1` in `specs/breaks/day-07.json` and not recorded again on this code: its
  test's report holds an absolute temporary path, which `break.py` refuses. #398's D24.74 says
  it was "recorded again with the new find"; it was not (D24.79), and its line below is
  corrected. C07.6's race line is held only at `a883be1` until that test prints a fixed word.
- **Known limit: no real Bot API, `gh` or Docker ran in the tracks' tests**; the fakes answer as
  Track 0's live checks said (Assumed, above). Track L ran all three for real, on bearing.
- `state/listen.lock` was left by the listener the maintainer stopped at the end of Track L (its
  process killed, not ended); the next `listen` takes over a dead pid's lock (`driver/listen.py`,
  Track C), so nothing is owed.
- `spec-drift.py` printed `next: Day 24 Track 0` from the spec's merge to the close: Track 0 was
  the spec session's live checks and has no pull request. Each step's session named the real
  next step by hand.
- **Hand-off** H24.1 → Day 25: the driver sends nothing to Telegram when it opens a pull request
  and waits on `/merge`, only parks and command answers do; away from the PC the maintainer
  cannot know when to send `/merge`, nor what to send next (Track L's finding 1; the
  maintainer's chief complaint of the day).
- **Hand-off** H24.2 → a later Day: `/status`'s answer is too long; it lists every step since
  Day 13.
- **Hand-off** H24.3 → a later Day: `/status` and `/note` during a run are mirrored on the run's
  issue but not written to `switches.jsonl` (N45's record of the switches).
- **Hand-off** H24.4 → the maintainer, no Day: on Windows a `tail -F` monitor on the driver's
  log files delivered nothing; the main session watched the run with background polling loops.
- **Hand-off** H24.5 → closed by bearing's D27.1: Day 27's close had to run `token-usage.py
  --transcripts /claude/projects` (D24.1's finding on bearing's spec); it did, in #199, checked
  before `/merge`.
- **Hand-off** H24.6 → Day 25: a `/stop` sent while the driver reads `spec-drift.py` does not
  stop the next step from starting (sent 23:25:54Z, Track A's session started 23:30:36Z, halted
  23:31:06Z): Telegram is not read between that read and the session's start.
- **Hand-off** H24.7 → Day 25: a `/stop` leaves the project on the session's branch and the run
  log without an `end` line, so the next `/on` parked twice (#195, #196) before the step ran
  again; the main session removed the branch by hand.
- **Hand-off** H24.8 → a later Day: the driver's reviewer had one refused `Bash` call on each of
  its five reviews (`denials: 1`; a `git fetch` of `pull/N/head`, or `sed` on its tool output).
- **Hand-off** H24.9 → a later Day: track sessions run `ruff` on a WSL mount and get 81 false
  `EXE002` findings (the executable bit).
- **Hand-off** H24.10 → a later spec change: `test_telegram_off.py` patches `telegram.read`,
  which `bot_stop` no longer calls (it reads with `read_each`), so C23.9's break now goes red only
  through a crash in `hidden`; point the patch at `read_each` (D24.44, #396).
- **Hand-off** H24.11 → Phase 4's end review: the freeze of earlier code and tests (C03.9 to
  C22.22, 11 rewrites, with side freezes from Days 5, 7, 11, 14 and now C24.6) is a list re-written
  in a criterion each time a Day releases a file. That has cost a criterion, a break and a recheck
  each time, and three defects (D08.58, D15.1, D10.1). Two ways out: draw a planned release
  apart from a real rewrite on the dashboard's rings (a light `dashboard/` PR), or keep the list,
  with each file's commit and release reason, in one file `tooling/gates/invariants.py` reads from
  `main` (a required check, so a full track with a brief and tests seen red). The second pays only
  if many Days follow; `plan.md` names no driver Day after 24.
- Also seen on Track L, no hand-off: the gaps of 7.5 to 10 minutes before each step are the
  `spec-drift.py` read in the container (not measured per step; Day 25 measures it first, the
  maintainer's choice of 2026-12-20); the Phase 18 end audit's `verdict: none` (its report's last
  line not exact); a listener network timeout (`WinError 10060`) delayed the last button by
  about a minute.
- The maintainer decided on 2026-12-20 that H24.6 and H24.7 stay hand-offs, not escapes of
  Day 23, and that Day 25's spec takes H24.1, H24.6, H24.7 and the slow read.
- **The tracks' defects stayed in their PR bodies**, as on Days 22 and 23; the close copies the
  43 of them below (D24.35 to D24.77). Track C's D24.63 to D24.71 carried `at: brief · cause:
  brief`, and D24.72 `cause: brief`, both off the lists: the close made them `at: Track C brief`
  and `cause: process`, as Tracks A to B2 tagged their brief findings.
- **Defect** D24.35 — found: track-reviewer · at: Track A brief · cause: process · made: Day 24 · catchable: track-reviewer · `request`'s `bound=BOUND_SECONDS` default would be read once, when the function is defined, so Day 23's patch of `BOUND_SECONDS` would stop bounding `answer`; `bound=None`, read at the call (#395).
- **Defect** D24.36 — found: track-reviewer · at: Track A brief · cause: process · made: Day 24 · catchable: track-reviewer · the copied `caught` takes no keywords, so `unless=` and `timeout=` could not pass through it, and a lambda would have turned the red into an assertion diff; `caught` takes `**kwargs` and is called with the function itself (#395).
- **Defect** D24.37 — found: track-reviewer · at: Track A brief · cause: process · made: Day 24 · catchable: track-reviewer · the brief said "eight test files" use the fake, with a grep that had no `-r`; there are six (#395).
- **Defect** D24.38 — found: track-reviewer · at: Track A brief · cause: process · made: Day 24 · catchable: track-reviewer · `read` as a wrapper, with `since=None` meaning any date, would have kept a `/stop` sent before the run when the lock gives no `started`; `read` with `None` returns a reason instead (#395).
- **Defect** D24.39 — found: break on purpose · at: Track A diff · cause: process · made: Day 24 · catchable: track-reviewer · the brief had the tests compare `read_all`'s whole result and `ask`'s whole request at once, so unittest cut two breaks' reports (`[20 chars]`, `[37 chars]`) and `break.py` refused them; each part is now its own assertion (#395).
- **Defect** D24.40 — found: track-reviewer · at: Track A diff · cause: implementation · made: Day 24 · catchable: track-reviewer · `ask` copied `answer`'s cut and `button` copied `command`'s chat check, so C23.8's and C24.6's recorded break finds occurred twice and their replays would be refused; one `cut`, and `button`'s check written the other way round (#395).
- **Defect** D24.41 — found: track-reviewer · at: Track A diff · cause: implementation · made: Day 24 · catchable: track-reviewer · no test saw `read`'s `since=None` branch (D24.38's fix): deleting it failed nothing; `test_read_all` now checks that it asks and keeps nothing, and a break of it is recorded (#395).
- **Defect** D24.42 — found: track-reviewer · at: Track A diff · cause: process · made: Day 24 · catchable: track-reviewer · the PR body said `read` with no run start behaves as on `main`; on `main` it read and acknowledged the updates and failed only on a chat message (#395).
- **Defect** D24.43 — found: track-reviewer · at: Track A diff · cause: implementation · made: Day 24 · catchable: track-reviewer · `button`'s chat check, the `on` action and the positive number had no test behind them; C24.1's fixture gains a press of `on:3`, one from the right person in another chat and one of `close:0`, and a break of the chat check is recorded (#395).
- **Defect** D24.44 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 24 · catchable: track-reviewer · the brief left `test_telegram_off.py`'s patch of `telegram.read` dead once `bot_stop` reads with `read_each`, so C23.9's recorded break now goes red only through a crash in `hidden`; recorded again, hand-off H24.10 to re-point the patch (#396).
- **Defect** D24.45 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 24 · catchable: track-reviewer · C23.15's break on `date < since` no longer reaches the edited test with `since=None`; C24.4 needs its own break on `date < started` (#396).
- **Defect** D24.46 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 24 · catchable: track-reviewer · `test_on_while_a_run_goes` was served without a gate, so `self.date()` was `None` and the expected stamp would have been the current time (#396).
- **Defect** D24.47 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 24 · catchable: track-reviewer · "import" the borrowed harness read as importing a test class, which `unittest discover` runs again, and the borrowed `session` drops the stdout the park test's second run needs (#396).
- **Defect** D24.48 — found: track-reviewer · at: Track B1 brief · cause: process · made: Day 24 · catchable: track-reviewer · moving `/status`'s mirror line could have broken C23.14's recorded break's find; the exact text is kept (#396).
- **Defect** D24.49 — found: track-reviewer · at: Track B1 diff · cause: process · made: Day 24 · catchable: track-reviewer · the order of a press against a `/stop` in one read, the reason for `read_each`, had no test; `test_press_after_stop_dropped` added (#396).
- **Defect** D24.50 — found: track-reviewer · at: Track B1 diff · cause: process · made: Day 24 · catchable: track-reviewer · the PR body's "not covered" list missed four branches no test sees, and two failures share one answer text (#396).
- **Defect** D24.51 — found: track-reviewer · at: Track B1 diff · cause: implementation · made: Day 24 · catchable: track-reviewer · `test_telegram_status.py`'s docstring had a 164-character line and its edits beyond C24.4's test went unrecorded (#396).
- **Defect** D24.52 — found: CI · at: Track B1 PR · cause: process · made: Day 24 · catchable: review · C23.9's break was recorded again in `specs/breaks/day-23.json` but not in Day 23's spec, whose `broken:` line kept the old report; CI's breaks replay failed on it (#396).
- **Defect** D24.53 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 24 · catchable: track-reviewer · the brief said a read of an open pull request asks GitHub twice; it asks once, so the moved-head case's views would have merged at the green head and never passed (#397).
- **Defect** D24.54 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 24 · catchable: track-reviewer · the brief made `record` positional on `bot_stop` and `command_answer`; the spec (D24.10) wants each new parameter keyword-only (#397).
- **Defect** D24.55 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 24 · catchable: track-reviewer · the park test compared two runs' park bodies whole; they differ by session, commit and stamp in any run (#397).
- **Defect** D24.56 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 24 · catchable: track-reviewer · the park test as worded could take the first sent message and be red with IndexError, not the spec's AssertionError (#397).
- **Defect** D24.57 — found: track-reviewer · at: Track B2 brief · cause: process · made: Day 24 · catchable: track-reviewer · two `driver/loop.py` line numbers in the brief were off by one (#397).
- **Defect** D24.58 — found: track-reviewer · at: Track B2 diff · cause: process · made: Day 24 · catchable: track-reviewer · Day 13's break "level 2 merged line without by" no longer found its line after the rewrite of `merged`, and the PR body did not say so; pinned at 0dea544 (#397).
- **Defect** D24.59 — found: track-reviewer · at: Track B2 diff · cause: process · made: Day 24 · catchable: track-reviewer · no test failed if the wait's end left `waited` in the record; the moved-head case now checks it, and a break proves it (#397).
- **Defect** D24.60 — found: track-reviewer · at: Track B2 diff · cause: implementation · made: Day 24 · catchable: track-reviewer · a failed read left the previous read's `waited`, so a `/merge` could act on an older head; a failed read now drops it (in a wrapper round the read, after D24.61) (#397).
- **Defect** D24.61 — found: CI · at: Track B2 PR · cause: process · made: Day 24 · catchable: track-reviewer · D24.60's fix sat inside the block C22.6's break finds, so CI's replay said that break no longer applies; the drop now wraps the read for the poll and the block is as at Day 22's close (#397).
- **Defect** D24.62 — found: review · at: Track B2 PR · cause: process · made: Day 24 · catchable: review · I stopped a local run of the breaks replay mid-break, which left one break written into `driver/once.py` (and `.break-active`); the next pre-push failed `test_box_recovery` on it. Restored before anything was committed or pushed; pre-push ran again on the clean tree (#397).
- **Defect** D24.63 — found: track-reviewer · at: Track C brief · cause: process · made: Day 24 · catchable: track-reviewer · `start_on` passed no `env`, so a listener-started `on` would inherit `main()`'s held `GIT_CONFIG_*` pairs and start every session with the project's hooks off (C20.3); now `env=hostgit.session_env()`, asserted in C24.16 (#398).
- **Defect** D24.64 — found: track-reviewer · at: Track C brief · cause: process · made: Day 24 · catchable: track-reviewer · C24.12's gate wrote the driver lock at every `getUpdates`, so the press phase would see a live lock and never read; now one-shot (#398).
- **Defect** D24.65 — found: track-reviewer · at: Track C brief · cause: process · made: Day 24 · catchable: track-reviewer · C24.10 allowed an in-process `main()`, whose argparse exit is a `SystemExit` error, not the expected `AssertionError`; now a subprocess only (#398).
- **Defect** D24.66 — found: track-reviewer · at: Track C brief · cause: process · made: Day 24 · catchable: track-reviewer · C24.15's `/status` lines were computed after the `/stop`, so they held the halt; now before the run, `/stop` last, and only `telegram` lines counted (4 of 5) (#398).
- **Defect** D24.67 — found: track-reviewer · at: Track C brief · cause: process · made: Day 24 · catchable: track-reviewer · C24.20's harness: `self.root` not `self.folder`, the shared offset needs higher update ids, the merge bot's token is hard-coded, the park needs author and label, and `listen.lock` is gone by the check (snapshotted now) (#398).
- **Defect** D24.68 — found: track-reviewer · at: Track C brief · cause: process · made: Day 24 · catchable: track-reviewer · the open-park fixture was named in `test_telegram_buttons.py`, which has no gh; it is `test_telegram_park.py`'s `PARKS`, with `author: me` and `labels: parked` (#398).
- **Defect** D24.69 — found: track-reviewer · at: Track C brief · cause: process · made: Day 24 · catchable: track-reviewer · listener tests would have used `after_started` dates and the stop test's gate, both of which read a driver lock a listener run has none of; now fixed integer dates (#398).
- **Defect** D24.70 — found: track-reviewer · at: Track C brief · cause: process · made: Day 24 · catchable: track-reviewer · an unreadable `listen.lock` would print `run-steps.py clear removes it`, which `clear` does not; now the listener's own line (#398).
- **Defect** D24.71 — found: track-reviewer · at: Track C brief · cause: process · made: Day 24 · catchable: track-reviewer · smaller brief faults: no flush before `Popen` (on.log's line after the child's), a float `timeout` to getUpdates, missing related test files in Runs, `--once --telegram-on` reaching the mirror (now refused), an unreachable parser named for the Namespace, and three departures unlisted (gh-order first number, `on:<n>` while halted, an old press acted on) (#398).
- **Defect** D24.72 — found: review · at: Track C diff · cause: process · made: Day 24 · catchable: track-reviewer · with `--poll` under 1 s the read's long poll is 0 s and an empty read looped straight back, a hot loop against real Telegram (named by the implementer, not in the brief); an empty read now sleeps `--poll` (#398).
- **Defect** D24.73 — found: track-reviewer · at: Track C diff · cause: process · made: Day 24 · catchable: track-reviewer · C24.17's third field changes C23.18's break report to a three-field tuple, so Day 23's recorded break no longer reports as recorded; pinned at a883be1 and recorded again on this code (#398).
- **Defect** D24.74 — found: track-reviewer · at: Track C diff · cause: process · made: Day 24 · catchable: track-reviewer · `lock.py`'s `name` keyword moved Day 07's "the guard opened without O_EXCL" find (it held C07.6's race line, D07.19) to 0 matches; pinned at a883be1, not recorded again (its report holds an absolute path; corrected at the close, D24.79) (#398).
- **Defect** D24.75 — found: track-reviewer · at: Track C diff · cause: implementation · made: Day 24 · catchable: track-reviewer · C24.14's press on a non-park was `close:42`, which never starts anything, so "starts nothing" was untested (`if action == "on":` stayed green); the press is now `on:42`, and that break is recorded (#398).
- **Defect** D24.76 — found: track-reviewer · at: Track C diff · cause: implementation · made: Day 24 · catchable: track-reviewer · a takeover guard left by a dead listener was refused as "a listener is already running (pid <dead>)" on every start, and `clear` does not remove it; the refusal now names the guard to remove by hand (#398).
- **Defect** D24.77 — found: track-reviewer · at: Track C PR · cause: process · made: Day 24 · catchable: track-reviewer · the body's draft cited a Defect id not yet written and the implementer's stale line count (#398).
- **Defect** D24.78 — found: close · at: close · cause: process · made: Day 24 · catchable: self · the session that prepared this close wrote down that it was not a phase's last close, so no blind relabel; `plan.md` says "Phase 4: Days 19-24", and the close relabels Days 19 to 24.
- **Defect** D24.79 — found: close · at: close · cause: process · made: Day 24 · catchable: track-reviewer · #398's D24.74 said Day 07's O_EXCL break was "recorded again with the new find", against its own "Where to look" and the manifest (`at: a883be1`, no new entry); the line is corrected above.
