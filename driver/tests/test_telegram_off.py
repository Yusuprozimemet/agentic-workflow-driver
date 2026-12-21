"""No bot, no change (Day 23, C23.9): with no telegram key in driver.json, a boxed --once run whose
session lasts several polls and an `on` run of one step through its waits make the gh and docker
calls they made before the bot was read, the fake server of tests/fake_telegram.py gets no request,
and the state folder holds no telegram-offset. Both run in-process, with driver.telegram.read_each
pointed at the fake server whatever conf it is given: a read site that reads with no conf reaches
it. The call lists are normalised so that the number of polls does not change them."""

import importlib
import os
import re
import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_box_preflight as preflight
from driver.tests import test_box_session as box_session
from driver.tests.fake_docker import docker_calls
from driver.tests.fake_telegram import FakeTelegram, update
from driver.tests.test_github import read_calls
from driver.tests.test_on import OnCase
from driver.tests.test_review_loop import same

SHA = re.compile(r"\b[0-9a-f]{40}\b")
STAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
# driver/containers.py names a short-lived container driver-<kind>-<12 random hex digits>.
SUFFIX = re.compile(r"(driver-(?:gh|claude))-[0-9a-f]{12}\b")


def poll_call(call):
    # The calls a poll makes, as many times as there are polls: the issues' read and the heartbeat.
    return call[:2] in (["issue", "list"], ["issue", "comment"]) or call[:1] == ["api"]


def normal(calls, root):
    # Temp paths read <tmp>, and what differs between runs (a commit, a stamp, a container's random
    # suffix) its placeholder; consecutive repeats of one call are one; a poll's call is kept once,
    # where it was first seen.
    forms = sorted({str(root), os.path.realpath(root)}, key=len, reverse=True)
    forms += [form.replace("\\", "/") for form in forms]
    kept, seen = [], []
    for call in calls:
        masked = []
        for arg in call:
            for form in forms:
                arg = arg.replace(form, "<tmp>")
            arg = SHA.sub("<sha>", STAMP.sub("<stamp>", arg.replace("\\", "/")))
            masked.append(SUFFIX.sub(r"\1-<hex>", arg))
        if poll_call(masked):
            if masked in seen:
                continue
            seen.append(masked)
        if kept and kept[-1] == masked:
            continue
        kept.append(masked)
    return kept


class TelegramOffTest(OnCase, unittest.TestCase):
    # The runner and the case builder are borrowed, not inherited: a subclass would run every test of
    # their classes again.
    run_steps = preflight.BoxPreflightTest.run_steps
    box = box_session.BoxSessionTest.box
    hidden = box_session.BoxSessionTest.hidden

    def unread(self, command):
        # The run with a fake server holding a /stop that no driver.json names, and
        # driver.telegram.read_each pointed at it; returns (requests, offset file, gh calls, docker
        # calls).
        telegram = importlib.import_module("driver.telegram")
        fake = FakeTelegram([update(10, 42, "/stop", {"after_started": 1})], state=str(self.state))
        fake.start()
        self.addCleanup(fake.stop)
        conf = {"token": "123:secret", "chat_id": 42, "api": fake.api}
        real = telegram.read_each

        def pointed(state, _conf, since, timeout=0, unless=None):
            return real(state, conf, since, timeout, unless)

        with (
            mock.patch.object(telegram, "read_each", pointed),
            mock.patch("uuid.uuid4", return_value=uuid.UUID(box_session.U)),
            mock.patch.object(os, "killpg", create=True),
        ):
            self.run_steps(command)
        gh = read_calls(self.folder / "gh") if (self.folder / "gh" / "calls.jsonl").exists() else []
        with fake.lock:
            requests = len(fake.requests)
        return (
            requests,
            (self.state / "telegram-offset").exists(),
            normal(gh, self.root),
            normal(docker_calls(self.folder / "docker"), self.root),
        )

    def once_case(self):
        # A boxed --once whose session the bound ends after several polls: 3 s, so that a loaded
        # machine still polls twice and the heartbeat's edit is made.
        U = box_session.U
        self.box(
            "off_once",
            run=[{"tail": ["--session-id", U], "until_kill": f"driver-{U}", "code": 137}],
        )
        self.flags = [*self.flags, "--session-minutes", "0.05", "--poll", "0.05"]
        return self.unread("--once")

    def on_case(self):
        # An `on` run of one step, through the checks', the merge's and the evidence's waits.
        self.build("off_on", steps=1)
        self.secrets = self.folder / "secrets.env"
        return self.unread("on")

    def test_once_reads_no_bot(self):
        same(self, self.once_case(), (0, False, ONCE_GH, ONCE_DOCKER))

    def test_on_reads_no_bot(self):
        same(self, self.on_case(), (0, False, ON_GH, []))


# Recorded from a run of these cases on main at 096ae89b, before the bot was read anywhere.
ONCE_GH = [
    [
        "issue",
        "list",
        "--state",
        "open",
        "--author",
        "@me",
        "--limit",
        "100",
        "--json",
        "number,title,labels",
    ],
    [
        "run",
        "list",
        "--workflow",
        "evidence.yml",
        "--commit",
        "<sha>",
        "--limit",
        "1",
        "--json",
        "status,conclusion",
    ],
    ["issue", "create", "--title", "Driver run <stamp>", "--body-file", "-"],
    ["issue", "comment", "1", "--body-file", "-"],
    ["api", "--method", "PATCH", "repos/{owner}/{repo}/issues/comments/1", "--input", "-"],
    [
        "label",
        "create",
        "parked",
        "--color",
        "D93F0B",
        "--description",
        "The driver parked; close to let it go on",
        "--force",
    ],
    [
        "issue",
        "create",
        "--title",
        "park: the session ran past 0.05 minutes (session `00000000-0000-4000-8000-000000000010`)",
        "--label",
        "parked",
        "--body-file",
        "-",
    ],
    ["issue", "close", "1"],
]
ONCE_DOCKER = [
    ["version", "--format", "{{.Server.Version}}"],
    ["image", "inspect", "img:1"],
    [
        "run",
        "--rm",
        "--name",
        "driver-gh-<hex>",
        "--env-file",
        "<tmp>/off_once/secrets.env",
        "img:1",
        "gh",
        "api",
        "user",
    ],
    ["run", "--rm", "--name", "driver-claude-<hex>", "img:1", "claude", "--version"],
    ["run", "--rm", "--name", "driver-claude-<hex>", "img:1", "claude", "--help"],
    [
        "run",
        "--rm",
        "--name",
        "driver-probe-00000000-0000-4000-8000-000000000010",
        "--env-file",
        "<tmp>/off_once/secrets.env",
        "-e",
        "CLAUDE_CONFIG_DIR=/claude",
        "-w",
        "/work",
        "--mount",
        "type=bind,source=<tmp>/off_once/project,target=/work",
        "--mount",
        "type=bind,source=<tmp>/driver-copy/driver/hooks,target=/driver/hooks,readonly",
        "--mount",
        "type=bind,source=<tmp>/driver-copy/driver/rules,target=/driver/rules,readonly",
        "--mount",
        "type=bind,source=<tmp>/off_once/state,target=/state,readonly",
        "--mount",
        "type=bind,source=<tmp>/off_once/state/refusals,target=/state/refusals",
        "--mount",
        "type=bind,source=<tmp>/off_once/state/claude,target=/claude",
        "img:1",
        "python",
        "/driver/hooks/probe.py",
        "/driver/hooks",
        "/driver/rules",
        "/state",
        "/work",
        "/state/refusals",
        "/claude",
    ],
    ["run", "--rm", "--name", "driver-claude-<hex>", "img:1", "claude", "--version"],
    [
        "run",
        "-i",
        "--rm",
        "--name",
        "driver-00000000-0000-4000-8000-000000000010",
        "--env-file",
        "<tmp>/off_once/secrets.env",
        "-e",
        "CLAUDE_CONFIG_DIR=/claude",
        "-w",
        "/work",
        "--mount",
        "type=bind,source=<tmp>/off_once/project,target=/work",
        "--mount",
        "type=bind,source=<tmp>/driver-copy/driver/hooks,target=/driver/hooks,readonly",
        "--mount",
        "type=bind,source=<tmp>/driver-copy/driver/rules,target=/driver/rules,readonly",
        "--mount",
        "type=bind,source=<tmp>/off_once/state,target=/state,readonly",
        "--mount",
        "type=bind,source=<tmp>/off_once/state/refusals,target=/state/refusals",
        "--mount",
        "type=bind,source=<tmp>/off_once/state/claude,target=/claude",
        "img:1",
        "claude",
        "-p",
        "--model",
        "opus",
        "--output-format",
        "stream-json",
        "--verbose",
        "--max-budget-usd",
        "5",
        "--permission-mode",
        "auto",
        "--strict-mcp-config",
        "--settings",
        "/state/container-settings.json",
        "--append-system-prompt-file",
        "/driver/rules/session.md",
        "--session-id",
        "00000000-0000-4000-8000-000000000010",
    ],
    ["kill", "driver-00000000-0000-4000-8000-000000000010"],
]
ON_GH = [
    [
        "issue",
        "list",
        "--state",
        "open",
        "--author",
        "@me",
        "--limit",
        "100",
        "--json",
        "number,title,labels",
    ],
    [
        "run",
        "list",
        "--workflow",
        "evidence.yml",
        "--commit",
        "<sha>",
        "--limit",
        "1",
        "--json",
        "status,conclusion",
    ],
    ["issue", "create", "--title", "Driver run <stamp>", "--body-file", "-"],
    ["issue", "comment", "1", "--body-file", "-"],
    [
        "pr",
        "list",
        "--state",
        "open",
        "--author",
        "@me",
        "--limit",
        "100",
        "--json",
        "number,headRefName,url",
    ],
    ["pr", "checks", "5", "--required", "--json", "name,bucket,link"],
    ["pr", "view", "5", "--json", "state,mergeCommit,files,body,headRefOid"],
    [
        "run",
        "list",
        "--workflow",
        "evidence.yml",
        "--commit",
        "<sha>",
        "--limit",
        "1",
        "--json",
        "status,conclusion",
    ],
    ["issue", "close", "1"],
]
