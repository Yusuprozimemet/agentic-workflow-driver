"""A fake Telegram Bot API for the bot's tests: an http.server on 127.0.0.1 in a daemon thread. It
serves getUpdates from the updates it was given, honouring offset, and answers sendMessage; it
records every request's method, path, query and JSON body. A mode makes every request fail one way:
a refused port, an HTTP status, a body that is not JSON, "ok": false, or an answer after `late`
seconds. An update's date may be {"after_started": n}, read at the request as the lock's started
in <state>/lock plus n seconds, so a subprocess run's commands can fall after its own start. An
update whose update_id is in `gates` is served only at a request where its gate, called then, returns
true, so that a test can hand a command out from a moment of the run on. press() builds a button's
press as Telegram sends it: a callback_query with no date and no top-level message. A method named
in `fail` is answered "ok": false, as Telegram refuses a press answered too late."""

import http.server
import json
import os
import socket
import threading
import time
import urllib.parse


def update(update_id, chat_id, text, date):
    return {
        "update_id": update_id,
        "message": {"chat": {"id": chat_id}, "date": date, "text": text},
    }


def press(update_id, chat_id, data, from_id=None):
    return {
        "update_id": update_id,
        "callback_query": {
            "id": f"q{update_id}",
            "chat_instance": "1",
            "from": {"id": chat_id if from_id is None else from_id},
            "message": {"message_id": 1, "chat": {"id": chat_id}},
            "data": data,
        },
    }


def free_port():
    # A port nothing listens on: bound, read, then closed, so a connection to it is refused.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # In the late mode the client has gone before the answer is written.
        pass


class FakeTelegram:
    def __init__(self, updates=(), mode=None, state=None, late=2.0, gates=None, fail=()):
        self.updates = list(updates)
        self.fail = set(fail)
        self.gates = dict(gates or {})
        self.mode = mode
        self.state = state
        self.late = late
        self.requests = []
        self.lock = threading.Lock()
        self.server = None
        self.thread = None
        self.api = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()

    def start(self):
        if self.mode == "refused":
            self.api = f"http://127.0.0.1:{free_port()}"
            return self
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                fake.handle(self, "GET")

            def do_POST(self):
                fake.handle(self, "POST")

        self.server = Server(("127.0.0.1", 0), Handler)
        self.api = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self

    def stop(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def started(self):
        # The lock's started, as Unix seconds; imported here so the fake loads without the driver.
        from driver import lock

        with open(os.path.join(self.state, "lock"), "rb") as f:
            started = json.loads(f.read().decode("utf-8"))["started"]
        return int(lock.stamp_time(started).timestamp())

    def dated(self, item):
        date = item["message"]["date"] if "message" in item else None
        if not isinstance(date, dict):
            return item
        message = {**item["message"], "date": self.started() + date["after_started"]}
        return {**item, "message": message}

    def open(self, item):
        # Called outside self.lock, as a gate may count the requests under it; a gate that raises
        # (a fake.json read mid-write) is closed at this request.
        gate = self.gates.get(item["update_id"])
        if gate is None:
            return True
        try:
            return bool(gate())
        except Exception:  # noqa: BLE001 - a gate's failure is a closed gate, not a failed request
            return False

    def handle(self, handler, method):
        parts = urllib.parse.urlsplit(handler.path)
        name = parts.path.rsplit("/", 1)[-1]
        query = {k: v[0] for k, v in urllib.parse.parse_qs(parts.query).items()}
        length = int(handler.headers.get("Content-Length") or 0)
        raw = handler.rfile.read(length) if length else b""
        body = json.loads(raw.decode("utf-8")) if raw else None
        with self.lock:
            self.requests.append((method, name, query, body))
        if self.mode == "late":
            time.sleep(self.late)
        if name in self.fail:
            description = (
                "Bad Request: query is too old and response timeout expired or query ID is invalid"
            )
            answer = {"ok": False, "description": description}
            return self.send(handler, 200, json.dumps(answer).encode("utf-8"))
        if isinstance(self.mode, tuple) and self.mode[0] == "status":
            code = self.mode[1]
            answer = {"ok": False, "error_code": code, "description": "Unauthorized"}
            return self.send(handler, code, json.dumps(answer).encode("utf-8"))
        if self.mode == "not_json":
            return self.send(handler, 200, b"not json")
        if self.mode == "not_ok":
            answer = {"ok": False, "description": "Bad Request"}
            return self.send(handler, 200, json.dumps(answer).encode("utf-8"))
        if name == "getUpdates":
            offset = int(query["offset"]) if "offset" in query else None
            result = [
                self.dated(item)
                for item in self.updates
                if (offset is None or item["update_id"] >= offset) and self.open(item)
            ]
            answer = {"ok": True, "result": result}
        else:
            answer = {"ok": True, "result": {"message_id": 1}}
        return self.send(handler, 200, json.dumps(answer).encode("utf-8"))

    def send(self, handler, code, body):
        handler.send_response(code)
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)
