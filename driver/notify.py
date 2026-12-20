"""The driver's short messages to the maintainer's phone: a step's start, its pull request, a fix, the
wait for a merge, the merge, a STOP issue's halt and a Day done. A message is sent beside the run-log
write it tells of and nothing is decided from it: it returns None whatever happened. After 20 minutes
with no message, `still running` quotes the last one. <state>/quiet, written by /quiet and removed by
/watch, mutes all but the halt."""

import contextlib
import os
import time

from driver import telegram

# The seconds with no message after which `still running` is sent, and again after each.
STILL_SECONDS = 1200
QUIET = "quiet: no progress messages until /watch; parks and halts still come"
WATCH = "watch: progress messages are on"


def _send(args, text):
    # Sends text to the maintainer's phone and prints told: or the reason. True only when it was
    # sent: muted, with no bot or failed, it is False; nothing raises out.
    try:
        conf = getattr(args, "telegram", None)
        if conf is None or os.path.exists(os.path.join(args.state, "quiet")):
            return False
        reason = telegram.answer(conf, text)
        if reason:
            print(f"telegram: no message: {telegram.hidden(reason, conf)}", flush=True)
            return False
        print(f"told: {text.splitlines()[0]}", flush=True)
        return True
    except Exception as exc:  # noqa: BLE001 - a message that fails stops nothing
        print(f"telegram: no message: {type(exc).__name__}", flush=True)
        return False


def tell(args, text):
    # Returns None whatever happens, so nothing can be decided from it. A text sent restarts the
    # count of `still`; one muted or failed does not.
    if _send(args, text):
        # An args that refuses the count stops nothing.
        with contextlib.suppress(Exception):
            args.told_last = (text.splitlines()[0], time.time())


def still(args, now=None):
    # Called at each poll: after STILL_SECONDS with no text sent, and after each `still running`,
    # sends one quoting the last text sent and the minutes since it. Before any text, nothing. The
    # count is set whether the send worked or not, so a failing server is tried once each period.
    # It goes through _send, not tell, so the text quoted next is still the last real one.
    try:
        now = time.time() if now is None else now
        if getattr(args, "telegram", None) is None or not hasattr(args, "told_last"):
            return
        if os.path.exists(os.path.join(args.state, "quiet")):
            return
        line, at = args.told_last
        last = max(at, getattr(args, "still_last", at))
        if now - last >= STILL_SECONDS:
            args.still_last = now
            _send(args, f'still running: {int((now - at) // 60)}m since "{line}"')
    except Exception as exc:  # noqa: BLE001 - a message that fails stops nothing
        print(f"telegram: no message: {type(exc).__name__}", flush=True)


def quiet(state):
    # /quiet's answer, from the driver or the listener; a second /quiet leaves the file as it is.
    # An OSError goes to the caller, which answers with it.
    with open(os.path.join(state, "quiet"), "wb"):
        pass
    return QUIET


def watch(state):
    # /watch's answer; with no file there is nothing to remove.
    path = os.path.join(state, "quiet")
    if os.path.exists(path):
        os.remove(path)
    return WATCH


def halted(args, number):
    # A STOP issue's halt, sent with or without <state>/quiet: it needs `clear` at the PC.
    try:
        conf = getattr(args, "telegram", None)
        if conf is None:
            return
        reason = telegram.answer(conf, f"halted: STOP issue #{number}")
        if reason:
            print(f"telegram: no message: {telegram.hidden(reason, conf)}", flush=True)
    except Exception as exc:  # noqa: BLE001 - the halt goes on whatever the message raised
        print(f"telegram: no message: {type(exc).__name__}", flush=True)
