"""tooling/agents/swarm.py cuts the criteria in force into slices and starts one finder per slice.

No test starts a model: the runner is a small Python file the test writes, which prints a reply
and leaves one file per call, named by its slice and its own process, in a `calls` folder outside
the repository.

    python tooling/tests/agents/test_swarm.py
"""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("swarm", os.path.join(HERE, "agents", "swarm.py"))
swarm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(swarm)

RUNNER = """import os, subprocess, sys, time
prompt = sys.stdin.buffer.read().decode("utf-8")
k = int(prompt.split("\\n", 1)[0].split("Slice ")[1].split(" ")[0])
os.makedirs(CALLS, exist_ok=True)
open(os.path.join(CALLS, "%d-%d" % (k, os.getpid())), "wb").close()
"""


def rows_of(n, test="T1.test_x"):
    return [
        {"id": "C%02d.%d" % (i // 100 + 1, i % 100), "tag": "new", "tests": [test], "spec": "day-01.md",
         "state": "in force"}
        for i in range(n)
    ]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(text.encode("utf-8"))


def git(repo, *args):
    subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True)


def scratch(test):
    path = tempfile.mkdtemp()
    test.addCleanup(shutil.rmtree, path, True)
    return path


class SlicesTest(unittest.TestCase):
    def test_about_forty_per_slice(self):
        rows = rows_of(352)
        cut, left_out = swarm.slices(rows, {"T1": "t/test_t.py"})
        self.assertEqual([len(s["criteria"]) for s in cut], [40, 39, 39, 39, 39, 39, 39, 39, 39])
        ids = [i for s in cut for i in s["criteria"]]
        self.assertEqual(sorted(ids), sorted(r["id"] for r in rows))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(left_out, [])
        self.assertEqual([s["slice"] for s in cut], list(range(1, 10)))
        self.assertEqual({s["direction"] for s in cut}, {"past"})

    def test_never_more_than_ten_and_the_rest_is_named(self):
        rows = rows_of(450)
        cut, left_out = swarm.slices(rows, {})
        self.assertEqual([len(s["criteria"]) for s in cut], [40] * 10)
        self.assertEqual(left_out, [r["id"] for r in rows[400:]])
        cut, left_out = swarm.slices(rows_of(352), {}, cap=3)
        self.assertEqual([len(s["criteria"]) for s in cut], [40] * 3)
        self.assertEqual(len(left_out), 232)

    def test_nothing_in_force_is_no_slice(self):
        self.assertEqual(swarm.slices([], {}), ([], []))

    def test_criteria_of_one_test_file_sit_together(self):
        rows = rows_of(4)
        for row, tests in zip(rows, (["A.test_x"], ["B.test_x"], ["A"], ["B.test_y"])):
            row["tests"] = tests
        cut, left_out = swarm.slices(rows, {"A": "t/test_a.py", "B": "t/test_b.py"}, per=2)
        self.assertEqual(len(cut), 2)
        self.assertEqual(cut[0]["criteria"], [rows[0]["id"], rows[2]["id"]])
        self.assertEqual(cut[0]["files"], ["t/test_a.py"])
        self.assertEqual(cut[1]["criteria"], [rows[1]["id"], rows[3]["id"]])
        self.assertEqual(cut[1]["files"], ["t/test_b.py"])
        self.assertEqual(left_out, [])

    def test_a_criterion_with_no_known_test_sits_with_its_spec(self):
        row = rows_of(1)[0]
        row["tests"] = []
        self.assertEqual(swarm.home(row, {"T1": "t/test_t.py"}), "specs/day-01.md")

    def test_the_first_test_whose_class_is_known_gives_the_home(self):
        row = rows_of(1)[0]
        row["tests"] = ["Unknown.test_a", "T1.test_x"]
        self.assertEqual(swarm.home(row, {"T1": "t/test_t.py"}), "t/test_t.py")


class HomesTest(unittest.TestCase):
    def test_tracked_test_files_only_and_the_first_file_wins(self):
        repo = scratch(self)
        git(repo, "init", "-q")
        write(os.path.join(repo, "a", "test_one.py"), "class X(object):\n    pass\n")
        write(os.path.join(repo, "b", "test_two.py"), "class X(object):\n    pass\nclass Y(object):\n    pass\n")
        write(os.path.join(repo, "a", "helper.py"), "class W(object):\n    pass\n")
        git(repo, "add", "a/test_one.py", "b/test_two.py", "a/helper.py")
        write(os.path.join(repo, "c", "test_three.py"), "class Z(object):\n    pass\n")
        self.assertEqual(swarm.homes(repo), {"X": "a/test_one.py", "Y": "b/test_two.py"})


class PromptTest(unittest.TestCase):
    def test_names_each_criterion_its_tests_and_its_file(self):
        rows = [
            {"id": "C01.1", "tag": "new", "spec": "day-01.md", "tests": ["A.test_x", "B"], "state": "in force"},
            {"id": "C01.2", "tag": "hold", "spec": "day-01.md", "tests": [], "state": "in force"},
        ]
        piece = {"slice": 2, "direction": "past", "criteria": ["C01.1", "C01.2"], "files": []}
        text = swarm.prompt(piece, rows, {"A": "t/test_a.py"}, 5)
        wanted = [
            "Direction: past. Slice 2 of 5.",
            "The criteria of your slice, each ticked in its spec and in force:",
            "- C01.1 (new) specs/day-01.md \u00b7 tests: A.test_x, B \u00b7 in t/test_a.py",
            "- C01.2 (hold) specs/day-01.md \u00b7 tests: none \u00b7 in specs/day-01.md",
            "Reply with the JSON array your brief describes and nothing else.",
        ]
        lines = text.strip("\n").split("\n")
        self.assertEqual(len(lines), len(wanted))
        for i, (got, want) in enumerate(zip(lines, wanted), 1):  # a fixed word: the lines are long
            self.assertTrue(got == want, f"line {i} of the prompt is not as written")


class ReplyTest(unittest.TestCase):
    def test_reads_an_array_a_fenced_array_and_an_array_in_a_sentence(self):
        self.assertEqual(swarm.findings("[]"), [])
        self.assertEqual(swarm.findings('```json\n[{"claim": "x"}]\n```\n'), [{"claim": "x"}])
        self.assertEqual(swarm.findings('Here: [{"claim": "x"}] done'), [{"claim": "x"}])

    def test_a_reply_that_is_not_a_list_of_objects_is_unreadable(self):
        for reply in ("no findings", '{"claim": "x"}', "{}", "[1, 2]"):
            with self.subTest(reply=reply):
                self.assertIsNone(swarm.findings(reply))


class Scratch:
    """A scratch repository with one commit, and the runner's files in a folder outside it."""

    def setUp(self):
        self.repo = scratch(self)
        git(self.repo, "init", "-q")
        write(os.path.join(self.repo, "a.txt"), "a\n")
        git(self.repo, "add", "a.txt")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "a")
        outside = scratch(self)
        self.out = os.path.join(outside, "out")
        self.calls = os.path.join(outside, "calls")
        self.reply = os.path.join(outside, "reply.py")

    def runner(self, body):
        write(self.reply, RUNNER.replace("CALLS", repr(self.calls)) + body + "\n")
        return [sys.executable, self.reply]


class RunTest(Scratch, unittest.TestCase):
    def run_swarm(self, body, rows=None, timeout=60):
        rows = rows_of(120) if rows is None else rows
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            code = swarm.run(rows, {}, swarm.CAP, self.out, self.runner(body), self.repo, timeout)
        return code, printed.getvalue().splitlines()

    def saved(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8") as f:
            return json.load(f)

    def started(self):
        """The slice of each finder that started, one entry per process."""
        return sorted(name.split("-")[0] for name in os.listdir(self.calls))

    def test_one_finder_per_slice_and_counts_only(self):
        reply = '[{"claim": "a", "severity": "high", "id": "mine", "direction": "x"}]'
        code, lines = self.run_swarm(f"sys.stdout.write({reply!r})")
        self.assertEqual(code, 0)
        self.assertEqual(self.started(), ["1", "2", "3"])
        self.assertEqual(len(lines), 2, "more than the counts and the folder was printed, or less")
        self.assertEqual(lines[0], "swarm past: 3 finders, 3 findings (high 3, medium 0, low 0)")
        self.assertTrue(lines[-1].startswith("saved: "), "the last line does not say where it saved")
        found = self.saved("slice-2.json")
        self.assertEqual(len(found), 1)
        self.assertEqual([found[0].get(k) for k in ("id", "direction", "slice")], ["P2.1", "past", 2])
        self.assertEqual(len(self.saved("slices.json")), 3)

    def test_an_unreadable_reply_is_counted_apart_and_kept(self):
        code, lines = self.run_swarm('sys.stdout.write("sorry" if k == 2 else "[]")')
        self.assertTrue("unreadable: slice 2, reply kept in slice-2.reply.txt" in lines, "no unreadable line")
        self.assertTrue(os.path.exists(os.path.join(self.out, "slice-2.reply.txt")), "no slice-2.reply.txt")
        self.assertTrue(lines, "nothing printed")
        self.assertEqual(lines[0], "swarm past: 3 finders, 0 findings (high 0, medium 0, low 0)")

    def test_a_finder_that_failed_is_not_read_and_its_error_is_kept(self):
        body = 'sys.stdout.write("[{}]")\nif k == 2:\n    sys.stderr.write("boom")\n    sys.exit(3)'
        code, lines = self.run_swarm(body)
        self.assertTrue(lines, "nothing printed")
        self.assertEqual(lines[0], "swarm past: 3 finders, 2 findings (high 0, medium 0, low 0, unrated 2)")
        self.assertTrue("unreadable: slice 2, reply kept in slice-2.reply.txt" in lines, "no unreadable line")
        with open(os.path.join(self.out, "slice-2.reply.txt"), "rb") as f:
            self.assertEqual(f.read(), b"[{}]boom")

    def test_a_severity_outside_the_three_is_unrated(self):
        code, lines = self.run_swarm("sys.stdout.write('[{\"claim\": \"a\", \"severity\": \"urgent\"}]')")
        self.assertTrue(lines, "nothing printed")
        self.assertEqual(lines[0], "swarm past: 3 finders, 3 findings (high 0, medium 0, low 0, unrated 3)")

    def test_a_finder_past_its_time_is_named(self):
        start = time.monotonic()
        code, lines = self.run_swarm('if k == 2:\n    time.sleep(90)\nsys.stdout.write("[]")', timeout=8)
        self.assertTrue(time.monotonic() - start < 45, "the swarm waited past its timeout")
        self.assertTrue("timed out: slice 2" in lines, "no timed out line")
        for name in ("slice-2.json", "slice-2.reply.txt"):
            self.assertFalse(os.path.exists(os.path.join(self.out, name)), name + " was saved")
        self.assertTrue(os.path.exists(os.path.join(self.out, "slice-1.json")), "no slice-1.json")

    def test_a_finder_that_changed_the_repository_is_named(self):
        code, lines = self.run_swarm('open("left.txt", "wb").close()\nsys.stdout.write("[]")')
        self.assertEqual(code, 1)
        self.assertTrue(
            any(line.startswith("the repository changed during the run") for line in lines),
            "the change is not named",
        )

    def test_a_moved_remote_ref_is_not_a_change(self):
        body = 'subprocess.run(["git", "update-ref", "refs/remotes/origin/x", "HEAD"])\nsys.stdout.write("[]")'
        code, lines = self.run_swarm(body)
        moved = subprocess.run(["git", "-C", self.repo, "rev-parse", "-q", "--verify", "refs/remotes/origin/x"],
                               capture_output=True).returncode == 0
        self.assertTrue(moved, "the runner did not move the remote ref")
        self.assertEqual(code, 0)

    def test_a_new_branch_is_a_change(self):
        body = 'subprocess.run(["git", "update-ref", "refs/heads/x", "HEAD"])\nsys.stdout.write("[]")'
        code, lines = self.run_swarm(body)
        self.assertEqual(code, 1)

    def test_no_slices_starts_no_finder(self):
        code, lines = self.run_swarm('sys.stdout.write("[]")', rows=[])
        self.assertEqual(code, 0)
        self.assertEqual(lines, ["swarm past: 0 finders, nothing to read"])
        self.assertFalse(os.path.exists(self.calls), "a finder was started")
        self.assertFalse(os.path.exists(self.out), "the out folder was made")


class MainTest(Scratch, unittest.TestCase):
    def main(self, argv, repo=None, runner=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = swarm.main(argv, repo, runner)
        return code, out.getvalue(), err.getvalue()

    def test_out_inside_the_repository_is_refused(self):
        runner = self.runner('sys.stdout.write("[]")')
        code, out, err = self.main(["past", "--run", "--out", os.path.join(self.repo, "x")], self.repo, runner)
        self.assertEqual(code, 2)
        self.assertTrue("must be outside the repository" in err, "no refusal of an --out inside")
        self.assertFalse(os.path.exists(self.calls), "a finder was started")

    def test_a_runner_that_is_not_there_starts_nothing(self):
        code, out, err = self.main(["past", "--run", "--out", self.out], self.repo, ["no-such-runner-xyz"])
        self.assertEqual(code, 2)
        self.assertTrue("cannot find the runner" in err, "no refusal of a missing runner")
        self.assertFalse(os.path.exists(self.out), "the out folder was made")

    def test_a_run_starts_the_finders_the_slices_named(self):
        # The scratch repository has no specs: the criteria are given, the rest of main is real.
        runner = self.runner('sys.stdout.write("[]")')
        with mock.patch.object(swarm, "criteria", lambda repo: rows_of(120)):
            code, out, err = self.main(["past", "--run", "--max", "1", "--out", self.out], self.repo, runner)
        self.assertEqual(code, 0)
        self.assertTrue(err.startswith("left out: 80 criteria: "), "stderr does not name what was left out")
        self.assertEqual(sorted(name.split("-")[0] for name in os.listdir(self.calls)), ["1"])
        with open(os.path.join(self.out, "slices.json"), encoding="utf-8") as f:
            self.assertEqual([len(s["criteria"]) for s in json.load(f)], [40])

    def test_max_outside_one_to_ten_is_refused(self):
        for value in ("11", "0"):
            with self.subTest(max=value):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                    swarm.main(["past", "--max", value], self.repo)
                self.assertEqual(raised.exception.code, 2)

    def test_the_real_index_is_covered_once(self):
        rows = swarm.criteria(ROOT)
        n = len(rows)
        self.assertEqual({r["state"] for r in rows}, {"in force"})
        index = importlib.util.spec_from_file_location("behaviour_index", os.path.join(HERE, "start", "behaviour-index.py"))
        bi = importlib.util.module_from_spec(index)
        index.loader.exec_module(bi)
        self.assertLess(n, len(bi.collect(os.path.join(ROOT, "specs"))[0]))
        code, out, err = self.main(["past"])
        self.assertEqual(code, 0)
        cut = json.loads(out)
        self.assertEqual(sum(s["count"] for s in cut), min(n, 400))
        self.assertLessEqual(len(cut), 10)
        self.assertLessEqual(max(s["count"] for s in cut), 40)

    def test_max_reaches_the_slices_and_the_rest_is_named(self):
        n = len(swarm.criteria(ROOT))
        code, out, err = self.main(["past", "--max", "3"])
        self.assertEqual(len(json.loads(out)), 3)
        self.assertTrue(err.startswith(f"left out: {n - 120} criteria: "), "stderr does not name what was left out")

    def test_the_skill_is_started_by_hand_only(self):
        with open(os.path.join(ROOT, ".claude", "skills", "swarm", "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
        lines = text.splitlines()
        marks = [i for i, line in enumerate(lines) if line.strip() == "---"]
        self.assertGreaterEqual(len(marks), 2, "SKILL.md has no front matter")
        self.assertTrue("disable-model-invocation: true" in lines[: marks[1]], "the model may start the skill")
        self.assertTrue("tooling/agents/swarm.py" in "\n".join(lines[marks[1]:]), "the skill does not name swarm.py")


if __name__ == "__main__":
    unittest.main()
