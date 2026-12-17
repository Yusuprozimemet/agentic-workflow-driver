# Day 23 — Telegram: watch and stop

**Phase:** 4 · **Depends on:** Day 22 · **Expected PRs:** 6 (the spec change, Track A, Track B, Track C1, Track C2, the close)

## Goal
From the maintainer's own Telegram bot, `/stop` halts the running driver as a `STOP` issue does
and `/status` answers with what `run-steps.py status` prints; each command is mirrored on the
run's issue and answered once acted on; the bot's token sits in a host file no container mounts;
and a run does not start on a GitHub token GitHub refuses (N45, N54; Hand-off H22.1).

## Why
`plan.md` ("What to build", item 10; Phase 4, Day 23) makes the phone a second way to watch and
stop the driver, with GitHub still the record. Today the phone can only open a `STOP` issue and
read the run's issue. Day 21 found that a session's token is checked by nothing before a step
(H21.1, moved to this Day by the maintainer as Hand-off H22.1).

The maintainer chose, when asked at this spec's start (2026-12-16):
- **The token's place:** a host JSON file, named by a new `driver.json` key `telegram`, holding
  the token and the chat id. The driver refuses to start when that file is the secrets file or
  lies under a folder a session's container mounts.
- **`/stop` runs the same halt** the `STOP` issue runs (the halt file, the report, the session
  and its container killed), with its reason naming Telegram, plus a comment on the run's issue
  and an answer in Telegram. No `STOP` issue is opened.
- **`plan.md`'s stale wording** is a departure recorded here, not a plan change now: Phase 4's
  "Done when" names Days 19 to 22 only, and Day 23's Track 0 "makes" the bot, which the
  maintainer made on 2026-12-12 (Notes). Both are fixed at Phase 4's end.

## In scope

### Track 0 — live checks, no PR
- The maintainer writes the bot's file on the host, outside the repository, the driver's home and
  any project (for example `C:\Users\HackYourFuture\driver-telegram.json`):
  `{"token": "<the token>", "chat_id": 7517198878}`. The token never goes into a chat, a commit
  or a PR.
- The main session, with a one-line `python -c` that reads the file and prints no token: the
  bot's `getMe` username; one `/status` sent from the phone seen in `getUpdates` with its
  `chat.id` and `date`; a second `getUpdates` with `offset` one past it returns no update. Each
  is an `Assumed` line before Track B. Done 2026-12-16 (Notes, "Assumed").
- Done before the spec: gh's answers to a refused token, to no token and with no network, in the
  session's image (Notes, "Assumed").

### Track A — the token check before a run (H22.1; C23.1-C23.3)
- **`driver/preflight.py`, a new `token_line(docker, image, secrets, state=None)`**, beside
  `box_line` (`driver/preflight.py:251-267`, which starts no container). It runs
  `docker run --rm --name <containers.name("gh")> --env-file <secrets> <image> gh api user`
  through `containers.run` with `containers.BOUND_SECONDS` (`driver/containers.py:12`), read at
  the call as `driver/preflight.py:221` reads it so a test can patch it, and the state folder,
  so the container is recorded while it runs and `halt` can kill it, as Day 22's bounded runs
  are (`driver/containers.py:44-52`). Exit 0 passes, whatever it prints: the fake docker answers
  an unmatched `run` with exit 0 and no output, so every boxed test passes it unchanged. Its
  lines, from the last line of stderr:
  - exit not 0 and that line holds `(HTTP 401)`:
    `cannot start: GitHub refuses the token in <secrets>: <that line>`;
  - any other exit not 0 (no `GH_TOKEN` in the file exits 4; no network exits 1, Notes):
    `` cannot start: `gh api user` in the box failed (exit <n>): <that line> ``, `<that line>`
    being `no output` when stderr holds none;
  - past the bound: the container is killed by name, and
    `` cannot start: `gh api user` in the box gave no answer in <BOUND_SECONDS> s ``.
  No line holds the token: `gh` does not print it, and the secrets file is passed by path.
- **Its callers**, each after `box_line` passes, printing its line on stderr and exiting 2 as
  `box_line`'s lines do, with no session started and no issue read:
  - `driver/once.py` `preflight`, before the image's `claude` check (`driver/once.py:394-398`):
    `--once`, and `on` once per run (`driver/loop.py:579`);
  - `run-steps.py`'s `preflight` command and `--dry-run` (`run-steps.py:226-230`), which run the
    boxed `scripts/spec-drift.py` with the same secrets file (`run-steps.py:185-188`).
  Without `container_image` it is not called (C23.3).
- **Three unfrozen test files list every named docker run** and gain `driver-gh-`:
  `driver/tests/test_box_session.py:175-186` (first in its list, before both `driver-claude-U`,
  as the check runs before the image's `claude` check),
  `driver/tests/test_reach_check.py:135-137` and `:191-192` (a known prefix, not a probe), and
  `driver/tests/test_review_loop.py:626`'s `helpers` (which `test_review_folders.py`'s
  `ReviewFoundBoxTest` inherits).

### Track B — the bot's file and the client (C23.4-C23.8)
- **`driver/config.py`, the key `telegram`**: an absolute path (`is_abs_path`,
  `driver/config.py:35`) to a file that exists, else one `cannot start:` line as for
  `container_secrets` (`driver/config.py:82-83`). Absent, nothing changes and no request is made.
- **`driver/telegram.py`, new**, standard library only (`urllib.request`, `json`); there is no
  HTTP code in `driver/` today and `requirements.txt` holds only `numpy`.
  - `load(path)` returns `(conf, None)` or `(None, line)`: the file's JSON must hold `token` (a
    non-empty string) and `chat_id` (an integer); `api` is optional, the base URL, default
    `https://api.telegram.org` (the tests point it at a local server). A line names the key that
    is wrong and never holds the token.
  - `where(path, secrets, folders)` returns a `cannot start:` line when the file, after
    `realpath` and `normcase`, is the secrets file or lies under one of the folders a session's
    container mounts: the project, the state folder and `<home>/driver` (`driver/box.py:27-34`;
    boxed git and the boxed `spec-drift.py` mount only the project and a temporary folder,
    `driver/boxgit.py:51-70`, `driver/preflight.py:56-88`). Checked whether or not
    `container_image` is set: N54 names the folder, not the run's kind.
  - `read(state, conf, since)` returns `(commands, reason)`: one `getUpdates` with `offset` from
    `<state>/telegram-offset` (none the first time) and `timeout` 0, bounded 10 s. It keeps a
    message whose `chat.id` is `conf["chat_id"]` and whose `date` is at or after `since`, as
    `(command, date)` in `update_id` order, `command` the text's first word with any `@<bot>`
    suffix cut; it writes one past the last `update_id` read to `<state>/telegram-offset`, so
    every update read, kept or not, is acknowledged. A failed read (refused connection, HTTP
    error, a body that is not JSON or not `ok`, the bound) returns `([], reason)`, writes no
    offset and raises nothing; the reason never holds the token, which is in the URL's path.
  - `answer(conf, text)` sends one `sendMessage` to `conf["chat_id"]`, bounded 10 s; text over
    4096 characters is cut to its first 4095 and `…`; it returns a reason on failure, raises
    nothing, and the reason never holds the token.
- **`driver/tests/fake_telegram.py`, new, written in Track B**: a `http.server` on 127.0.0.1 in
  a thread, serving `getUpdates` from a list (honouring `offset`; an update's `date` may be given as
  seconds from the lock file's `started`, read at the request) and recording every request's
  method, query and body; a mode per test for a refused port, an HTTP status, a body that is not
  JSON, `"ok": false` and a late answer. Tracks C1 and C2 use it, as a subprocess run reaches it
  through the file's `api`.
- **`driver/once.py` `run`** loads the file once after `config.problems` passes
  (`driver/once.py:480`) and checks `where`; a line is printed and the run exits 2 before the
  lock. The conf rides on `args.telegram` (`None` without the key), and `once.locked`
  (`driver/once.py:503`) keeps the `started` the lock was written with (`driver/lock.py:43-48`,
  whole UTC seconds, as Telegram's `date`) for the reads: the only stamp both `--once` and `on`
  write. Nothing reads the bot yet in Track B.

### Track C1 — `/stop` and the mirror (C23.9-C23.13)
- **Where the bot is read**: beside each of the two reads of the issues that act on a `STOP`
  issue in a running driver, just before the issues are read: the session's poll
  (`driver/once.py:348-353`: the step, the fix, the usage-limit resume, the reviewer and the
  phase end's audit) and `loop.read_switches` (`driver/loop.py:30-56`: between steps,
  `wait_pr`, and `poll()`'s evidence, review and merge waits). With `args.telegram` `None`,
  neither reads it. A failed read of the bot is skipped and the poll goes on to read the issues,
  so a `STOP` issue and the heartbeat do not depend on Telegram; the next poll reads the bot
  again. A `/stop` acts even when the issues cannot be read.
- **The order at one poll**: commands in `update_id` order; a `/stop` acts and the rest of that
  read is dropped unanswered (their offset is already written); a `/stop` read at the same poll
  as an open `STOP` issue halts once, naming Telegram, as the bot is read first.
- **`/stop` in a session**: `stop_session` (`driver/once.py:130-163`) gains a last parameter
  `why=None` and the read's `conf` and `date` as keywords; `why` `None` keeps
  `STOP issue #<stop_number>` and today's printed line, so its frozen callers stand. With
  `why="Telegram /stop"`, the halt file (`write_halt`, `driver/once.py:122-128`) and the printed
  line say `halt: Telegram /stop; the session is stopped`; then the report on the run's issue as
  for a `STOP` issue, then the mirror, then the answer, and only then the kill and the
  container's end. On POSIX the kill is `os.killpg` on the driver's own group and does not
  return (`driver/once.py:150-163`), so the mirror and the answer go before it; the exit is 1 on
  Windows and -9 on POSIX, as `test_once_stop.py:138` asserts for a `STOP` issue.
- **`/stop` in `read_switches`**: the halt file says `Telegram /stop`, the report closes the run's
  issue as for a `STOP` issue, the mirror and the answer follow, and the line is
  `halt: Telegram /stop; nothing more starts`, code 1.
- **The mirror**: one comment on the run's issue through `issues._comment`
  (`driver/issues.py:124`),
  `` Telegram `<command>` from the maintainer, sent <date as %Y-%m-%dT%H:%M:%SZ>: <halted | answered> ``.
  With no run's issue (the phase end's audit at a run's first step, `number` `None`), no comment,
  and the answer ends `(no run's issue to mirror on)`. A failed comment does not undo the halt:
  the answer ends `(no mirror on #N: <why>)`, `<why>` `exit <n>` from the exit code
  `issues._comment` returns (`driver/issues.py:124-128`) or `timed out` when it returns `None`.
- **The answer to `/stop`**: `halted: Telegram /stop`, then the mirror's note when there is one.

### Track C2 — `/status`, other text, and the switches table (C23.14-C23.18)
- **`/status`**: `status._report` (`driver/status.py:48-100`) is split into
  `report_lines(project, gh, state, seen=None, level=1)`, returning
  `(lines, gh_reason, reason, level_reason)` (the last read at `driver/status.py:96-97`), and
  `_report`, which prints the lines, the stderr lines and the exit code from them as today. The answer
  is the lines joined by newlines, called with the run's level as `on` passes it to `status`; the
  mirror says `answered`; the run goes on. Two `/status` in one read are answered twice.
- **Any other text from the maintainer's chat** → `this driver takes /status and /stop`, with no
  mirror.
- **`plan.md`, "The switches"**: the "From the phone" cell of "Emergency stop" gains "or `/stop`
  to the bot", and "Where am I" gains "or `/status` to the bot", as Phase 4 asks of each
  Telegram Day.

### Recorded breaks this Day moves
`break.py` needs its find-text exactly once in the file. These recorded breaks find a text this
Day edits or sits beside; the track named either leaves the text once and as it is, or records
the break again with `break.py --record`, and says which in its PR:
- **Track A**, `driver/preflight.py`: Day 10's three finds in `box_line` (`return f"cannot start:
  Docker does not run: {last}"`, `[path, "image", "inspect", image]`, `if not
  os.path.isfile(secrets):`) and Day 22's C22.10 (`"--name", name, image, "claude"`): `token_line`
  must not write a second `"--name", name, image,` line of that shape. `driver/once.py`: Day 21's
  C21.8 (`line = box_line(args.docker, image, config["containe…`) and Day 10's "the PC's claude
  checked in place of the image's".
- **Track B**, `driver/config.py`: Day 10's two finds (`is_abs_path(config["container_secrets"])`,
  `image = "container_image" in config`) and Day 11's and Day 12's key checks: the `telegram`
  check is written with its own text.
- **Track C1**, `driver/once.py`: Day 05's and Day 11's poll finds
  (`if issue["title"].startswith("STOP"))`), Day 06's, Day 10's and Day 11's finds on the bound
  and the kill (`if time.monotonic() >= deadline:`, `kill_session(proc, args.docker, …`), Day
  10's "the STOP's kill left the container running" (`end_container(proc, args.docker,
  record["contain…`) and Day 11's heartbeat (`stream.beat(`). `driver/loop.py`: Day 06's three
  (`if os.path.exists(halt):`, `once.write_halt(args.state, f"STOP issue #{number}")`, the closed
  run's issue).
- **Track C2**, `driver/status.py`: the finds of Days 07, 08, 11, 14 and 15 in `_report`, which
  the split moves into `report_lines` with their text unchanged.

## Out of scope
- `/on`, the park's answers as buttons, `/merge`, `/note`, and a listener while the driver is
  off — Day 24 (`plan.md`, Phase 4). Until then a command sent while the driver is off is
  acknowledged at the next run's first read and dropped (its `date` is before the lock's
  `started`), and nothing answers it.
- A `/stop` or `STOP` issue during the usage limit's wait (`once.wait_limit`,
  `driver/once.py:905-919`, up to 6 h, reads only the halt file) — the maintainer (Hand-off
  H23.1): a gap of the `STOP` issue already, which "as a `STOP` issue does" keeps.
- A `/stop` at a run's start (`once.ready`, `driver/once.py:596-611`, reads `STOP` issues and
  writes the halt file): a `/stop` sent before the lock is dropped by N54, and one sent in the
  moment between the lock and `ready` is read at the first poll.
- The token check before every step of `on`: it runs once per run, at its preflight
  (`driver/loop.py:579`). A token revoked during a run fails that step's first `gh` call, as
  today.
- The token check without `container_image`: the host's own `gh` runs every unboxed call, and a
  refused token fails the first of them as today.
- A second reader of the same bot (another driver, a webhook): the offset is the bot's, not the
  driver's, so one bot serves one driver (Notes).
- BotFather's command list: `status` and `stop` were set on 2026-12-12 (Notes).

## Tracks

| Track | Owner | Work |
|---|---|---|
| 0 | main session, maintainer | live checks of the bot (no PR) |
| A | implementer | C23.1-C23.3 |
| B | implementer | C23.4-C23.8 |
| C1 | implementer | C23.9-C23.13 |
| C2 | implementer | C23.14-C23.18 |

A is independent and lands first. B before C1 and C2: they read with B's client and its fake
server. C2 after C1: its `/status` is read where C1 reads `/stop`.

A test file imports what its track adds inside its tests, never at its top, and in the form
that gives the criterion's red: `import driver.telegram` or `from driver.telegram import ...`
(`from driver import telegram` raises `ImportError` instead), and `status.report_lines` read
as an attribute of `driver.status` (an `AttributeError` today), not imported by name: `track-red.py` ("Track tests seen red") counts a module that does not
load as no red at all (D23.35).

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [x] C23.1 **new** — With `container_image` and `container_secrets` set, the fake docker
      answering as `test_box_session.py`'s passing run does (`VERSION`, `HELP_ANSWER`,
      `PROBE_ANSWER` and the session's answer, suffix patched to `U`: a run that exits 0 today),
      and the `driver-gh-U` run with exit 1 and stderr ending `gh: Bad credentials (HTTP 401)`, `--once`
      exits 2 and prints on stderr exactly `cannot start: GitHub refuses the token in <secrets>:
      gh: Bad credentials (HTTP 401)`; the docker calls hold one
      `run --rm --name driver-gh-U --env-file <secrets> <image> gh api user`, no run of the
      session's container follows it, and the fake gh logs no issue read. Red today:
      `AssertionError: 0 != 2` (the run goes on to the session). Test: `TokenCheckTest.test_refused_token_stops_the_run` (`driver/tests/test_token_check.py`).
      Plan: none — Hand-off H22.1 (H21.1); no commitment of `plan.md` names a check of the
      session's token.
      Evidence: `TokenCheckTest.test_refused_token_stops_the_run` passes on `main` at `125ccacb` (#389); seen red at Track A's start: `AssertionError: 0 != 2`.
      broken: C23.1 a refused token read as any other failure → AssertionError: Tuples differ: (False, True, True, False) != (True, True, True, False)

- [x] C23.2 **new** — The same run with the `driver-gh-U` run exiting 4 with stderr ending
      `Alternatively, populate the GH_TOKEN environment variable with a GitHub API authentication token.`
      (gh's last line with no token, Notes) exits 2 with
      `` cannot start: `gh api user` in the box failed (exit 4): Alternatively, populate the GH_TOKEN environment variable with a GitHub API authentication token. ``;
      with the run held by `until_kill` and `BOUND_SECONDS` patched to 1, it exits 2 with
      `` cannot start: `gh api user` in the box gave no answer in 1 s `` and the docker calls hold
      `kill driver-gh-U`; with exit 0, the session's run follows, as today. `run-steps.py
      preflight` with the 401 answer exits 2 with C23.1's line. Red today:
      `AssertionError: 0 != 2`. Test: `TokenCheckTest.test_no_token_stops_the_run`, `TokenCheckTest.test_token_check_bounded`, `TokenCheckTest.test_preflight_refuses_the_token`, `TokenCheckTest.test_silent_failure_says_so` (`driver/tests/test_token_check.py`). The last: an exit 1 with nothing on stderr gives `` cannot start: `gh api user` in the box failed (exit 1): no output ``. `TokenCheckTest.test_good_token_goes_on` holds its last sentence (the session follows) and is green today.
      Plan: none — as C23.1.
      Evidence: its four tests pass on `main` at `125ccacb` (#389); each seen red at Track A's start: `AssertionError: 0 != 2`.
      broken: C23.2 --once runs no token check → AssertionError: 0 != 2
      broken: C23.2 the bound's line names no bound → AssertionError: Tuples differ: (False, True, False) != (True, True, False)
      broken: C23.2 run-steps.py preflight runs no token check → AssertionError: 0 != 2

- [x] C23.3 **hold** — Without `container_image`, a `--once` run makes no `driver-gh-` docker run
      and no docker call at all (`driver/tests/test_token_check.py`, the unboxed case).
      Plan: none — as C23.1.
      Evidence: the unboxed case of `test_token_check.py` passes on `main` at `125ccacb` (#389); broken once (below).
      broken: C23.3 token_line called without container_image → AssertionError: Tuples differ: (0, False) != (0, True)

- [x] C23.4 **new** — A `driver.json` whose `telegram` is relative, or names no file, prints one
      `cannot start: ` line naming the key and exits 2 before the lock; a file whose JSON lacks
      `token` or holds a `chat_id` that is not an integer prints a line naming that key, and the
      token's text is in no output. Red today: `AssertionError: 0 != 2` (the key is ignored).
      Test: `TelegramConfigTest.test_bad_key_refused` (`driver/tests/test_telegram_config.py`).
      Plan: N45 "takes commands from the maintainer's own bot"
      Evidence: `TelegramConfigTest.test_bad_key_refused` passes on `main` at `096ae89b` (#390); seen red at Track B's start: `AssertionError: 0 != 2`.
      broken: C23.4 a relative telegram path not refused as relative → AssertionError: 0 != 2

- [x] C23.5 **new** — A `telegram` file that is `container_secrets`, or lies under the project, the
      state folder or `<home>/driver` (a subfolder, and a path spelt with a `..`, included; a
      path spelt in another case, on Windows only, skipped elsewhere), prints `cannot start:
      <path> is inside <folder>, which a session's container mounts` (`<path> is the secrets
      file` for the first) and exits 2 before the lock; a file beside them passes. Red today:
      `AssertionError: 0 != 2`. Test: `TelegramConfigTest.test_file_in_a_mounted_folder_refused` (`driver/tests/test_telegram_config.py`).
      Plan: N54 "the bot's token is never in the container's secrets file nor in a folder the
      container mounts"
      Evidence: `TelegramConfigTest.test_file_in_a_mounted_folder_refused` passes on `main` at `096ae89b` (#390); seen red at Track B's start: `AssertionError: 0 != 2`.
      broken: C23.5 the bot's file not checked against the mounted folders → AssertionError: 0 != 2

- [x] C23.6 **new** — `telegram.read` against the fake server holding updates 10-13 (one from
      another chat, one dated before `since`, `/stop@AgenticDriver_bot`, `/status`) returns
      `[("/stop", d), ("/status", d)]`, asks with no `offset` the first time, writes `14` to
      `<state>/telegram-offset`, and a second read asks with `offset=14` and returns `[]`. Red
      today: `ModuleNotFoundError: No module named 'driver.telegram'` (raised inside the test, which imports `driver.telegram` in its body, not at the file's top: a module that does not load is not red for `track-red.py`). Test: `TelegramReadTest.test_read_keeps_the_chats_commands` (`driver/tests/test_telegram.py`).
      Plan: N54 "a command sent before the run started is dropped"
      Evidence: `TelegramReadTest.test_read_keeps_the_chats_commands` passes on `main` at `096ae89b` (#390); seen red at Track B's start: `FAILED (errors=1)`, the `ModuleNotFoundError` inside the test.
      broken: C23.6 the @bot suffix not cut → AssertionError: Lists differ: ['/stop@AgenticDriver_bot', '/status'] != ['/stop', '/status']

- [x] C23.7 **new** — A read against a refused port, an HTTP 401, a body that is not JSON, one
      with `"ok": false`, and a server that answers after the bound each returns `([], reason)`,
      raises nothing, leaves `<state>/telegram-offset` as it was, and no reason holds the token.
      Red today: `ModuleNotFoundError: No module named 'driver.telegram'` (raised inside the test, which imports `driver.telegram` in its body, not at the file's top: a module that does not load is not red for `track-red.py`). Test: `TelegramReadTest.test_failed_read_returns_a_reason` (`driver/tests/test_telegram.py`).
      Plan: N54 "the running driver reads the bot at its poll"
      Evidence: `TelegramReadTest.test_failed_read_returns_a_reason` passes on `main` at `096ae89b` (#390); seen red at Track B's start: `FAILED (errors=1)`, the `ModuleNotFoundError` inside the test.
      broken: C23.7 a reason's token not hidden → AssertionError: Tuples differ: ('no scheme', [], True, True, b'7') != ('no scheme', [], True, False, b'7')

- [x] C23.8 **new** — `telegram.answer` sends one `sendMessage` with `chat_id` and the text; a
      5000-character text arrives as its first 4095 characters and `…`; a failed send returns a
      reason that holds no token and raises nothing. Red today: `ModuleNotFoundError: No module
      named 'driver.telegram'` (raised inside the test, which imports `driver.telegram` in its body, not at the file's top: a module that does not load is not red for `track-red.py`). Test: `TelegramAnswerTest.test_answer_sends_one_message` (`driver/tests/test_telegram.py`).
      Plan: N45 "takes commands from the maintainer's own bot"
      Evidence: `TelegramAnswerTest.test_answer_sends_one_message` passes on `main` at `096ae89b` (#390); seen red at Track B's start: `FAILED (errors=1)`, the `ModuleNotFoundError` inside the test.
      broken: C23.8 a long text cut without its ellipsis → AssertionError: Tuples differ: (4096, 'a', False) != (4096, 'a', True)

- [x] C23.9 **hold** — With no `telegram` key, a `--once` run and an `on` run make the same gh and
      docker calls as today, the fake server gets no request, and the state folder holds no
      `telegram-offset` (`driver/tests/test_telegram_off.py`).
      Plan: none — keeps every driver without a bot as it is; no commitment names that.
      Evidence: `test_telegram_off.py` passes on `main` at `60c009a1` (#391); broken once (below).
      broken: C23.9 the bot read with no telegram key → AssertionError: differs: 0, 1, 2

- [x] C23.10 **new** — A `/stop` sent during a boxed session, in the in-process harness of
      `test_box_kill.py:67-98` (`os.killpg` patched, the session's run held by `until_kill`), the
      fake server giving it at the second poll with a `/status` after it in the same read: the halt
      file reads `halted at <stamp>: Telegram /stop`; stdout holds `halt: Telegram /stop; the
      session is stopped`; the fake gh logs the report on the run's issue as for a `STOP` issue,
      then one comment `` Telegram `/stop` from the maintainer, sent <date>: halted ``; the fake
      server gets one `sendMessage`, `halted: Telegram /stop`, and none for the `/status`; the
      docker calls end with the `kill` of the session's container; the exit is 1. The test checks the halt file with `exists()` before it reads it. Red today:
      `AssertionError` (no halt file; nothing kills the `until_kill` run, so the fake gives up
      after its 30 seconds and exits 1, `driver/tests/fake_docker.py:16-18`: the red run takes
      about 30 seconds). Test: `TelegramStopTest.test_stop_during_a_session` (`driver/tests/test_telegram_stop.py`).
      Plan: N54 "`/stop` halts as a `STOP` issue does"; N45 "each mirrored to the run's issue, so
      GitHub stays the record"
      Evidence: `TelegramStopTest.test_stop_during_a_session` passes on `main` at `60c009a1` (#391); seen red at Track C1's start: `AssertionError: differs: 0, 1, 2, 3, 4, 5`; broken once by the close (D23.86, below).
      broken: C23.10 the session poll reads no /stop → AssertionError: differs: 0, 1, 2, 3, 4, 5

- [x] C23.11 **new** — A `/stop` read by `on` between steps, and one read during the merge wait:
      the halt file says `Telegram /stop`, the run's issue gets the report and is closed as for a
      `STOP` issue, the mirror comment and the answer follow, the line is `halt: Telegram /stop;
      nothing more starts`, exit 1, and no further step starts. With a `STOP` issue open at the
      same poll, one halt, naming Telegram. Red today: `AssertionError` (the next step starts;
      `test_stop_and_stop_issue_one_halt` on the halt's reason, which names `STOP issue #N` today).
      Test: `TelegramStopTest.test_stop_between_steps`, `TelegramStopTest.test_stop_in_the_merge_wait`, `TelegramStopTest.test_stop_and_stop_issue_one_halt` (`driver/tests/test_telegram_stop.py`).
      Plan: N54 "`/stop` halts as a `STOP` issue does"
      Evidence: its three tests pass on `main` at `60c009a1` (#391); seen red at Track C1's start: `differs: 0, 1, 3, 4, 5, 6` (between steps, the merge wait) and `differs: 0, 1, 2, 4, 5` (one halt); broken once by the close (D23.86, below).
      broken: C23.11 the between-steps halt exits 0 → AssertionError: differs: 5

- [x] C23.12 **new** — A `/stop` while every issue call fails (the fake gh's `issue_code`,
      switched on after the session starts as `test_once_stop.py:32-41`'s `POLL_FAILS` does:
      set from the start, `once.ready` refuses first, `driver/once.py:602-604`) still halts the
      session; the fake server hands out the `/stop` only at a `getUpdates` when the fake gh's
      `fake.json` holds `issue_code` 1, read at the request, as C23.15 reads the lock, and the
      test's fake claude keeps `issue_code` at 1 until the halt file exists (not `POLL_FAILS`'s
      2 seconds, so the mirror cannot run after the reset), and the answer ends `(no mirror on #N: exit 1)`. A `/stop` in the
      phase end's audit at a run's first step halts it, with no comment, and the answer ends
      `(no run's issue to mirror on)`. With the fake server's port refused and a `STOP` issue
      open, the session halts on the `STOP` issue as today. Red today: `AssertionError` (the
      first two do not halt). Test: `TelegramStopTest.test_stop_with_issue_calls_failing`, `TelegramStopTest.test_stop_in_the_audit` (`driver/tests/test_telegram_stop.py`). The refused port with a `STOP` issue open is green today: `TelegramStopTest.test_refused_port_stop_issue_halts`, outside `Test:`.
      Plan: N54 "the running driver reads the bot at its poll"
      Evidence: its two tests pass on `main` at `60c009a1` (#391); seen red at Track C1's start: `differs: 0, 1, 2` (issue calls failing) and `differs: 0, 2` (the audit). The fake claude keeps `issue_code` 1 until the kill, not until the halt file exists (Departure below, D23.65); broken once by the close (D23.86, below).
      broken: C23.12 a failed mirror says nothing → AssertionError: differs: 2

- [x] C23.13 **hold** — A `STOP` issue still halts with `STOP issue #N` as its reason: the halt
      file's text after its stamp and the printed line, compared with the stamp cut, in a run
      with a `telegram` file and in one without (`driver/tests/test_telegram_why.py`; the frozen
      `test_once_stop.py` and `test_wait.py:177-190` stay green too, C22.22).
      Plan: N54 "`/stop` halts as a `STOP` issue does"
      Evidence: `test_telegram_why.py`, `test_once_stop.py` and `test_wait.py` pass on `main` at `60c009a1` (#391); broken once (below).
      broken: C23.13 stop_session's why defaulted to Telegram /stop → AssertionError: differs: 0, 1

- [x] C23.14 **new** — A `/status` during a session is answered with the lines
      `status.report_lines` returns, joined by newlines: the answer holds an `in progress:
      <step> (session ` line and a `mode: on (pid ` line (the lock is taken at
      `driver/once.py:508` and released after the run at `:523`, so `status` then prints `mode: off`), and its lines that do not
      depend on the live session (level, halt, the run's issue, parks) equal those of the `run-steps.py status` run on the same
      state folder after the session; it is mirrored as `` Telegram `/status` from the maintainer, sent <date>: answered ``; two
      `/status` in one read give two answers and two comments; the session goes on and ends as
      the fake claude ends, with no halt file. Red today: `AssertionError` (the fake server gets
      no `sendMessage`). Test: `TelegramStatusTest.test_status_answered_during_a_session` (`driver/tests/test_telegram_status.py`).
      Plan: N45 "each mirrored to the run's issue, so GitHub stays the record"
      Evidence: `TelegramStatusTest.test_status_answered_during_a_session` passes on `main` at `5561683c` (#392); seen red at Track C2's start: `AssertionError: 0 != 2`. The run's issue line is checked against the run's issue, not a later `status` (Departure below); broken once by the close (D23.86, below).
      broken: C23.14 a /status not mirrored → AssertionError: 0 != 2

- [x] C23.15 **new** — A `/stop` dated one second before the lock's `started` (the fake server
      dates it at the request, from the lock file's `started`, which exists by the first poll), a `/stop` from
      another chat, and `hello` from the maintainer's chat: no halt, no comment; only `hello` is
      answered, with `this driver takes /status and /stop`; the offset moves past all three. Red
      today: `AssertionError` (no `sendMessage`). Test: `TelegramStatusTest.test_old_foreign_and_other_text` (`driver/tests/test_telegram_status.py`).
      Plan: N54 "a command sent before the run started is dropped"
      Evidence: `TelegramStatusTest.test_old_foreign_and_other_text` passes on `main` at `5561683c` (#392); seen red at Track C2's start: `Lists differ: [] != [{'chat_id': 42, 'text': 'this driver takes /status and /stop'}]`; broken once by the close (D23.86, below).
      broken: C23.15 a command sent before the run kept → AssertionError: Lists differ: [{'chat_id': 42, 'text': 'halted: Telegram /stop'}] != [{'chat_id': 42, 'text': 'this driver takes /status and /stop'}]

- [x] C23.16 **hold** — `run-steps.py status` prints what it prints today after the split
      (`test_status.py`, `test_status_trial.py`, `test_status_level.py`, frozen, C22.22), and
      `_report` still exits 2 on `level_reason` (`test_level_in_force.py:151-154`, the only test
      that bites when it is dropped).
      Plan: none — the PC's `status` is Day 7's and Day 11's; the split serves C23.14.
      Evidence: `test_status.py`, `test_status_trial.py`, `test_status_level.py` and `test_level_in_force.py` pass on `main` at `5561683c` (#392), the first three unchanged; broken twice (below).
      broken: C23.16 report_lines drops its refusals line → AssertionError: 'refusals: 3' not found in ['mode: off', 'level: 1', 'halt: none', "run's issue: none", 'open parks: none', 'in progress: none', 'steps:', '  2026-11-08T10:00:00Z Step A: opened: #20, $0.10, refusals 2, session `s1`', '  2026-11-08T10:00:00Z Step B: opened: #20, $0.10, refusals 1, session `s2`', 'parks by reason: none', '  2 Bash: {"command": "git push --force"}', '  1 Edit: {}', 'cost: $0.20, merged pull requests 0 (baseline $1.86)', 'level 2: 0 of 15 pull requests in a row merged without a change asked']
      broken: C23.16 _report's if level_reason: return 2 dropped → AssertionError: differs: 0

- [x] C23.17 **hold** — After a run with a `telegram` file whose token is a known string, in which
      a `/status` was answered and then a `/stop` halted it (both asserted first): no file under
      the state folder, no fake gh call (comment bodies included), no fake docker call and no
      printed line holds the token (`driver/tests/test_telegram_secret.py`).
      Plan: N54 "the bot's token is never in the container's secrets file nor in a folder the
      container mounts"
      Evidence: `test_telegram_secret.py` passes on `main` at `5561683c` (#392); broken once (below). On the code before Track C2 it failed on its first assertion, the `/status` answered (`1 != 2`), not on the token.
      broken: C23.17 the mirror comment carries conf["token"] → AssertionError: Lists differ: ['folder/gh/bodies.jsonl'] != []

- [x] C23.18 **new** — `plan.md`'s "The switches" table names `/stop` in "Emergency stop"'s and
      `/status` in "Where am I"'s "From the phone" cells. Red today: `AssertionError` (neither
      cell holds its command). Test: `PlanSwitchesTest.test_phone_cells_name_the_commands` (`driver/tests/test_telegram_status.py`), which reads `plan.md`, picks the rows by their switch, "Emergency stop" and "Where am I", and asserts that the first's "From the phone" cell holds `/stop` and the second's `/status`.
      Plan: none — Phase 4 asks each Telegram Day to bring the column up to its commands; the
      behaviour is C23.10's and C23.14's.
      Evidence: `PlanSwitchesTest.test_phone_cells_name_the_commands` passes on `main` at `5561683c` (#392); seen red at Track C2's start: `Tuples differ: (False, False) != (True, True)`; broken once by the close (D23.86, below).
      broken: C23.18 the phone cell names no /stop → AssertionError: Tuples differ: (False, True) != (True, True)

## Verify
```bash
python tooling/gates/test-parallel.py "test_token_check.py"
python tooling/gates/test-parallel.py "test_telegram*.py"
python tooling/gates/test-parallel.py "test_once_stop.py"
python tooling/gates/test-parallel.py "test_wait.py"
python tooling/gates/test-parallel.py "test_status*.py"
python tooling/gates/test-parallel.py "test_level_in_force.py"
python tooling/gates/test-parallel.py "test_box_session.py"
python tooling/gates/test-parallel.py "test_reach_check.py"
python tooling/gates/test-parallel.py "test_review_*.py"
grep -n "to the bot" plan.md
python tooling/gates/plan-links.py
```

## Notes
- **Departure** — `plan.md` (Phase 4) says Day 23's Track 0 makes the bot as a live check; the
  maintainer made @AgenticDriver_bot on 2026-12-12, with groups off and the commands `status`
  and `stop`, so Track 0 checks that bot. Phase 4's "Done when" names Days 19 to 22 and not 23
  and 24. Both are left for Phase 4's end, by the maintainer's choice of 2026-12-16.
- **Departure** — the token check (H22.1) is not a commitment of `plan.md`; it is here because
  the maintainer moved it here (Day 22, Hand-off H22.1), and its criteria carry `Plan: none`. It
  runs once per run, not before every step (Out of scope).
- **Departure** — "What a halt does" (`plan.md`, "The switches") kills before it reports. A
  `/stop` in a session reports, mirrors and answers before the kill, as `stop_session` already
  reports before its kill for a `STOP` issue: on POSIX the kill ends the driver's own process
  group, so nothing after it runs. The halt file is written first, so every tool call of the
  session is refused from then on.
- **Assumed** — gh in the session's image (gh 2.46.0, Docker 29.9.3, 2026-12-16):
  `docker run --rm -e GH_TOKEN=ghp_notarealtoken… agentic-workflow-driver-session:2.1.322 gh api user`
  → exit 1, last stderr line `gh: Bad credentials (HTTP 401)`, the error's JSON on stdout; with
  no `GH_TOKEN`, exit 4 and the last stderr line `Alternatively, populate the GH_TOKEN environment
  variable with a GitHub API authentication token.` (seen 2026-12-16); with no network, exit 1 and a line asking to check the connection (the
  spec-auditor's runs, 2026-12-16).
- **Assumed** — the Bot API keeps an update until `getUpdates` is called with an `offset` past
  it, and 24 hours at most; `sendMessage`'s text is 1 to 4096 characters; a message's `date` is
  Unix seconds; `getUpdates` answers 409 while a webhook is set or another `getUpdates` runs, and
  the offset is the bot's, so a second reader takes the other's commands: the API's
  documentation (core.telegram.org/bots/api), read 2026-12-16; the offset half seen live in
  Track 0 (next line).
- **Assumed** — Track 0's live checks, 2026-12-16, by the main session with a script that read
  the maintainer's file (`C:\Users\HackYourFuture\yusup\driver-secrets\driver.json`, keys
  `chat_id` and `token`, outside the checkout and any project) and printed no token: `getMe` →
  `ok` true, username `AgenticDriver_bot`; `getWebhookInfo` → no webhook URL set; `getUpdates`
  → one update, `update_id` 165048590, `chat.id` 7517198878, text `/status`, `date` 1797450577
  (2026-12-16T19:49:37Z, Unix seconds); `getUpdates` with `offset` 165048591 → `ok` true, no
  update, and a plain `getUpdates` after it → no update: the offset acknowledged it.
- **Assumed** — Python's `urllib.request` errors (`URLError`, `HTTPError`, `TimeoutError`) carry
  no URL in their `str`, so a reason built from them holds no token: the spec-auditor's run on
  Python 3.12.10, 2026-12-16; C23.7's test shows it again.
- The state folder is mounted read-only into the session's container (`driver/box.py:27-34`), so
  `<state>/telegram-offset` is readable by a session: it holds an update number, never the
  token.
- H20.3 (a light area PR for `tooling/counts/driver-runs.py`'s pattern) is still owed and is not
  this Day's.
- **Defect** D23.1 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  the mirror and the answer came after the kill, which on POSIX ends the driver's process
  (`os.killpg`), so neither would happen on CI, and the exit was given as 1 only; both now go
  inside `stop_session` before the kill, exit 1 or -9 (fixed in this spec-change PR).
- **Defect** D23.2 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: break on purpose ·
  C23.15's (now C23.13's) break could not be recorded on the frozen tests, whose report holds
  the halt file's stamp; a new test compares the reason with the stamp cut (fixed in this
  spec-change PR).
- **Defect** D23.3 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  C23.9's break was put in Track B, where nothing reads the bot yet, so it could not bite; moved
  to Track C1 (fixed in this spec-change PR).
- **Defect** D23.4 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  `test_review_loop.py:626`'s `helpers` (and `test_review_folders.py`'s subclass) fail on a
  `driver-gh-` run and were not named; Track A now lists them (fixed in this spec-change PR).
- **Defect** D23.5 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  Verify gave `test-parallel.py` five patterns, which it refuses (exit 2); one line each now
  (fixed in this spec-change PR).
- **Defect** D23.6 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  two Red today lines named `ModuleNotFoundError` for tests that run after Track B made the
  module; each now names the assertion that fails (fixed in this spec-change PR).
- **Defect** D23.7 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  "skipped as a failed read of the issues is" would have skipped the issues read too, so a bot
  out of reach turned off the `STOP` issue and the heartbeat; the poll now goes on, and C23.12
  has the case (fixed in this spec-change PR).
- **Defect** D23.8 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  the Goal said "a step does not start" but `on` runs the check once per run; the Goal now says
  "a run", and Out of scope says why (fixed in this spec-change PR).
- **Defect** D23.9 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  Out of scope said `preflight` and `--dry-run` start no container; they run the boxed
  `spec-drift.py` with the secrets file, so the check now runs there too (fixed in this
  spec-change PR).
- **Defect** D23.10 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  every exit not 0 read as "GitHub refuses the token", though no token exits 4 and no network 1;
  only a `(HTTP 401)` line says so now, any other a line of its own (fixed in this spec-change
  PR).
- **Defect** D23.11 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  C23.2's bound was faked by no named means, and a `None` code makes no `kill` call; the test
  now holds the run with `until_kill` and patches the bound to 1 s (fixed in this spec-change
  PR).
- **Defect** D23.12 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  C23.1's Red today held only with the image's `claude` answered, and "no claude run" is true in
  every boxed run; the fixture is named and the half is "no run of the session's container"
  (fixed in this spec-change PR).
- **Defect** D23.13 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  C23.13 (now C23.14) compared the status lines exactly, elapsed times included, left the level
  unsaid and dropped `gh_reason`; it now compares with the elapsed figures cut, at the run's
  level, and `report_lines` returns both reasons (fixed in this spec-change PR).
- **Defect** D23.14 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  C23.12's fake failed only `issue list`, so the mirror comment would succeed; it now uses the
  fake gh's `issue_code` (fixed in this spec-change PR).
- **Defect** D23.15 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  C23.5's path in another case names a missing file on a case-sensitive file system; that case
  is Windows only now (fixed in this spec-change PR).
- **Defect** D23.16 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  three behaviours had no criterion: commands after a `/stop` in one read, a `/stop` and a `STOP`
  issue at one poll, two `/status` in one read; C23.10, C23.11 and C23.14 now hold them (fixed in
  this spec-change PR).
- **Defect** D23.17 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  Track C carried nine criteria and three subprocess test files, over the 400-line diff Day 22's
  tracks overran; split into C1 and C2, and Track B writes the fake server they share (fixed in
  this spec-change PR).
- **Defect** D23.18 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  three `Plan:` lines quoted a commitment their check does not test (C23.4, C23.8 and C23.18);
  each now quotes what it tests, C23.18 `Plan: none` (fixed in this spec-change PR).
- **Defect** D23.19 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  `token_line` took no state folder, so its container would not be recorded and `halt` could not
  kill a hung check; it takes the state, as Day 22's bounded runs do (fixed in this spec-change
  PR).
- **Defect** D23.20 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  the 409 of a second reader or a webhook was relied on but not assumed; an `Assumed` line and an
  Out of scope line now say one bot serves one driver (fixed in this spec-change PR).
- **Defect** D23.21 — found: auditor · at: audit · cause: spec · made: Day 23 · catchable: self ·
  three line numbers were off (`BOUND_SECONDS` at `containers.py:12`, the config load at
  `once.py:480`, `ready` at `once.py:596`) (fixed in this spec-change PR).
- **Defect** D23.22 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: seen red ·
  C23.1's and C23.2's fixture failed on purpose and gave no probe answer, so `--once` already
  exited 2 and the Red today `0 != 2` was false; the fixture is `test_box_session.py`'s passing
  run (fixed in this spec-change PR).
- **Defect** D23.23 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: self ·
  C23.14 compared a `/status` taken during the session with a `status` run after it, which
  prints `in progress: none`; it now compares only the lines that do not depend on the live
  session (fixed in this spec-change PR).
- **Defect** D23.24 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: self ·
  `report_lines` dropped `level_reason`, so `_report` could not exit 2 as today on an unread
  switch log; it returns it, and C23.16 names `test_status_level.py` (fixed in this spec-change
  PR).
- **Defect** D23.25 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: self ·
  C23.10 asked for the unboxed subprocess harness and the boxed in-process one at once; it is
  `test_box_kill.py`'s, exit 1 (fixed in this spec-change PR).
- **Defect** D23.26 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: self ·
  the mirror's failure `<reason>` had no source: `issues._comment` returns an exit code; the
  answer says `exit <n>` or `timed out` (fixed in this spec-change PR).
- **Defect** D23.27 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: self ·
  C23.12's `issue_code` set from the start refuses at `once.ready`, and C23.15's date depends on a
  `started` unknown before the run; the first is switched on mid-session, the second dated by
  the fake server at the request (fixed in this spec-change PR).
- **Defect** D23.28 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: self ·
  `driver-gh-U` goes first in `test_box_session.py`'s list, not before the session's run, and a
  patched `BOUND_SECONDS` needs `token_line` to read it at the call (fixed in this spec-change
  PR).
- **Defect** D23.29 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: self ·
  C23.14 counted `mode` among the lines that do not depend on the live session, but the lock
  is held during it and released after, so the two could never be equal; `mode: on (pid ` is
  asserted on its own (fixed in this spec-change PR).
- **Defect** D23.30 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: seen red ·
  C23.16 named test files that stay green when `_report`'s `level_reason` exit is broken; only
  `test_level_in_force.py` bites, so it is named and run in Verify (fixed in this spec-change PR).
- **Defect** D23.31 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: self ·
  C23.12 did not say when the fake server gives the `/stop`, so its `exit 1` half hung on timing
  against `POLL_FAILS`; the server hands it out only once `fake.json` holds `issue_code` 1
  (fixed in this spec-change PR).
- **Defect** D23.32 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: self ·
  C23.10's Red today did not say the fake's 30-second give-up exits 1, nor that reading a missing
  halt file raises `FileNotFoundError`; the test checks `exists()` first (fixed in this
  spec-change PR).
- **Defect** D23.33 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: self ·
  C23.16's new `level_reason` half had no `broken:` line of its own; C23.12's `issue_code`
  window was `POLL_FAILS`'s 2 seconds, so a late read could mirror after the reset; and two
  citations were off (`once.py:508` takes the lock, `test_level_in_force.py` starts at 151)
  (fixed in this spec-change PR).
- **Defect** D23.34 — found: self · at: Track A diff · cause: spec · made: Day 23 · catchable: auditor ·
  every `new` criterion's `Test:` named a test file, not a test (`specs/README.md`, "Give every
  `new` criterion a `Test:` field with backticked test names"), and C23.18's named a `grep`, so
  `track-red.py` ("Track tests seen red") matched 0 tests and failed Track A's pre-push; three
  spec-auditor rechecks did not flag it. Each now names its test methods, chosen before the
  tests are written; C23.18's is a unittest that reads `plan.md` (fixed in a second spec-change
  PR, `day-23/spec-test-names`). The briefs of Tracks B, C1 and C2 use these names.
- **Defect** D23.35 — found: auditor · at: recheck · cause: spec · made: Day 23 · catchable: auditor ·
  the recheck of D23.34's fix: C23.6-C23.8's red, a `ModuleNotFoundError`, would read to
  `track-red.py` as a module that did not load if the test imported `driver.telegram` at its top;
  C23.11's red did not fit its `STOP`-issue test; C23.18's test could pick 0 rows and pass;
  the import's form was not named (`from driver import telegram` raises `ImportError`);
  Track A's `no output` line and its test were in no criterion (fixed in this spec-change PR).
- **Hand-off** H23.1 → the maintainer: `once.wait_limit` (`driver/once.py:905-919`) reads only
  the halt file during the usage limit's wait of up to 6 hours: neither a `STOP` issue nor a
  `/stop` stops it there; `halt` at the PC does.
- **Departure** — C23.12 (#391, D23.65): the spec has the test's fake claude reset `issue_code`
  once the halt file exists; the halt file is written before the report and the mirror, so the
  mirror could then succeed and the `(no mirror on #N: exit 1)` half would go unseen. The fake
  claude keeps `issue_code` at 1 until the kill.
- **Departure** — C23.14 (#392): its "run's issue" line is not compared with a later
  `run-steps.py status`, since `once.finish` closes the run's issue at the step's end
  (`driver/once.py:1144-1151`) and `status` then prints `run's issue: none`; the test asserts
  the answer's line is `run's issue: #<the run's issue>`. The lines compared (`level:`, `halt:`,
  `open parks:`) are `level: 1`, `halt: none` and `open parks: none` in that run: a weak
  comparison.
- **Departure** — the implementers' small ones, each in its PR's "Where to look": the `/status`
  answer ends with the mirror's note as `/stop`'s does, and a failed answer prints `telegram: no
  answer: <reason>` (#392); `mirror` turns an exception into `(no mirror on #N:
  <ExceptionName>)` and `stop_session` prints `halt: no answer in Telegram: <ExceptionName>`
  (#391); C23.16's refusals break is replayed on `test_status_trial.py`, since `break.py`
  refused `test_status.py`'s report, which unittest shortens to `[N chars]` (#392); on `on`
  runs the mirror is not the run's issue's last comment, as `finish` closes the issue again
  after the halt (#391, D23.69).
- **Known limit: branches no test fails without.** Track C1: `halted_answer`'s failed answer,
  `mirror`'s `timed out`, `report_closed`'s `no report on #N:` (D23.72). Track C2:
  `telegram: no answer: <reason>`, a `/status` whose mirror fails, `args.status_level` (every
  case's `driver.json` has no `level`), and a `/status` between steps or in a wait (only `/stop`
  is sent there). Track B: a failure after a successful request (the offset file not writable).
- **Known limit: no real Bot API, `gh` or Docker ran** in the tracks' tests: the fakes answer as
  Track 0's live checks and the documentation say (Assumed, above). The no-token test's first
  stderr line was written from memory; only the last line is read (#389).
- **Known limit: the upper-case spelling of the project** in C23.5 is tested on Windows only
  (#390); C23.9's literal call lists were recorded on Windows and C23.17 runs in process with
  `os.killpg` patched on POSIX: CI's Linux runs of #391 and #392 were their first there, and
  passed.
- **Hand-off** H23.2 → the maintainer: Day 07's recorded break whose `find` is `ends[-1].get`
  (`specs/breaks/day-07.json`) is not unique in `driver/status.py` on `main`, before Track C2
  and unchanged by it, so `break.py` cannot replay that entry as it stands (#392).
- H20.3 (a light area PR for `tooling/counts/driver-runs.py`'s pattern) is still owed.
- **The tracks' defects stayed in their PR bodies**, not the spec's Notes, as on Day 22; the
  close copies the 50 of them below (D23.36 to D23.85). Track C2's twelve (D23.74 to
  D23.85) carried only `found:` in #392; the close gave them `at:` (brief or diff, from the
  section they stood in), `cause: process`, `made: Day 23` and `catchable: review`, as Tracks A to
  C1 tagged theirs. D23.38's `catchable: script` is off the list; the close made it `review`
  (the list has no value for a script; the main session's read of the brief was next).
- **Defect** D23.36 — found: track-reviewer · at: Track A brief · cause: process · made: Day 23 · catchable: review ·
  the brief named no `uuid.uuid4` patch; the session's run would park and today's red read `1 !=
  2` (#389).
- **Defect** D23.37 — found: track-reviewer · at: Track A brief · cause: process · made: Day 23 · catchable: review ·
  the brief's `--expect "0 != 2"` fails on tuple asserts, and one match passes a whole module; the
  exit code asserted first and alone, seen red per method (#389).
- **Defect** D23.38 — found: track-reviewer · at: Track A brief · cause: process · made: Day 23 · catchable: review ·
  wrong lines in the brief (`test_box_session` :195-198 has no tuple; `test_reach_check` :138 not
  :135; `test_review_loop` :627) (#389).
- **Defect** D23.39 — found: track-reviewer · at: Track A brief · cause: process · made: Day 23 · catchable: review ·
  the brief said to copy a boxed `run-steps.py preflight` test that does not exist;
  `BoxPreflightTest.run_steps` named (#389).
- **Defect** D23.40 — found: track-reviewer · at: Track A brief · cause: process · made: Day 23 · catchable: review ·
  the brief expected `<secrets>` as the config's path; `hidden()` writes the literal `<secrets>`
  (#389).
- **Defect** D23.41 — found: track-reviewer · at: Track A brief · cause: process · made: Day 23 · catchable: review ·
  modelling the test by subclass would rerun `BoxSessionTest`'s 4 tests (#389).
- **Defect** D23.42 — found: track-reviewer · at: Track A brief · cause: process · made: Day 23 · catchable: review ·
  `BOUND_SECONDS=1` bounds every helper on `main`; the `until_kill` test seen red alone (#389).
- **Defect** D23.43 — found: track-reviewer · at: Track A brief · cause: process · made: Day 23 · catchable: review ·
  the module docstrings of `preflight.py` and `containers.py` list the named runs without gh
  (#389).
- **Defect** D23.44 — found: track-reviewer · at: Track A diff · cause: process · made: Day 23 · catchable: review ·
  the tests compared long tuples, which unittest cuts to `[N chars]` and `break.py` refuses to
  record; every check after the exit code is now a bool (#389).
- **Defect** D23.45 — found: track-reviewer · at: Track A diff · cause: spec · made: Day 23 · catchable: auditor ·
  the no-stderr branch (`no output`) had no test; `test_silent_failure_says_so` added, seen red on
  `main` (#389).
- **Defect** D23.46 — found: track-reviewer · at: Track B brief · cause: process · made: Day 23 · catchable: review ·
  C23.5's first sub-case was the project one, which parks today (exit 1, an untracked file), so
  the red would be `1 != 2`; the state-subfolder case goes first (#390).
- **Defect** D23.47 — found: track-reviewer · at: Track B brief · cause: process · made: Day 23 · catchable: review ·
  a file left in the copy's `driver/` makes later runs exit 2 ("the driver's repository has
  changes"); each sub-case has its own copy (#390).
- **Defect** D23.48 — found: track-reviewer · at: Track B brief · cause: process · made: Day 23 · catchable: review ·
  `<home>/driver` is resolved by the driver, and a Windows temp path may be spelt short
  (`HACKYO~1`); the expected line is built from the resolved copy (#390).
- **Defect** D23.49 — found: track-reviewer · at: Track B brief · cause: process · made: Day 23 · catchable: review ·
  `project/sub/../telegram.json` with no `sub` is no file on Linux, so the test would fail in CI
  only; the `..` goes through `scripts` (#390).
- **Defect** D23.50 — found: track-reviewer · at: Track B brief · cause: process · made: Day 23 · catchable: review ·
  `build` without `drift=drift_of(DASHED)` runs the START step, not the run that exits 0 with
  `OPENED` (#390).
- **Defect** D23.51 — found: track-reviewer · at: Track B brief · cause: process · made: Day 23 · catchable: review ·
  the secrets sub-case would call the real docker today or under a break; every run passes a
  `--docker` that does not exist (#390).
- **Defect** D23.52 — found: track-reviewer · at: Track B brief · cause: process · made: Day 23 · catchable: review ·
  `test_recovery_holds.py` walks every `driver/*.py` and was not among the related runs (#390).
- **Defect** D23.53 — found: track-reviewer · at: Track B brief · cause: process · made: Day 23 · catchable: review ·
  the late mode printed a server traceback, and a caught `HTTPError` left a ResourceWarning;
  `handle_error` silenced, the error closed (#390).
- **Defect** D23.54 — found: track-reviewer · at: Track B brief · cause: process · made: Day 23 · catchable: review ·
  `mock.patch.object(driver.telegram, ...)` as a decorator would load the module when the file
  loads and hide the red; a `with` in the body. The brief also named line 488 for line 487 (#390).
- **Defect** D23.55 — found: track-reviewer · at: Track B diff · cause: process · made: Day 23 · catchable: review ·
  C23.6 compared a long tuple, so a date-filter break's report was cut to `[N chars]`, which
  `break.py` refuses; commands and dates compared as short values (#390).
- **Defect** D23.56 — found: track-reviewer · at: Track B diff · cause: process · made: Day 23 · catchable: review ·
  no test reason held the token, so removing the token guard passed; an `api` with no scheme puts
  the token in urllib's error, now tested for `read` and `answer` (#390).
- **Defect** D23.57 — found: track-reviewer · at: Track B diff · cause: process · made: Day 23 · catchable: review ·
  two checks returned the same reason ("the answer is not ok") and the tests read only
  `bool(reason)`, so either check, the not-JSON one, or an except branch could go unseen; the
  result check has its own text and each reason is compared (#390).
- **Defect** D23.58 — found: track-reviewer · at: Track B diff · cause: process · made: Day 23 · catchable: review ·
  the relative-path check of `telegram` was seen by no test (a relative name of no file falls to
  "names no file"); the case now names an existing file by a relative path (#390).
- **Defect** D23.59 — found: track-reviewer · at: Track B diff · cause: process · made: Day 23 · catchable: review ·
  the `..` path stayed inside the project as written, so `realpath` was untested; it now leaves
  and comes back (#390).
- **Defect** D23.60 — found: track-reviewer · at: Track B diff · cause: process · made: Day 23 · catchable: review ·
  the fake's updates came in order and the last one was kept, so neither the sort nor "every
  update read is acknowledged" (spec, Track B) was pinned; out of order, plus a read of an unkept
  update only (#390).
- **Defect** D23.61 — found: track-reviewer · at: Track B diff · cause: process · made: Day 23 · catchable: review ·
  the 4096 boundary and the cut's first characters were unasserted, and `answer`'s refused case
  waited the full 10 s bound; now tested and patched (#390).
- **Defect** D23.62 — found: track-reviewer · at: Track C1 brief · cause: process · made: Day 23 · catchable: review ·
  the brief gated `test_stop_between_steps` on the fake claude's call log, written when a session
  starts, so the `/stop` would be read inside the session; gated on the evidence wait's `run list`
  after the first `pr view` instead (#391).
- **Defect** D23.63 — found: track-reviewer · at: Track C1 brief · cause: process · made: Day 23 · catchable: review ·
  the brief's merge-wait test kept the pull request OPEN, so on `main` the run never ends and the
  red is a 120 s `TimeoutExpired`, not `AssertionError`; the views are OPEN then MERGED, gated on
  the first `pr view` (#391).
- **Defect** D23.64 — found: track-reviewer · at: Track C1 brief · cause: process · made: Day 23 · catchable: review ·
  the brief put the one-halt test in an `on` run, whose fake gh cannot add a `STOP` issue between
  steps and whose `finish` closes the run's issue a second time; moved to the in-process `wait_pr`
  harness with absolute dates (#391).
- **Defect** D23.65 — found: track-reviewer · at: Track C1 brief · cause: process · made: Day 23 · catchable: review ·
  the brief, and the spec's C23.12 (lines 311-313), reset `issue_code` once the halt file exists,
  but the halt file is written before the report and the mirror, so the mirror could succeed; the
  fake claude keeps `issue_code` 1 until the kill (a departure from the spec's wording) (#391).
- **Defect** D23.66 — found: track-reviewer · at: Track C1 brief · cause: process · made: Day 23 · catchable: review ·
  the brief both kept and reshaped switch-log's `write_halt(... stop_number ...)` find; it moves
  under `if why is None:` unchanged (the find has no leading spaces) (#391).
- **Defect** D23.67 — found: track-reviewer · at: Track C1 brief · cause: process · made: Day 23 · catchable: review ·
  the brief's list of finds to keep missed Day 06's closed-run's-issue find, switch-log's `off`
  find and nine `run_session` finds, and its `grep -c` ignored leading spaces; replaced by a
  script counting all 207 recorded finds of both files (#391).
- **Defect** D23.68 — found: track-reviewer · at: Track C1 brief · cause: process · made: Day 23 · catchable: review ·
  the brief asked `test_telegram_off` for literal call lists from a session of several polls,
  which vary with timing; it normalises repeats and paths and names the boxed harness for the
  docker calls (#391).
- **Defect** D23.69 — found: track-reviewer · at: Track C1 brief · cause: process · made: Day 23 · catchable: review ·
  the brief expected one `issue comment` on the run's issue in C23.10, but the heartbeat and the
  report comment too; the mirror is the last comment after the `issue close` (#391).
- **Defect** D23.70 — found: track-reviewer · at: Track C1 brief · cause: process · made: Day 23 · catchable: review ·
  the brief let the fake's gate run under the server's lock (a deadlock for a gate that counts
  requests) and did not say a `fake.json` read mid-write is false; it also marks the exception
  note as the brief's own addition and gives the audit test its gate (the `pids` file) (#391).
- **Defect** D23.71 — found: track-reviewer · at: Track C1 diff · cause: process · made: Day 23 · catchable: review ·
  this description said C23.11's between-steps `/stop` is read at the evidence wait's
  `read_switches`; the evidence wait returns after its first read and the gate opens after it, so
  the read is the next step's `read_switches` (`driver/loop.py:650`); the test does test "between
  steps", the text was wrong (#391).
- **Defect** D23.72 — found: track-reviewer · at: Track C1 diff · cause: process · made: Day 23 · catchable: review ·
  three branches no test reaches (`halted_answer`'s failed answer, `mirror`'s `timed out`,
  `report_closed`'s failed report) were not named under "Where to look"; now named (#391).
- **Defect** D23.73 — found: track-reviewer · at: Track C1 diff · cause: process · made: Day 23 · catchable: review ·
  "the poll reads the bot after the heartbeat" could be read as the heartbeat comment, which comes
  after the issue read; now "after `stream.beat`" (#391).
- **Defect** D23.74 — found: track-reviewer · at: Track C2 brief · cause: process · made: Day 23 · catchable: review ·
  the brief's C23.14 `run-steps.py status` run named no `--gh`, so it would have called the real
  gh and printed `unknown`; it now passes the case's fake gh (#392).
- **Defect** D23.75 — found: track-reviewer · at: Track C2 brief · cause: process · made: Day 23 · catchable: review ·
  C23.17's `/stop` was handed out only once the `/status` was answered; on `main` that never
  happens, and the borrowed 5-minute session bound made its red a 5-minute end rather than an
  assertion (D12.33); the session is now bounded at 0.3 minutes (#392).
- **Defect** D23.76 — found: track-reviewer · at: Track C2 brief · cause: process · made: Day 23 · catchable: review ·
  the brief took C23.14's date from the fake server's `started()`, which reads the lock the run
  removes at its end; it now comes from the value kept when the gate first opens (#392).
- **Defect** D23.77 — found: track-reviewer · at: Track C2 brief · cause: process · made: Day 23 · catchable: review ·
  the brief expected exactly two `issue comment` calls on the run's issue, ignoring the
  heartbeat's and the close's comments, and comment bodies are logged in `bodies.jsonl`, not
  `calls.jsonl`; the test now counts the mirror body twice (#392).
- **Defect** D23.78 — found: track-reviewer · at: Track C2 brief · cause: process · made: Day 23 · catchable: review ·
  borrowing C1's `serve` left C23.17 one gate for two updates, and the borrowed methods without
  the attributes `OnCase` and C1's `setUp` give; the test classes now subclass `OnCase` with that
  `setUp`, and C23.17 builds its two gates directly (#392).
- **Defect** D23.79 — found: track-reviewer · at: Track C2 brief · cause: process · made: Day 23 · catchable: review ·
  the brief named C23.16's refusals break by part of its line, which replaced with `pass` is a
  syntax error, not a red; it now names the whole statement (#392).
- **Defect** D23.80 — found: track-reviewer · at: Track C2 diff · cause: process · made: Day 23 · catchable: review ·
  C23.17 handed out its `/stop` only after the `/status` was answered, under an 18-second session
  bound: on a loaded machine the bound could end the run first; the `/stop` now comes from the
  bot's third read and the bound is 5 minutes (#392).
- **Defect** D23.81 — found: track-reviewer · at: Track C2 diff · cause: process · made: Day 23 · catchable: review ·
  C23.14's and C23.15's 15-second wait started with the driver, covering its whole start-up; now
  30 s, and the fake claude's own limit 60 s (#392).
- **Defect** D23.82 — found: track-reviewer · at: Track C2 diff · cause: process · made: Day 23 · catchable: review ·
  C23.17 searched the state folder and the fake gh's and docker's folders, not the container's
  secrets file nor the mounted project its Plan line names; it now searches the whole case folder
  but the bot's file (#392).
- **Defect** D23.83 — found: track-reviewer · at: Track C2 diff · cause: process · made: Day 23 · catchable: review ·
  this description did not name two branches no test reaches (`args.status_level`,
  `read_switches`' new arguments); now under "Where to look" (#392).
- **Defect** D23.84 — found: track-reviewer · at: Track C2 diff · cause: process · made: Day 23 · catchable: review ·
  this description cited `finish`'s close at main's line numbers and said `/status` is answered
  "in every wait"; the usage limit's wait reads only the halt file (#392).
- **Defect** D23.85 — found: track-reviewer · at: Track C2 diff · cause: process · made: Day 23 · catchable: review ·
  the three breaks were recorded without their criterion in the name, unlike every other Day 23
  entry; recorded again as `C23.16 …` and `C23.17 …` (#392).
- **Defect** D23.86 — found: rehearsal · at: rehearsal · cause: process · made: Day 23 · catchable: auditor ·
  the close's first rehearsal failed six `new` criteria, C23.10, C23.11, C23.12, C23.14, C23.15
  and C23.18, as `a new criterion with no break the replay can run`: the spec gave `broken:`
  lines to its holds only, and Tracks C1 and C2 recorded breaks for their holds only (Tracks A
  and B broke their `new` criteria too). The close recorded one break for each with
  `break.py --record`, on the code of `5561683c`; each bit.
- **Defect** D23.87 — found: CI · at: close · cause: process · made: Day 23 · catchable: CI ·
  the close's C23.11 break (`read_switches` reads no `/stop`) reported `differs: 4, 6` on Windows
  and `differs: 4, 5, 6` on CI's Linux replay: once the break lets the second step start, the
  run's exit code depends on the platform. The local rehearsal skips the breaks replay (it needs
  Linux). Replaced with a break of the halt's exit code alone, `differs: 5` (#393).
