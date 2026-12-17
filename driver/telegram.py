"""The maintainer's own bot, read and answered through the Telegram Bot API. The bot's file, named by
driver.json's telegram, holds its token and the chat id the driver takes commands from, and may name
another api base URL (the tests' fake server). load() checks the file, where() refuses one a session's
container could read, read() takes the chat's commands since the run started, answer() sends one
message. Every request is bounded and no function raises: a failure comes back as a reason. The
token is in each request URL's path, so no line or reason this module returns holds it. Plain stdlib."""

import http.client
import json
import os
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


def request(conf, method, query=None, body=None):
    # (answer, None) or (None, reason): one bounded request, its body read inside the same try.
    url = f"{conf['api']}/bot{conf['token']}/{method}"
    if query:
        url += "?" + urllib.parse.urlencode(query)
    headers = {"Content-Type": "application/json"} if body is not None else {}
    try:
        call = urllib.request.Request(url, data=body, headers=headers)
        with urllib.request.urlopen(call, timeout=BOUND_SECONDS) as response:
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
    # (command, date) for a message of this chat from since on, with text; else None.
    message = update.get("message")
    if not isinstance(message, dict):
        return None
    chat = message.get("chat")
    date = message.get("date")
    text = message.get("text")
    if not isinstance(chat, dict) or chat.get("id") != conf["chat_id"]:
        return None
    if not is_id(date) or date < since or not isinstance(text, str) or not text.split():
        return None
    # "/stop@AgenticDriver_bot" is the same command, sent to the bot by name in a group.
    return text.split()[0].split("@", 1)[0], date


def read(state, conf, since):
    # (commands, reason). Every update read is acknowledged, kept or not, so none is read twice.
    query = {"timeout": 0}
    offset = read_offset(state)
    if offset is not None:
        query["offset"] = offset
    try:
        answer, reason = request(conf, "getUpdates", query)
        if reason:
            return [], reason
        updates = answer.get("result")
        if not isinstance(updates, list):
            return [], "telegram: the answer holds no list of updates"
        updates = [u for u in updates if isinstance(u, dict) and is_id(u.get("update_id"))]
        kept = []
        for update in sorted(updates, key=lambda u: u["update_id"]):
            found = command(update, conf, since)
            if found is not None:
                kept.append(found)
        if updates:
            last = max(u["update_id"] for u in updates)
            with open(os.path.join(state, OFFSET), "wb") as f:
                f.write(str(last + 1).encode("ascii"))
        return kept, None
    except Exception as error:  # noqa: BLE001 - a read never raises into the driver's poll
        return [], hidden(f"telegram: {error}", conf)


def answer(conf, text):
    # None, or the reason the message was not sent.
    if len(text) > LIMIT:
        text = text[: LIMIT - 1] + "…"
    body = json.dumps({"chat_id": conf["chat_id"], "text": text}).encode("utf-8")
    try:
        _, reason = request(conf, "sendMessage", body=body)
    except Exception as error:  # noqa: BLE001 - a failed answer is a reason, never a raise
        reason = hidden(f"telegram: {error}", conf)
    return reason
