"""run-steps.py listen: the maintainer's bot read at the PC while no driver runs, so that an /on from
the phone starts `on`. One reader at a time: while the driver's lock names a live driver the
listener reads nothing, and a read the lock overtook keeps nothing and leaves the offset, so the
updates are the driver's. Every update read is acknowledged before any is acted on, so a driver the
listener starts never reads the same ones (D24.5). A command sent before the listener started is
dropped unanswered. A press has no date and is acted on (D24.13), except a press of `close and on`
in the listener's first answered read, asked with no long poll: that read is what waited from before
the start, and the press is dropped unanswered, unless the driver's lock was seen live before it. An
/on or a press of `close and on` in a later read than a start is answered `a run is starting` until
the started `on` has ended or its lock has been seen live. `on` is started detached, its output
appended to <state>/on.log: a session of its own on POSIX, a process group of its own with no
console on Windows, without DETACHED_PROCESS, which gives each git and gh child a console of its own
(D24.24).
Two listeners cannot both run: each takes <state>/listen.lock as the driver takes its lock."""

import contextlib
import os
import shutil
import subprocess
import sys
import time

from driver import boxgit, hostgit, lock, notify, once, status, switchlog, telegram

# CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW, as literals: subprocess has no CREATE_NO_WINDOW on
# POSIX.
WINDOWS_FLAGS = 0x200 | 0x8000000
LOCK = "listen.lock"
# getUpdates' longest poll, in seconds.
LONGEST = 25
# Read at each start, so that a test can take either branch on any OS.
WINDOWS = os.name == "nt"
STAMP = "%Y-%m-%dT%H:%M:%SZ"
OTHER = "this driver takes /status, /stop, /note, /merge and /on"
NO_RUN = "no run is going"
HALTED = "halted: clear at the PC first"
STARTING = "a run is starting"


def run(args, home, turns=None) -> int:
    # turns bounds the loop, each read or sleep one turn; None listens until Ctrl+C.
    config, lines = once.load_config(args.config)
    if lines:
        return once.refuse(lines)
    if "telegram" not in config:
        return once.refuse(["cannot listen: driver.json names no telegram file"])
    project = args.project if args.project is not None else config["project"]
    conf, line = once.bot(config, project, args.state, home)
    if line:
        return once.refuse([line])
    if lock.take(args.state, name=LOCK):
        # The lock's own line names `clear`, which removes only the driver's lock.
        held = lock.read(args.state, name=LOCK)
        if held is not None and lock.lives(*held):
            return once.refuse([f"cannot listen: a listener is already running (pid {held[0]})"])
        if held is not None:
            # A dead listener's lock is taken over, unless a takeover's guard was left behind.
            where = lock.guard(args.state, name=LOCK)
            return once.refuse([f"cannot listen: {where} exists; remove it by hand"])
        where = lock.path(args.state, name=LOCK)
        return once.refuse([f"cannot listen: {where} cannot be read; remove it by hand"])
    try:
        # Boxed as `on` is: /status reads the checkout, and its git then runs in the session's image.
        if "container_image" in config:
            box = boxgit.held(
                shutil.which(args.docker) or args.docker,
                config["container_image"],
                config["container_secrets"],
                project,
                home,
                state=args.state,
            )
        else:
            box = contextlib.nullcontext()
        with box:
            return listen(args, home, project, config, conf, turns)
    except KeyboardInterrupt:
        return 0
    finally:
        lock.release(args.state, name=LOCK)


def driving(state):
    held = lock.read(state)
    return held is not None and lock.lives(*held)


def unqueued(items):
    # The queue's items without its `on` presses: each waited from before the listener started, so
    # it starts nothing and closes nothing; the read acknowledged it, and it is not answered.
    return [(kind, item) for kind, item in items if not (kind == "button" and item[0] == "on")]


def listen(args, home, project, config, conf, turns):
    since = int(time.time())
    stamp = time.strftime(STAMP, time.gmtime(since))
    print(f"listen: reading the bot from {stamp}; Ctrl+C stops", flush=True)
    turn = 0
    # The `on` this listener started last and has not seen over: [pid, started] or [].
    last = []
    # Whether the next answered read is the queue: what waited at Telegram from before this start.
    # Not once a driver was seen, whose run may end at a park the maintainer then presses.
    queued = True
    while turns is None or turn < turns:
        turn += 1
        if driving(args.state):
            # The started run has the lock: the updates are the driver's from here.
            queued = False
            last.clear()
            time.sleep(args.poll)
            continue
        # read_each keeps update order, so that a press after a /stop sees the halt. Its since is
        # None: an old command is dropped here, by its date. getUpdates' timeout is an integer; the
        # queue is read with none, so that a press made while the listener waits is not in it.
        timeout = 0 if queued else int(min(args.poll, LONGEST))
        items, reason = telegram.read_each(
            args.state,
            conf,
            None,
            timeout=timeout,
            unless=lambda: driving(args.state),
        )
        if reason:
            print(f"listen: {reason}", flush=True)
            time.sleep(args.poll)
            continue
        if queued:
            # A failed read above leaves the next one the queue.
            items = unqueued(items)
            queued = False
        elif not items and timeout == 0:
            # A --poll under 1 s is no long poll: Telegram answers at once, so wait here instead.
            time.sleep(args.poll)
        act(args, home, project, config, conf, since, items, last)
    return 0


def act(args, home, project, config, conf, since, items, last):
    # Each item answered as it comes, and one switch-log line for each acted on; nothing raises out.
    starting = False
    for kind, item in items:
        try:
            pieces = None
            if kind == "button":
                action, number, query_id = item
                command = f"{action}:{number}"
                # Always "close": press_answer's "on" says a run is going, and here none is.
                text = once.press_answer(args, project, "close", number)
                if action == "on" and text == f"closed #{number}":
                    if halted(args.state):
                        text += "; " + HALTED
                    elif starting or going(last):
                        text += "; " + STARTING
                    else:
                        started = start(args, home, int(time.time()), last)
                        starting = started.startswith("on: started")
                        text += "; " + started
                refused = telegram.pressed(conf, query_id, text)
                if refused:
                    print(f"telegram: no press answer: {refused}", flush=True)
            else:
                command, date, rest = item
                if date < since:
                    continue
                if command == "/on":
                    if halted(args.state):
                        text = HALTED
                    elif starting or going(last):
                        text = STARTING
                    else:
                        text = start(args, home, date, last)
                        starting = text.startswith("on: started")
                elif command == "/stop":
                    once.write_halt(args.state, "Telegram /stop")
                    text = "halted: nothing starts until clear at the PC"
                elif command == "/status":
                    level = config.get("level", 1)
                    lines = status.report_lines(project, args.gh, args.state, level=level)[0]
                    # The header and the last steps; /status all sends every line, cut at line ends.
                    if rest == "all":
                        text = "\n".join(lines)
                        pieces = telegram.parts(text)
                    else:
                        text = "\n".join(status.short(lines))
                elif command in ("/quiet", "/watch"):
                    # No run's issue to mirror on: the switch log's line is the record.
                    state = args.state
                    text = notify.quiet(state) if command == "/quiet" else notify.watch(state)
                elif command in ("/note", "/merge"):
                    # A /note's text is not kept anywhere: no run's issue takes it.
                    text = NO_RUN
                else:
                    text = OTHER
            if pieces is None:
                failed = telegram.answer(conf, text)
            else:
                reasons = [telegram.answer(conf, piece) for piece in pieces]
                failed = next((reason for reason in reasons if reason is not None), None)
            switchlog.append(args.state, "telegram", command=command, outcome=text.split("\n")[0])
        except Exception as exc:  # noqa: BLE001 - an answer that fails never stops the listener
            failed = type(exc).__name__
        if failed:
            print(f"telegram: no answer: {failed}", flush=True)


def halted(state):
    return os.path.exists(os.path.join(state, "halt"))


def going(last):
    # Whether the `on` started last still runs; forgotten once it has ended.
    if not last:
        return False
    if WINDOWS:
        alive = lock.lives(*last)
    else:
        # A child that ended and was not waited for is a zombie, which still answers kill -0, so
        # lock.lives would read it as alive: its own status says. One already waited for raises.
        try:
            alive = os.waitpid(last[0], os.WNOHANG)[0] == 0
        except OSError:
            alive = False
    if not alive:
        last.clear()
    return alive


def start(args, home, date, last):
    # `on` with the listener's own options and the /on's date; the answer, or why it did not start.
    argv = [sys.executable, os.path.join(home, "run-steps.py"), "on"]
    if args.project is not None:
        argv += ["--project", str(args.project)]
    for flag, value in (
        ("--config", args.config),
        ("--state", args.state),
        ("--gh", args.gh),
        ("--docker", args.docker),
        ("--claude", args.claude),
        ("--model", args.model),
        ("--poll", args.poll),
        ("--wait-minutes", args.wait_minutes),
        ("--session-minutes", args.session_minutes),
        ("--limit-hours", args.limit_hours),
    ):
        argv += [flag, str(value)]
    argv += ["--telegram-on", str(date)]
    log = os.path.join(args.state, "on.log")
    try:
        pid = start_on(argv, log)
    except OSError as exc:
        return f"on: not started: {type(exc).__name__}"
    # The listener's own clock, as lock.lives compares it with the process's start.
    last[:] = [pid, lock.now().strftime(lock.STAMP)]
    return f"on: started (pid {pid}); its output in {log}"


def start_on(argv, log):
    # The program detached from the listener, so that Ctrl+C or a closed window leaves it running.
    # The log's first line names no value of argv, so no path or token is written there.
    with open(log, "ab") as f:
        f.write(f"started {time.strftime(STAMP, time.gmtime())}: on, from Telegram\n".encode())
        f.flush()
        # The listener runs inside main()'s hostgit.held(): `on` gets the environment main() was
        # started with, not the settings that turn the project's hooks off (C20.3).
        if WINDOWS:
            detached = {"creationflags": WINDOWS_FLAGS}
        else:
            detached = {"start_new_session": True}
        proc = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=f,
            stderr=f,
            env=hostgit.session_env(),
            **detached,
        )
    return proc.pid
