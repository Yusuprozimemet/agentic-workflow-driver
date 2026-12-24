"""tooling/guards/auditor-guard.py blocks an auditor's writing commands and finds what got past it. The
command tests read command text; the stop tests change a scratch repository between the auditor's
first command and its stop; the settings tests check that .claude/settings.json wires both hooks,
that the guard acts for every auditor the repository has, and that it lets the main session and other agents by,
and run the settings' commands through the shell with and without CLAUDE_PROJECT_DIR.

    python tooling/tests/guards/test_auditor_guard.py
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
HERE = os.path.join(ROOT, "tooling", "guards")
SCRIPT = os.path.join(HERE, "auditor-guard.py")
AGENTS = os.path.join(ROOT, ".claude", "agents")
SETTINGS = os.path.join(ROOT, ".claude", "settings.json")
_spec = importlib.util.spec_from_file_location("auditor_guard", SCRIPT)
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

WRITES = [
    "git checkout main", 'git -C "/tmp/a replay" switch -c x', "cd /tmp/replay && git stash",
    'bash -c "git reset --hard HEAD~1"', "git branch new-branch", "git branch -D old", "git tag v1",
    "git config user.name x", "git fetch origin", "git commit -m x", "env FOO=1 git push",
    "echo hi\ngit restore README.md", "gh pr comment 45 --body hi", "gh pr merge 45",
    "gh pr checkout 3", "gh issue create -t x", "gh api -X POST repos/o/r/issues",
    "gh api repos/o/r/issues -f title=t", "gh api --method=PATCH repos/o/r",
    "timeout 60 gh pr comment 4 --body x", "timeout -s KILL 60 git commit -m x",
    "timeout --kill-after=5 60 git commit", "nice -n 10 git commit", "nice git commit", "setsid git commit",
    "stdbuf -oL git commit", "winpty git commit", "xargs -n 1 git commit", "xargs -I {} gh pr comment {}",
    "env -u X git commit", "sudo -u x git commit", "sudo timeout 5 git commit",
    "gh api repos/o/r/issues -fbody=x", "gh api repos/o/r/issues -Fbody=@x",
    "gh api repos/o/r/issues \\\n  -f title=t", "gh api repos/o/r/issues --jq '\n.x' -f title=t",
    'bash -lc "git checkout main"', 'bash -ec "git commit"', 'pwsh -command "git commit"',
    'powershell -NoProfile -C "git commit"', "xargs --max-args 1 git commit", "sudo --user x git commit",
    "stdbuf --output L git commit", "time -o f git commit", "exec -a x git commit",
    "powershell -Command git commit", 'bash -cx "git commit"', 'bash -c -x "git commit"',
    'cmd /c "git commit"', "# in C:\\x\\\ngit commit -m x",
    "gh api repos/o/r/issues \\\n  --jq '\n.x' -f title=t", "# in C:\\x\\\ngit commit\ncat <<E\nit's\nE",
    "# don't\ngit commit\n# won't",  # blocked before the whole command was read, and still
]
READS = [
    "git log --oneline -5", "git -C /tmp/x show HEAD:plan.md", "git status --short",
    "git diff --stat main...HEAD", "git branch -a", "git branch --show-current", "git tag -l",
    "git stash list", "git worktree list", "git remote -v", "git config --get user.name",
    "git clone -q . /tmp/replay", "gh pr list --state merged --limit 400", "gh pr view 45",
    "gh auth status", "gh api repos/o/r/branches/main/protection",
    "gh api -X GET repos/o/r/pulls -f state=all", 'grep -rn "git checkout" .claude',
    "python -m unittest discover -s tests -t .", "python dashboard/build/spec-drift.py --out /tmp/d.json",
    "timeout 60 gh pr view 4", "timeout 60 git log -1", "xargs -n 1 git show", "nice -n 10 python x.py",
    'bash -lc "git log -1"', "gh api repos/o/r/pulls \\\n  --jq .title", "timeout 60 grep commit git",
    "git log -1 # main (git checkout is refused)", "# step 1; git commit is not run\ngit log -1",
]


class CommandTest(unittest.TestCase):
    def test_blocks_a_command_that_writes(self):
        for command in WRITES:
            with self.subTest(command=command):
                self.assertIsNotNone(guard.blocked(command))

    def test_lets_a_read_through(self):
        for command in READS:
            with self.subTest(command=command):
                self.assertIsNone(guard.blocked(command))

    def test_the_hook_exits_2_with_the_reason(self):
        def hook(command):
            data = {"hook_event_name": "PreToolUse", "agent_id": "t", "agent_type": "spec-auditor",
                    "tool_name": "Bash", "tool_input": {"command": command}}
            env = dict(os.environ, CLAUDE_PROJECT_DIR=self.repo, TMP=self.repo, TEMP=self.repo,
                       TMPDIR=self.repo)  # the snapshot lands in the scratch directory
            return subprocess.run([sys.executable, SCRIPT, "pre"], input=json.dumps(data),
                                  capture_output=True, text=True, env=env)
        self.repo = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.repo, True)
        blocked = hook("git checkout main")
        self.assertEqual((blocked.returncode, "git checkout" in blocked.stderr), (2, True))
        self.assertEqual(hook("git log -1").returncode, 0)


def _git(repo, *args):
    subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)


class StopTest(unittest.TestCase):
    def setUp(self):
        self.repo, self.store = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.repo, True)
        self.addCleanup(shutil.rmtree, self.store, True)
        _git(self.repo, "init", "-q", "-b", "main")
        with open(os.path.join(self.repo, "a.txt"), "wb") as f:
            f.write(b"a\n")
        _git(self.repo, "add", "a.txt")
        _git(self.repo, "commit", "-q", "-m", "a")

    def audit(self, change, stop_hook_active=False):
        data = {"agent_id": "t", "agent_type": "plan-auditor", "tool_input": {"command": "git log"}}
        self.assertEqual(guard.run("pre", data, self.repo, self.store), (0, ""))
        change()
        return guard.run("stop", dict(data, stop_hook_active=stop_hook_active), self.repo, self.store)

    def write(self, name, text=b"x\n"):
        with open(os.path.join(self.repo, name), "wb") as f:
            f.write(text)

    def test_a_change_sends_the_auditor_back(self):
        cases = {
            "branch": lambda: _git(self.repo, "checkout", "-q", "-b", "other"),
            "status": lambda: self.write("a.txt"),
            "refs": lambda: _git(self.repo, "branch", "kept"),
            "stash": lambda: (self.write("a.txt"), _git(self.repo, "stash", "-q")),
            "HEAD": lambda: _git(self.repo, "commit", "-q", "--allow-empty", "-m", "b"),
        }
        for key, change in cases.items():
            with self.subTest(changed=key):
                self.setUp()
                code, message = self.audit(change)
                self.assertEqual(code, 2)
                self.assertIn(f"\n{key}: ", message)

    def test_a_scratch_file_left_behind_is_a_change(self):
        code, message = self.audit(lambda: self.write("scratch_test.py"))
        self.assertEqual((code, "?? scratch_test.py" in message), (2, True))

    def test_the_second_stop_ends_and_tells_the_main_session(self):
        self.audit(lambda: self.write("a.txt"))
        code, message = guard.run("stop", {"agent_id": "t", "agent_type": "plan-auditor",
                                           "stop_hook_active": True}, self.repo, self.store)
        self.assertEqual(code, 0)
        self.assertIn("a.txt", json.loads(message)["systemMessage"])
        self.assertEqual(os.listdir(self.store), [])

    def test_a_file_already_modified_and_rewritten_is_a_change(self):
        cases = (("a.txt", "a.txt"), ("new/b.txt", "new/b.txt"), ("\u0141.txt", "\u0141.txt"))
        for name, shown in cases:
            with self.subTest(file=shown):
                self.setUp()  # the first stop leaves its snapshot in the store
                os.makedirs(os.path.dirname(os.path.join(self.repo, name)), exist_ok=True)
                self.write(name, b"before\n")
                code, message = self.audit(lambda: self.write(name, b"during\n"))
                contents = [line for line in message.split("\n") if line.startswith("contents: ")]
                self.assertEqual(
                    (code, len(contents), shown in "".join(contents)),
                    (2, 1, True),
                    "(code, contents lines, file named)",
                )

    def test_a_file_already_modified_and_left_alone_is_not(self):
        self.write("a.txt")
        self.assertEqual(self.audit(lambda: None), (0, ""))

    def test_a_renamed_file_is_read_once_under_its_new_name(self):
        _git(self.repo, "mv", "a.txt", "c.txt")
        self.assertEqual([line.split(" ")[0] for line in guard._contents(self.repo)], ["c.txt"])

    def test_a_deleted_file_is_absent(self):
        os.remove(os.path.join(self.repo, "a.txt"))
        self.assertEqual(guard._contents(self.repo), ["a.txt (absent)"])

    def test_a_file_that_cannot_be_opened_does_not_end_the_hook(self):
        self.write("a.txt")
        with mock.patch.object(guard, "open", side_effect=PermissionError, create=True):
            self.assertEqual(guard._contents(self.repo), ["a.txt (unreadable)"])

    def test_the_auditor_is_told_to_leave_what_it_did_not_change(self):
        code, message = self.audit(lambda: self.write("a.txt"))
        self.assertEqual(
            (code, "leave what you did not" in message), (2, True), "(code, told to leave)"
        )

    def test_an_untouched_repository_stops_clean(self):
        self.assertEqual(self.audit(lambda: None), (0, ""))
        self.assertEqual(os.listdir(self.store), [])

    def test_no_command_run_no_snapshot_stops_clean(self):
        data = {"agent_id": "t", "agent_type": "plan-auditor"}
        self.assertEqual(guard.run("stop", data, self.repo, self.store), (0, ""))


class SettingsTest(unittest.TestCase):
    def test_the_settings_wire_both_hooks(self):
        with open(SETTINGS, encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]
        def commands(event, matcher=None):
            return [h["command"] for entry in hooks.get(event, []) if entry.get("matcher") == matcher
                    for h in entry["hooks"]]
        self.assertRegex(" ".join(commands("PreToolUse", "Bash")), r'auditor-guard\.py.*" pre$')
        self.assertRegex(" ".join(commands("SubagentStop")), r'auditor-guard\.py.*" stop$')

    def hook(self, event, data, project_dir):
        """Run the settings' command for one event through the shell, from a scratch directory."""
        with open(SETTINGS, encoding="utf-8") as f:
            command = json.load(f)["hooks"][event][0]["hooks"][0]["command"]
        scratch = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, scratch, True)
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        env.update(TMP=scratch, TEMP=scratch, TMPDIR=scratch,  # nor the refusal in the real log
                   GUARD_REFUSAL_LOG=os.path.join(scratch, "refusals.jsonl"))
        if project_dir is not None:
            env["CLAUDE_PROJECT_DIR"] = project_dir
        command = command.replace("python ", f'"{sys.executable}" ', 1)
        return subprocess.run(command, shell=True, cwd=scratch, env=env, input=json.dumps(data),
                              capture_output=True, text=True)

    def test_the_hooks_pass_outside_claude_code(self):
        # VS Code Copilot reads these settings, ignores the matcher, and sets no CLAUDE_PROJECT_DIR
        data = {"toolName": "run_in_terminal", "toolArgs": {"command": "git status"}}
        for event in ("PreToolUse", "SubagentStop"):
            with self.subTest(event=event):
                self.assertEqual(self.hook(event, data, None).returncode, 0)

    def test_the_hooks_still_block_an_auditor_in_claude_code(self):
        data = {"agent_type": "spec-auditor", "tool_input": {"command": "git checkout main"}}
        done = self.hook("PreToolUse", data, ROOT)
        self.assertEqual(done.returncode, 2)
        self.assertIn("auditor-guard: blocked", done.stderr)
        empty = tempfile.mkdtemp()  # a project without the guard still fails closed
        self.addCleanup(shutil.rmtree, empty, True)
        self.assertEqual(self.hook("PreToolUse", data, empty).returncode, 2)

    def unguarded(self, agents):
        """The read-only agents with Bash in agents that the guard does not know."""
        auditors = set()
        for name in sorted(os.listdir(agents)):
            with open(os.path.join(agents, name), encoding="utf-8") as f:
                front = f.read().split("\n---", 1)[0]
            self.assertNotIn("\nhooks:", front, name)  # VS Code's Claude Code ignores these
            tools = re.search(r"^tools: (.*)$", front, re.M).group(1)
            if "Read-only" in front and "Bash" in tools:
                auditors.add(re.search(r"^name: (.*)$", front, re.M).group(1).strip())
        self.assertTrue(auditors, "no read-only agent with Bash in " + agents)
        return auditors - guard.AUDITORS

    def test_the_guard_acts_for_every_auditor_this_repository_has(self):
        self.assertEqual(self.unguarded(AGENTS), set())

    def test_a_copy_without_the_end_of_phase_auditors_passes_and_an_unknown_auditor_does_not(self):
        # A copy of the kit may drop the three end-of-phase auditors (python-json-pointer kept two);
        # a name the guard knows and no agent has is harmless.
        agents = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, agents, True)
        for name in ("plan-auditor.md", "spec-auditor.md", "implementer.md"):
            shutil.copyfile(os.path.join(AGENTS, name), os.path.join(agents, name))
        self.assertEqual(self.unguarded(agents), set())
        with open(os.path.join(agents, "x.md"), "w", encoding="utf-8") as f:
            f.write("---\nname: cost-auditor\ndescription: Read-only.\ntools: Read, Bash\n---\n")
        self.assertEqual(self.unguarded(agents), {"cost-auditor"})

    def test_lets_the_main_session_and_other_agents_by(self):
        store = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, store, True)
        for agent_type in (None, "implementer", "general-purpose"):
            with self.subTest(agent_type=agent_type):
                data = {"agent_type": agent_type, "tool_input": {"command": "git checkout main"}}
                self.assertEqual(guard.run("pre", data, store, store), (0, ""))
                self.assertEqual(guard.run("stop", data, store, store), (0, ""))
                self.assertEqual(os.listdir(store), [])

    def test_blocks_a_writing_git_command_for_each_swarm_agent(self):
        store = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, store, True)
        for agent_type in ("swarm-finder", "swarm-verifier"):
            with self.subTest(agent_type=agent_type):
                data = {"agent_type": agent_type, "tool_input": {"command": "git checkout main"}}
                code, message = guard.run("pre", data, store, store)
                self.assertEqual(code, 2)
                self.assertIn("git checkout", message)


if __name__ == "__main__":
    unittest.main()
