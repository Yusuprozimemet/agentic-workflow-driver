"""S-clean-review (#374, R1): in the container, the reviewer runs on a clone of the project's origin at
the reviewed commit, in a folder of its own, <state>/reviews/<session>, with an empty Claude Code
folder, a hooks' log of its own, no project settings and, when driver.json names one, a secrets file
of its own. Nothing the step session left in the checkout, in .git or in the shared folders reaches
it. On the PC the review is as before. The cases are ReviewBoxTest's, with a real head under
refs/pull/12/head in the remote, as tests/test_review_head.py makes it."""

import contextlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import config, once, review, runlog
from driver.tests import test_box_session as box_session
from driver.tests import test_review_loop
from driver.tests.fake_docker import docker_box_runs
from driver.tests.test_dry_run import git
from driver.tests.test_merge_wait import view
from driver.tests.test_review_loop import HEAD, NONE_ONLY, R, ReviewCase, rewrite, same, value_of

STEP_SECRETS_LINE = (
    "review: #12 holds the step's token: driver.json has no container_review_secrets"
)
NO_CLONE = "park: no clean clone for the review of #12"
HALTED = "halt: the halt file was set before the review of #12"
SAME_FILE = (
    "cannot start: driver.json's container_review_secrets must not be the step's container_secrets"
)
TOKEN = {"tail": ["img:1", "gh", "api", "user"]}


def mounts(run):
    # Each --mount's target and its source, the tmpfs's source read "tmpfs"; separators made /.
    found = {}
    for at, arg in enumerate(run[:-1]):
        if arg == "--mount":
            keys = dict(part.split("=", 1) for part in run[at + 1].split(",") if "=" in part)
            source = "tmpfs" if keys.get("type") == "tmpfs" else keys.get("source", "")
            found[keys.get("target", "")] = source.replace("\\", "/")
    return found


def read(folder, *args):
    # git's output in folder, stripped; None when git fails, so a check fails and does not raise.
    done = subprocess.run(["git", *args], cwd=folder, capture_output=True, check=False)
    if done.returncode != 0:
        return None
    return done.stdout.decode("utf-8", errors="replace").strip()


def uuids():
    # The step's uuid first, then the reviewer's for every later call.
    yield uuid.UUID(box_session.U)
    while True:
        yield uuid.UUID(R)


# Imported by its module, so unittest does not collect ReviewBoxTest here a second time.
class CleanReviewTest(ReviewCase, unittest.TestCase):
    box = test_review_loop.ReviewBoxTest.box
    hidden = test_review_loop.ReviewBoxTest.hidden
    plain = test_review_loop.ReviewBoxTest.plain
    named = test_review_loop.ReviewBoxTest.named
    names = test_review_loop.ReviewBoxTest.names
    run_steps = test_review_loop.ReviewBoxTest.run_steps

    def clean(self, name, key=True, token=None):
        # One boxed case: a step, a reviewer that answers REVIEW: none, a head only
        # the remote has under refs/pull/12/head, and, with key, the reviewer's own secrets file.
        step = {
            "tail": ["--session-id", box_session.U],
            "stdout": box_session.result(box_session.U),
        }
        answer = json.dumps(
            {"type": "result", "is_error": False, "result": NONE_ONLY, "session_id": R}
        )
        runs = [step, {"tail": ["--session-id", R], "stdout": answer}]
        if token is not None:
            runs.insert(0, {**TOKEN, "answers": token})
        self.box(name, run=runs, steps=1)
        remote = self.folder / "remote.git"
        self.head = git(
            remote, "commit-tree", "main^{tree}", "-p", "main", "-m", "x"
        ).stdout.strip()
        git(remote, "update-ref", "refs/pull/12/head", self.head)
        self.reviewed(views=[view("OPEN", head=self.head), view("MERGED", head=self.head)])
        self.review_secrets = self.folder / "review.env"
        if key:
            self.review_secrets.write_bytes(b"GH_TOKEN=r\n")
            path = self.folder / "driver.json"
            data = json.loads(path.read_bytes())
            data["container_review_secrets"] = str(self.review_secrets)
            path.write_bytes(json.dumps(data).encode("utf-8"))
        self.own = self.state / "reviews" / R

    def held(self, text):
        # plain(), then the reviewer's uuid and its secrets file in placeholders.
        for form in sorted(
            {str(self.review_secrets), os.path.realpath(self.review_secrets)}, key=len, reverse=True
        ):
            text = text.replace(form, "<review>")
        return self.plain(text).replace(R, "<uuid>")

    def on_boxed(self, spy=None):
        # `on` in-process with the step's uuid then the reviewer's; spy, when given, wraps
        # once.run_session. Returns (code, out, err) and the reviewer's docker run, held.
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch("uuid.uuid4", side_effect=uuids().__next__))
            if spy is not None:
                stack.enter_context(mock.patch("driver.once.run_session", side_effect=spy))
            code, out, err = self.run_steps("on")
        runs = self.named(f"driver-{R}")
        run = [self.held(arg) for arg in runs[0]] if runs else []
        return (code, self.held(out), self.held(err)), run

    def clone_runs(self):
        # The boxed git runs whose /work is the reviewer's clone, held.
        runs = [[self.held(arg) for arg in run] for run in docker_box_runs(self.folder / "docker")]
        return [run for run in runs if "/reviews/" in mounts(run).get("/work", "")]

    def plant(self, files):
        # The step's answer in the fake docker writes files, as the step session would.
        path = self.folder / "docker" / "fake.json"
        spec = json.loads(path.read_bytes())
        for run in spec["run"]:
            if run["tail"] == ["--session-id", box_session.U]:
                run["files"] = files
        path.write_bytes(json.dumps(spec).encode("utf-8"))

    def test_the_review_reads_a_clean_clone(self):
        # The step session leaves an untracked file and a hook in the project's checkout.
        self.clean("clean-clone")
        project = self.folder / "project"
        self.plant(
            {
                str(project / "planted.txt"): "x",
                str(project / ".git" / "hooks" / "post-checkout"): "#!/bin/sh\nexit 0\n",
            }
        )
        seen = []
        real = once.run_session

        def spy(argv, *a, **k):
            if "--agent" in argv:
                work = self.own / "work"
                there = work.is_dir()
                seen.append(
                    (
                        there and read(work, "rev-parse", "HEAD") == self.head,
                        there and read(work, "status", "--porcelain", "--untracked-files=all"),
                        there and not (work / "planted.txt").exists(),
                        there and not (work / ".git" / "hooks" / "post-checkout").exists(),
                    )
                )
            return real(argv, *a, **k)

        (code, _, _), run = self.on_boxed(spy)
        source = mounts(run).get("/work")
        self.assertEqual(
            "<state>/reviews/<uuid>/work", source, msg=f"/work is mounted from {source}"
        )
        projects = sorted(target for target, s in mounts(run).items() if s == "<project>")
        same(
            self,
            (
                code,
                projects,
                seen,
                (self.own / "work").exists(),
                (project / "planted.txt").exists(),
            ),
            (0, [], [(True, "", True, True)], False, True),
        )

    def test_the_review_shares_no_folder(self):
        self.clean("no-share")
        (self.state / "claude").mkdir(parents=True, exist_ok=True)
        (self.state / "claude" / "left.json").write_bytes(b"{}")
        seen = []
        real = once.run_session

        def spy(argv, *a, **k):
            if "--agent" in argv:
                claude = self.own / "claude"
                seen.append(sorted(os.listdir(claude)) if claude.is_dir() else None)
            return real(argv, *a, **k)

        (code, _, _), run = self.on_boxed(spy)
        found = mounts(run)
        refusals, claude = found.get("/state/refusals"), found.get("/claude")
        self.assertEqual(
            ("<state>/reviews/<uuid>/refusals", "<state>/reviews/<uuid>/claude"),
            (refusals, claude),
            msg=f"/state/refusals and /claude are mounted from {refusals} and {claude}",
        )
        same(self, (code, found.get("/state/claude"), seen), (0, "tmpfs", [[]]))

    def test_the_review_loads_no_project_settings(self):
        self.clean("no-settings")
        (code, _, _), run = self.on_boxed()
        flag = value_of(run, "--setting-sources")
        self.assertEqual("user", flag, msg=f"--setting-sources is {flag}")
        same(self, (code, run[-6:-4]), (0, ["--agents", "/state/agents.json"]))

    def test_the_review_has_its_own_secrets(self):
        self.clean("own-secrets")
        (code, out, _), run = self.on_boxed()
        given = value_of(run, "--env-file")
        self.assertEqual("<review>", given, msg=f"the reviewer's --env-file is {given}")
        files = sorted({value_of(run, "--env-file") for run in self.clone_runs()})
        same(
            self,
            (code, files, STEP_SECRETS_LINE in out.splitlines()),
            (0, ["<review>"], False),
        )
        # Without the key the step's file is used, and `on` says so.
        self.clean("step-secrets", key=False)
        (code, out, _), run = self.on_boxed()
        files = sorted({value_of(run, "--env-file") for run in self.clone_runs()})
        same(
            self,
            (code, value_of(run, "--env-file"), files, STEP_SECRETS_LINE in out.splitlines()),
            (0, "<secrets>", ["<secrets>"], True),
        )

    def test_the_secrets_key_is_checked(self):
        root = os.path.abspath(os.sep)
        step, other = os.path.join(root, "x", "step.env"), os.path.join(root, "x", "review.env")
        base = {"project": ".", "human_only": [], "budget_usd": 1, "steps_per_night": 1}
        boxed = {**base, "container_image": "img:1", "container_secrets": step}
        cases = [
            {**base, "container_review_secrets": other},
            {**boxed, "container_review_secrets": "review.env"},
            {**boxed, "container_review_secrets": step},
            {**boxed, "container_review_secrets": os.path.join(root, "x", "y", "..", "step.env")},
            {**boxed, "container_review_secrets": other},
        ]
        found = [
            [line for line in config.problems("driver.json", case) if "review_secrets" in line]
            for case in cases
        ]
        counts = [len(lines) for lines in found]
        self.assertEqual(
            [1, 1, 1, 1, 0], counts, msg=f"lines about container_review_secrets: {counts}"
        )
        same(
            self,
            found,
            [
                ["cannot start: driver.json has container_review_secrets but no container_image"],
                ["cannot start: driver.json's container_review_secrets must be an absolute path"],
                [SAME_FILE],
                [SAME_FILE],
                [],
            ],
        )

    def test_a_start_tries_the_reviews_token(self):
        # A file that does not exist, then a token GitHub refuses: the second `gh api user` is the
        # reviewer's, after the step's.
        self.clean("review-file-missing")
        self.review_secrets.unlink()
        (code, _, err), _ = self.on_boxed()
        missing = [line for line in err.splitlines() if "<review>" in line]
        self.assertEqual(
            ["cannot start: the secrets file `<review>` does not exist"],
            missing,
            msg="no line names the review's secrets file",
        )
        refused = {"stderr": "gh: Bad credentials (HTTP 401)\n", "code": 1}
        self.clean("review-token-refused", token=[{}, refused])
        (code_refused, _, err), _ = self.on_boxed()
        tail = [line for line in err.splitlines() if line.endswith("(HTTP 401)")]
        # With the review off, nobody uses the file and nothing asks for it.
        self.clean("review-off")
        self.review_secrets.unlink()
        rewrite(self.folder / "driver.json", review=False)
        (_, _, err), _ = self.on_boxed()
        same(
            self,
            (code, code_refused, "<review>" in err, tail),
            (
                2,
                2,
                False,
                [
                    "cannot start: GitHub refuses the token in <review>: gh: Bad credentials (HTTP 401)"
                ],
            ),
        )

    def test_no_clone_parks(self):
        self.clean("no-clone")
        remote = self.folder / "remote.git"
        real = review.run

        def gone(*a, **k):
            # The origin's folder is renamed once the step is done, just before the review.
            remote.rename(self.folder / "remote-gone.git")
            return real(*a, **k)

        with mock.patch("driver.review.run", side_effect=gone):
            (code, out, _), run = self.on_boxed()
        self.assertEqual(0, len(run), msg="the reviewer runs")
        same(
            self,
            (code, NO_CLONE in out.splitlines(), self.pr_bodies(), (self.own / "work").exists()),
            (1, True, [], False),
        )

    def test_a_halt_during_the_clone_starts_no_review(self):
        self.clean("halt-in-clone")
        real = getattr(review, "cloned", None)

        def halted(*a, **k):
            (self.state / "halt").write_bytes(b"")
            return real(*a, **k) if real else None

        with mock.patch.object(review, "cloned", side_effect=halted, create=True):
            (code, out, _), run = self.on_boxed()
        self.assertEqual(0, len(run), msg="the reviewer runs")
        same(
            self,
            (code, HALTED in out.splitlines(), self.pr_bodies(), (self.own / "work").exists()),
            (1, True, [], False),
        )

    def test_a_head_found_nowhere_is_told(self):
        # HEAD is no commit anywhere: the clone stays on its default branch, and the prompt says so.
        self.clean("no-head")
        self.reviewed(views=[view("OPEN", head=HEAD), view("MERGED", head=HEAD)])
        told = []
        real = once.run_session

        def spy(argv, prompt, *a, **k):
            if "--agent" in argv:
                told.append("The commit is not in this checkout" in prompt)
            return real(argv, prompt, *a, **k)

        (code, _, _), _ = self.on_boxed(spy)
        same(self, (code, told), (0, [True]))

    def test_a_link_a_reviewer_left_is_not_followed(self):
        # A linked log, a linked refusals folder and a log that is a folder; the links are told to
        # os.path.islink, as Windows makes none without a right.
        with tempfile.TemporaryDirectory(prefix="a[b]") as state:
            logs = []
            for name in ("folder-link", "log-link", "plain"):
                own = Path(state) / "reviews" / name / "refusals"
                own.mkdir(parents=True)
                line = {"at": "2026-12-25T10:00:00", "tool": "Bash", "input": "{}", "session": name}
                (own / "hooks.jsonl").write_bytes(json.dumps(line).encode("utf-8") + b"\n")
                logs.append(own)
            (Path(state) / "reviews" / "no-file" / "refusals" / "hooks.jsonl").mkdir(parents=True)
            records = [{"event": "start", "session": log.parent.name} for log in logs]
            links = {str(logs[0]), str(logs[1] / "hooks.jsonl")}
            with mock.patch("os.path.islink", side_effect=lambda path: str(path) in links):
                late = runlog.late_refusals(state, records)
        self.assertEqual(["plain"], [item.get("session") for item in late])

    def test_a_stopped_reviews_refusals_are_counted(self):
        step = box_session.U
        refusal = {"at": "2026-12-25T10:00:00", "tool": "Bash", "input": "{}"}
        with tempfile.TemporaryDirectory() as state:
            shared = Path(state) / "refusals"
            own = Path(state) / "reviews" / R / "refusals"
            shared.mkdir(parents=True)
            own.mkdir(parents=True)
            (shared / "hooks.jsonl").write_bytes(
                json.dumps({**refusal, "session": step}).encode("utf-8") + b"\n"
            )
            (own / "hooks.jsonl").write_bytes(
                json.dumps({**refusal, "session": R}).encode("utf-8") + b"\n"
            )
            records = [
                {"event": "start", "session": step},
                {"event": "start", "session": R},
            ]
            late = runlog.late_refusals(state, records)
        sessions = sorted(
            item.get("session", "").replace(step, "<step>").replace(R, "<uuid>") for item in late
        )
        self.assertEqual(
            ["<step>", "<uuid>"], sessions, msg=f"refusals counted of: {', '.join(sessions)}"
        )

    def test_a_review_on_the_pc_is_unchanged(self):
        self.review("pc", [{"text": NONE_ONLY}])
        code, _, _ = self.on()
        reviewers = [call for call in self.sessions() if "--agent" in call["args"]]
        project = os.path.realpath(self.folder / "project")
        same(
            self,
            (
                code,
                len(reviewers),
                [call["cwd"] == project for call in reviewers],
                ["--setting-sources" in call["args"] for call in reviewers],
                (self.state / "reviews").exists(),
            ),
            (0, 1, [True], [False], False),
        )


if __name__ == "__main__":
    unittest.main()
