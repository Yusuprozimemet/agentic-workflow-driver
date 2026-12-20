"""The driver's short messages to the maintainer's phone: a step's start, its pull request, a fix, the
wait for a merge, the merge, a STOP issue's halt and a Day done. A message is sent beside the run-log
write it tells of and nothing is decided from it: it returns None whatever happened, and
<state>/quiet mutes all but the halt."""

import os

from driver import telegram


def tell(args, text):
    # Sends text to the maintainer's phone; prints told: or the reason; returns None whatever
    # happens, so nothing can be decided from it.
    try:
        conf = getattr(args, "telegram", None)
        if conf is None or os.path.exists(os.path.join(args.state, "quiet")):
            return
        reason = telegram.answer(conf, text)
        if reason:
            print(f"telegram: no message: {telegram.hidden(reason, conf)}", flush=True)
        else:
            print(f"told: {text.splitlines()[0]}", flush=True)
    except Exception as exc:  # noqa: BLE001 - a message that fails stops nothing
        print(f"telegram: no message: {type(exc).__name__}", flush=True)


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
