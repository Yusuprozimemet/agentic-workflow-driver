"""The maintainer's own bot, read and answered through the Telegram Bot API. The bot's file, named by
driver.json's telegram, holds its token and the chat id the driver takes commands from, and may name
another api base URL (the tests' fake server). load() checks the file, where() refuses one a session's
container could read, read() takes the chat's commands since the run started, read_all() takes its
commands with their text and its presses of a button, read_each() takes both in the order they came,
answer() sends one message, ask() sends one with the two buttons for a parked issue, pressed()
answers a press. Every request is bounded and no function raises: a failure comes back as a reason.
The token is in each request URL's path, so no line or reason this module returns holds it. Plain
stdlib."""

import http.client
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

BOUND_SECONDS = 10
# Telegram's longest message, in characters.
LIMIT = 4096
API = "https://api.telegram.org"
# The file in the state folder that holds the next update_id to ask for.
OFFSET = "telegram-offset"


def is_id(value):
    # bool is an int in Python, but true is no chat id.
    return isinstance(value, int) and not isinstance(value, bool)


def load(path):
    # (conf, None), or (None, the line that refuses): the first problem only, as the file is one key.
    try:
        with open(path, "rb") as f:
            data = json.loads(f.read())
    except (OSError, ValueError):
        data = None
    if not isinstance(data, dict):
        return None, f"cannot start: {path} is not a JSON object"
    if "token" not in data:
        return None, f"cannot start: {path} has no token"
    token = data["token"]
    if not isinstance(token, str) or token == "":
        return None, f"cannot start: {path}'s token must be a non-empty string"
    if "chat_id" not in data:
        return None, f"cannot start: {path} has no chat_id"
    if not is_id(data["chat_id"]):
        return None, f"cannot start: {path}'s chat_id must be an integer"
    api = data.get("api", API)
    if not isinstance(api, str) or api == "":
        return None, f"cannot start: {path}'s api must be a URL"
    return {"token": token, "chat_id": data["chat_id"], "api": api.rstrip("/")}, None


def real(path):
    return os.path.normcase(os.path.realpath(path))


def under(path, folder):
    try:
        return os.path.commonpath([path, folder]) == folder
    except ValueError:
        # Two Windows drives have no common path: the file is not under the folder.
        return False


def where(path, secrets, folders):
    # A line when the bot's file is one a session's container could read, else None. Both sides are
    # resolved and case-folded, so a `..` or another spelling of the same folder is caught; the line
    # names the path and the folder as they were given.
    file = real(path)
    if secrets is not None and file == real(secrets):
        return f"cannot start: {path} is the secrets file"
    for folder in folders:
        if under(file, real(folder)):
            return f"cannot start: {path} is inside {folder}, which a session's container mounts"
    return None


def hidden(reason, conf):
    # A last guard: an error's text may quote the URL, and the token is in its path.
    return reason.replace(conf["token"], "<token>")


def request(conf, method, query=None, body=None, bound=None):
    # (answer, None) or (None, reason): one bounded request, its body read inside the same try.
    # BOUND_SECONDS is read at the call, so a test that patches it bounds every request.
    bound = BOUND_SECONDS if bound is None else bound
    url = f"{conf['api']}/bot{conf['token']}/{method}"
    if query:
        url += "?" + urllib.parse.urlencode(query)
    headers = {"Content-Type": "application/json"} if body is not None else {}
    try:
        call = urllib.request.Request(url, data=body, headers=headers)
        with urllib.request.urlopen(call, timeout=bound) as response:
            raw = response.read()
    except urllib.error.HTTPError as error:
        error.close()
        return None, hidden(f"telegram: HTTP {error.code}", conf)
    except urllib.error.URLError as error:
        return None, hidden(f"telegram: {error.reason}", conf)
    except (OSError, http.client.HTTPException, ValueError) as error:
        return None, hidden(f"telegram: {error}", conf)
    try:
        answer = json.loads(raw)
    except ValueError:
        return None, "telegram: the answer is not JSON"
    if not isinstance(answer, dict) or answer.get("ok") is not True:
        return None, "telegram: the answer is not ok"
    return answer, None


def read_offset(state):
    try:
        with open(os.path.join(state, OFFSET), "rb") as f:
            return int(f.read().decode("ascii").strip())
    except (OSError, ValueError):
        return None


def command(update, conf, since):
    # (command, date, rest) for a message of this chat from since on, with text; else None. rest is
    # the text after the command's word, stripped; since None keeps a message of any date.
    message = update.get("message")
    if not isinstance(message, dict):
        return None
    chat = message.get("chat")
    date = message.get("date")
    text = message.get("text")
    if not isinstance(chat, dict) or chat.get("id") != conf["chat_id"]:
        return None
    if not is_id(date) or (since is not None and date < since):
        return None
    if not isinstance(text, str) or not text.split():
        return None
    parts = text.split(None, 1)
    rest = parts[1].strip() if len(parts) > 1 else ""
    # "/stop@AgenticDriver_bot" is the same command, sent to the bot by name in a group.
    return parts[0].split("@", 1)[0], date, rest


# A button's data, as ask() builds it: the action and the parked issue's number.
BUTTON = re.compile(r"(close|on):([1-9][0-9]*)")


def button(update, conf):
    # (action, number, query_id) for a press in this chat by this chat's own person; else None.
    # A press carries no date (Track 0), so none is filtered by one.
    query = update.get("callback_query")
    if not isinstance(query, dict):
        return None
    person = query.get("from")
    message = query.get("message")
    chat = message.get("chat") if isinstance(message, dict) else None
    if not isinstance(person, dict) or person.get("id") != conf["chat_id"]:
        return None
    # Written the other way round from command()'s chat check, which C24.6's break finds by its text.
    if not isinstance(chat, dict) or conf["chat_id"] != chat.get("id"):
        return None
    query_id = query.get("id")
    data = query.get("data")
    if not isinstance(query_id, str) or query_id == "" or not isinstance(data, str):
        return None
    found = BUTTON.fullmatch(data)
    if found is None:
        return None
    return found.group(1), int(found.group(2)), query_id


def read_each(state, conf, since, timeout=0, unless=None):
    # (items, reason), each item ("command", (word, date, rest)) or ("button", (action, number,
    # query_id)) in update_id order, so that a caller can drop what follows a /stop, a press
    # included. timeout is getUpdates' long poll, so the request's bound is it plus BOUND_SECONDS.
    # unless is read once the answer has come: when true, nothing is kept and the offset is left as
    # it was. Otherwise every update read is acknowledged, kept or not, before the caller acts on
    # any, so none is read twice.
    query = {"timeout": timeout}
    offset = read_offset(state)
    if offset is not None:
        query["offset"] = offset
    try:
        answer, reason = request(conf, "getUpdates", query, bound=timeout + BOUND_SECONDS)
        if reason:
            return [], reason
        updates = answer.get("result")
        if not isinstance(updates, list):
            return [], "telegram: the answer holds no list of updates"
        updates = [u for u in updates if isinstance(u, dict) and is_id(u.get("update_id"))]
        if unless is not None and unless():
            return [], None
        items = []
        for update in sorted(updates, key=lambda u: u["update_id"]):
            found = command(update, conf, since)
            if found is not None:
                items.append(("command", found))
                continue
            press = button(update, conf)
            if press is not None:
                items.append(("button", press))
        if updates:
            last = max(u["update_id"] for u in updates)
            with open(os.path.join(state, OFFSET), "wb") as f:
                f.write(str(last + 1).encode("ascii"))
        return items, None
    except Exception as error:  # noqa: BLE001 - a read never raises into the driver's poll
        return [], hidden(f"telegram: {error}", conf)


def read_all(state, conf, since, timeout=0, unless=None):
    # (commands, buttons, reason). timeout is getUpdates' long poll, so the request's bound is it
    # plus BOUND_SECONDS. unless is read once the answer has come: when true, nothing is kept and
    # the offset is left as it was. Otherwise every update read is acknowledged, kept or not, before
    # the caller acts on any, so none is read twice.
    items, reason = read_each(state, conf, since, timeout, unless)
    commands = [x for k, x in items if k == "command"]
    buttons = [x for k, x in items if k == "button"]
    return commands, buttons, reason


def read(state, conf, since):
    # (commands, reason), the commands as (word, date). A press it reads is acknowledged and
    # dropped. Without a run start nothing is asked: a command from before the run is never kept.
    if since is None:
        return [], "telegram: no run start to read commands from"
    commands, _, reason = read_all(state, conf, since)
    return [(word, date) for word, date, _ in commands], reason


def _send(conf, method, payload):
    # None, or the reason the request failed.
    body = json.dumps(payload).encode("utf-8")
    try:
        _, reason = request(conf, method, body=body)
    except Exception as error:  # noqa: BLE001 - a failed send is a reason, never a raise
        reason = hidden(f"telegram: {error}", conf)
    return reason


def cut(text):
    # The text within Telegram's limit, its last character an ellipsis when it was cut.
    if len(text) > LIMIT:
        text = text[: LIMIT - 1] + "…"
    return text


def parts(text):
    # The text as messages within Telegram's limit, cut only at line ends: joined by newlines, the
    # pieces are the text. A single line longer than the limit, which no report holds, is cut into
    # pieces of LIMIT characters, each a piece of its own.
    pieces = []
    piece = None
    for line in text.split("\n"):
        if len(line) > LIMIT:
            if piece is not None:
                pieces.append(piece)
            pieces += [line[k : k + LIMIT] for k in range(0, len(line), LIMIT)]
            piece = None
        elif piece is None:
            piece = line
        elif len(piece) + 1 + len(line) <= LIMIT:
            piece += "\n" + line
        else:
            pieces.append(piece)
            piece = line
    if piece is not None:
        pieces.append(piece)
    return pieces


def answer(conf, text):
    # None, or the reason the message was not sent.
    return _send(conf, "sendMessage", {"chat_id": conf["chat_id"], "text": cut(text)})


def ask(conf, text, number):
    # None, or the reason: a message with the two buttons for the parked issue number.
    text = cut(text)
    keyboard = [
        [
            {"text": "close", "callback_data": f"close:{number}"},
            {"text": "close and on", "callback_data": f"on:{number}"},
        ]
    ]
    payload = {
        "chat_id": conf["chat_id"],
        "text": text,
        "reply_markup": {"inline_keyboard": keyboard},
    }
    return _send(conf, "sendMessage", payload)


def pressed(conf, query_id, text):
    # None, or the reason. It only stops the phone's spinner: a press answered 60 s after it was
    # made is refused (D24.23), so a caller also sends the answer as a message and only prints this.
    return _send(conf, "answerCallbackQuery", {"callback_query_id": query_id, "text": text})
