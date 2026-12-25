"""pr-times.py times each merged pull request from the main sessions' transcripts and its CI runs:
one row per pull request, its steps adding up to its time from the work's start to the merge.

    python tooling/tests/counts/test_pr_times.py
"""
import contextlib
import datetime
import importlib.util
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(HERE, "counts", "pr-times.py")
LOADED = []
NAMES = []
DAY = datetime.datetime(2026, 12, 25, 10, 0, 0, tzinfo=datetime.timezone.utc)
ASYNC = "Async agent launched successfully. (internal)"
BODY_A = "Size of change: area branch (`tooling/`), not light: it has a check."
PR_A = dict(number=500, title="Add x", body=BODY_A, headRefName="tooling/x", headRefOid="aaa",
            additions=100, deletions=23)
RUNS_A = [dict(databaseId=9, headSha="old"), dict(databaseId=1, headSha="aaa"), dict(databaseId=2, headSha="aaa")]
STEPS_A = {"CI, open to green": 360, "green to merged": 240, "implementer": 720, "track-reviewer": 300,
           "pre-push.py": 120, "related tests": 120, "brief": 120, "other command": 11, "session's own work": 185,
           "not accounted for": 824}
OWN_A = {"CI, open to green": 360, "green to merged": 240, "implementer": 720, "track-reviewer": 300,
         "pre-push.py": 120, "related tests": 120, "brief": 120, "other command": 15, "session's own work": 872,
         "waiting for the maintainer": 495}
ORDER = ["CI, open to green", "green to merged", "open to merged, no CI seen", "spec-auditor", "implementer",
         "track-reviewer", "other agent", "breaks and seen-red", "pre-push.py", "agent cases", "related tests",
         "between sessions", "waiting for the maintainer", "brief", "other command", "session's own work",
         "not accounted for"]


def script():
    """tooling/counts/pr-times.py, loaded once; the caller has seen that it is there."""
    if not LOADED:
        spec = importlib.util.spec_from_file_location("pr_times", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        LOADED.append(module)
    return LOADED[0]


def names():
    """pre-push.py's check names, read once: they hold the only names a row's pre_push may have."""
    if not NAMES:
        NAMES.append(script().check_names())
    return NAMES[0]


def at(t, ms=True):
    """t seconds after 10:00:00Z on 2026-12-25, as a transcript (ms) or GitHub writes it."""
    moment = DAY + datetime.timedelta(seconds=t)
    return moment.strftime("%Y-%m-%dT%H:%M:%S") + (".000Z" if ms else "Z")


def pull(number=500, opened=2400, merged=3000, **fields):
    return {**PR_A, "number": number, "createdAt": at(opened, False), "mergedAt": at(merged, False), **fields}


def runs_a():
    return [{**run, "createdAt": at(t, False)} for run, t in zip(RUNS_A, (2402, 2520, 2820))]


def job(name, start, end, conclusion="success"):
    return dict(name=name, started_at=at(start, False), completed_at=at(end, False), conclusion=conclusion)


JOBS_A = {1: [job("Tests (1)", 2530, 2760), job("Style check", 2525, 2555), job("Skipped one", 2525, 2526, "skipped")],
          2: [job("Style check", 2825, 2850)]}


def user(t, content, branch):
    return dict(type="user", timestamp=at(t), gitBranch=branch, message=dict(role="user", content=content))


def text(words):
    return [dict(type="text", text=words)]


def said(t, words, branch="tooling/x"):
    return dict(type="assistant", timestamp=at(t), gitBranch=branch, message=dict(role="assistant", content=text(words)))


def call(t, id, command, branch="tooling/x", background=False):
    given = dict(command=command, **({"run_in_background": True} if background else {}))
    block = dict(type="tool_use", id=id, name="Bash", input=given)
    return dict(type="assistant", timestamp=at(t), gitBranch=branch, message=dict(role="assistant", content=[block]))


def agent(t, id, kind, branch="tooling/x"):
    block = dict(type="tool_use", id=id, name="Agent", input=dict(subagent_type=kind, prompt="go"))
    return dict(type="assistant", timestamp=at(t), gitBranch=branch, message=dict(role="assistant", content=[block]))


def result(t, id, content, branch="tooling/x"):
    return user(t, [dict(type="tool_result", tool_use_id=id, content=content)], branch)


def notice(t, id, branch="tooling/x"):
    return dict(type="queue-operation", timestamp=at(t), gitBranch=branch,
                content=f"<task-notification> <tool-use-id>{id}</tool-use-id>")


PRE_PUSH_A = ('ok   Style check [2.5s]\nskip Tests: --skip-tests\n'
              'FAIL "Replaces: lines name real earlier criteria" [0.4s]: boom (kept: x.txt)\n'
              'pre-push: 1 check(s) failed [3.1s]')


def transcript_a(without=(), pre_push=PRE_PUSH_A):
    """Scenario A's main transcript, its lines numbered from 1 as in the brief; pre_push is line 18's result."""
    lines = [user(0, "build it", "main"), call(10, "c1", "git switch -c tooling/x", "main"),
             result(12, "c1", "Switched", "main"),
             call(60, "c2", "python tooling/gates/brief-check.py brief.md"), result(62, "c2", "fine"),
             agent(120, "a1", "track-reviewer"), result(121, "a1", text(ASYNC)), notice(420, "a1"),
             agent(480, "a2", "implementer"), result(481, "a2", text(ASYNC)),
             user(1200, "<task-notification> <tool-use-id>a2</tool-use-id>", "tooling/x"),
             call(1260, "c3", 'python tooling/gates/test-parallel.py "test_x*"'), result(1380, "c3", "Ran 4 tests"),
             call(1440, "c4", "python -u tooling/gates/pre-push.py --skip-tests > pp.txt", background=True),
             result(1441, "c4", "Command running in background with ID: b1."), notice(1560, "c4"),
             call(1565, "c5", "tail pp.txt"), result(1566, "c5", pre_push), said(2000, "thinking"),
             call(2390, "c6", "gh pr create --title x --body-file b.md"),
             result(2400, "c6", "https://github.com/o/r/pull/500"), said(2405, "opened"),
             user(2900, text("merged"), "tooling/x"), said(2910, "done")]
    return [line for n, line in enumerate(lines, 1) if n not in without]


class PrTimesTest(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name

    def pt(self):
        self.assertTrue(os.path.isfile(SCRIPT), "tooling/counts/pr-times.py is not there")
        return script()

    def write(self, name, entries, folder=None, mtime=None):
        """A transcript of one JSON line per entry, written last at its last line's moment."""
        path = os.path.join(folder or self.tmp, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            for entry in entries:
                f.write((json.dumps(entry) + "\n").encode("utf-8"))
        last = mtime if mtime is not None else (datetime.datetime.fromisoformat(
            entries[-1]["timestamp"].replace("Z", "+00:00")).timestamp())
        os.utime(path, (last, last))
        return path

    def jobs(self, run_id):
        self.assertNotEqual(run_id, 9, "the jobs of a run on another commit were asked for")
        self.assertIn(run_id, JOBS_A)
        return JOBS_A[run_id]

    def must_not_call(self, what):
        def called(*args):
            self.fail(f"{what} was called")
        return called

    def count(self, prs, paths, kept=None, runs=None, first=435, ci_of=None):
        pt = self.pt()
        sessions = [s for s in (pt.read(p) for p in paths) if s is not None]
        given = runs if runs is not None else runs_a()
        rows = pt.count(prs, lambda since: sessions, ci_of or (lambda pr: pt.ci(pr, given, self.jobs)), kept or {},
                        first, names())
        return {row["number"]: row for row in rows}

    def assertSeconds(self, got, expected, what):
        self.assertIsInstance(got, dict, what)
        self.assertEqual(sorted(set(got) - set(expected)), [], f"{what} has more steps than these")
        for name, seconds in expected.items():
            self.assertIn(name, got, what)
            self.assertEqual(got[name], seconds, f"{what}: {name}")

    def assertFields(self, row, fields):
        for key, value in fields.items():
            self.assertIn(key, row)
            if isinstance(value, dict):
                self.assertSeconds(row[key], value, key)
            else:
                self.assertEqual(row[key], value, key)

    def test_one_pull_request_end_to_end(self):
        rows = self.count([pull()], [self.write("a.jsonl", transcript_a())])
        self.assertIn(500, rows)
        row = rows[500]
        self.assertFields(row, dict(
            number=500, title="Add x", kind="code", lines=123, pushes=2, opened="2026-12-25T10:40:00Z",
            merged="2026-12-25T10:50:00Z", green="2026-12-25T10:46:00Z", ci=240, rerun=90,
            jobs={"Style check": 30, "Tests (1)": 230}, sessions=1, start="2026-12-25T10:00:00Z", total=3000,
            to_open=2400, lost=0, steps=STEPS_A, own=OWN_A,
            pre_push={"Replaces: lines name real earlier criteria": 0.4, "Style check": 2.5}))
        self.assertTrue(list(row["steps"]) == [s for s in ORDER if s in row["steps"]], "steps out of the order")
        self.assertEqual(sum(row["steps"].values()), 3000)

    def test_a_session_that_only_had_the_branch_checked_out_is_not_counted(self):
        other = [user(300, "what is this", "tooling/x"), call(310, "q1", "git log --oneline"),
                 result(320, "q1", "abc first")]
        rows = self.count([pull()], [self.write("a.jsonl", transcript_a()), self.write("q.jsonl", other)])
        self.assertIn(500, rows)
        self.assertFields(rows[500], dict(sessions=1, steps=STEPS_A, own=OWN_A))

    def test_a_second_pull_request_of_a_session_starts_at_the_firsts_merge(self):
        lines = [user(0, "go", "main"), call(100, "p1", "gh pr create --fill", "a/one"),
                 result(110, "p1", "https://github.com/o/r/pull/600", "a/one"), user(600, "next", "a/one"),
                 call(900, "p2", "gh pr create --fill", "a/two"),
                 result(910, "p2", "https://github.com/o/r/pull/601", "a/two")]
        prs = [pull(600, 110, 500, headRefName="a/one"), pull(601, 910, 1000, headRefName="a/two")]
        rows = self.count(prs, [self.write("s.jsonl", lines)], runs=[])
        self.assertEqual(sorted(rows), [600, 601])
        self.assertFields(rows[601], dict(start="2026-12-25T10:08:20Z", total=500, to_open=410, green=None, ci=None))
        self.assertIn("open to merged, no CI seen", rows[601]["steps"])
        self.assertEqual(rows[601]["steps"]["open to merged, no CI seen"], 90)
        self.assertFields(rows[600], dict(total=500, to_open=110))

    def test_the_kind_is_read_from_the_branch_the_title_and_the_size_of_change_line(self):
        pt = self.pt()
        cases = [("day-25/spec-x", "x", None, "spec"), ("specs/second-on", "x", None, "spec"),
                 ("docs/y", "Day 25 spec change: y", None, "spec"), ("day-25/close-the-day", "x", None, "close"),
                 ("tooling/y", "x", "Size of change: area branch, light", "light"),
                 ("tooling/y", "x", "Intro.\n\nSize of change: area branch (`docs/`), light: documents only", "light"),
                 ("tooling/y", "x", BODY_A, "code"), ("tooling/y", "x", None, "code"),
                 ("tooling/y", "x", "A light touch.\nSize of change: short spec", "code"),
                 ("tooling/spec-auditor-cases", "x", None, "code")]
        for head, title, body, kind in cases:
            with self.subTest(head=head, title=title, body=body):
                self.assertEqual(pt.kind(dict(headRefName=head, title=title, body=body)), kind)

    def test_with_no_transcript_the_ci_is_still_counted(self):
        rows = self.count([pull()], [])
        self.assertIn(500, rows)
        self.assertFields(rows[500], dict(ci=240, jobs={"Style check": 30, "Tests (1)": 230}, sessions=0, start=None,
                                          total=None, to_open=None, steps=None, own=None, pre_push={}, lost=0))

    def test_a_row_in_the_file_is_kept_and_costs_no_call(self):
        pt = self.pt()
        kept = {500: {"number": 500, "sessions": 1, "mark": 1}, 300: {"number": 300, "mark": 2},
                434: {"number": 434, "mark": 3}}
        rows = pt.count([pull(), pull(434)], self.must_not_call("read_sessions"), self.must_not_call("ci_of"),
                        kept, 435, names())
        self.assertEqual(rows, [{"number": 300, "mark": 2}, {"number": 434, "mark": 3},
                                {"number": 500, "sessions": 1, "mark": 1}])

    def test_a_background_command_with_no_end_notice_is_lost_not_timed(self):
        rows = self.count([pull()], [self.write("a.jsonl", transcript_a(without=(16,)))])
        self.assertIn(500, rows)
        self.assertFields(rows[500], dict(lost=1))
        self.assertNotIn("pre-push.py", rows[500]["own"])
        self.assertEqual(sum(rows[500]["steps"].values()), 3000)

    def main(self, merged=None, runs_of=None, mtime=None):
        """pt.main on files in the temporary folder, with GitHub's three calls replaced: (code, the file's bytes,
        its stdout, its stderr)."""
        pt = self.pt()
        out_text, err_text = io.StringIO(), io.StringIO()
        repo, out = os.path.join(self.tmp, "repo"), os.path.join(self.tmp, "pr-times.json")
        root = os.path.join(self.tmp, "projects")
        os.makedirs(repo, exist_ok=True)
        folder = os.path.join(root, re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(repo)))
        self.write("a.jsonl", transcript_a(), folder=folder, mtime=mtime)
        with mock.patch.object(pt, "merged", merged or (lambda repo: [pull()])), \
                mock.patch.object(pt, "runs_of", runs_of or (lambda repo, branch: runs_a())), \
                mock.patch.object(pt, "jobs_of", lambda repo, run_id: self.jobs(run_id)), \
                contextlib.redirect_stdout(out_text), contextlib.redirect_stderr(err_text):
            code = pt.main(["--out", out, "--repo", repo, "--transcripts", root])
        data = None
        if os.path.exists(out):
            with open(out, "rb") as f:
                data = f.read()
        return code, data, out_text.getvalue(), err_text.getvalue()

    def test_the_file_is_written_once_and_a_second_run_changes_no_byte(self):
        code, data, said, _ = self.main()
        self.assertEqual(code, 0)
        self.assertIsNotNone(data, "no file written")
        # The line starts with the file's path, which differs between machines.
        self.assertTrue(said.strip().endswith("pr-times.json: 1 pull requests timed, 1 new"),
                        "the first run's line does not say one pull request timed, one new")
        text = data.decode("utf-8")
        self.assertTrue(text.startswith('[\n{"number":500,'), "the file does not start with the row of 500")
        self.assertTrue(text.endswith("}\n]\n"), "the file does not end with its row and a newline")
        rows = json.loads(text)
        self.assertEqual(len(rows), 1, "rows in the file")
        row = rows[0]
        self.assertTrue(list(row) == list(self.pt().KEYS), "the row's keys are not the file's 19 in their order")
        self.assertEqual(len(row), 19, "keys in the row")
        for key in ("own", "jobs"):
            self.assertIn(key, row)
            self.assertTrue(list(row[key]) == sorted(row[key]), f"the keys of {key} are not sorted")
        self.assertIn("steps", row)
        self.assertTrue(all(type(v) is int for v in row["steps"].values()), "a value of steps is not an int")
        code, again, _, _ = self.main(runs_of=self.must_not_call("runs_of"))
        self.assertEqual(code, 0)
        self.assertTrue(again == data, "a second run changed the file")

        def fails(repo):
            raise subprocess.CalledProcessError(1, "gh")
        code, third, _, err = self.main(merged=fails)
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("pr-times.py: a gh call failed"), "the failed run does not say a gh call failed")
        self.assertTrue(third == data, "a failed run changed the file")

    def test_a_row_counted_where_no_transcript_was_found_is_counted_again(self):
        first = self.count([pull()], [])
        self.assertIn(500, first)
        rows = self.count([pull()], [self.write("a.jsonl", transcript_a())], kept={500: first[500]},
                          ci_of=self.must_not_call("ci_of"))
        self.assertIn(500, rows)
        self.assertFields(rows[500], dict(sessions=1, steps=STEPS_A, ci=240, jobs={"Style check": 30, "Tests (1)": 230}))

    def test_a_transcript_last_written_days_before_the_opening_is_not_read(self):
        opened = (DAY + datetime.timedelta(seconds=2400)).timestamp()
        code, data, _, _ = self.main(mtime=opened - 3 * 86400)
        self.assertEqual(code, 0)
        self.assertIsNotNone(data, "no file written")
        rows = json.loads(data)
        self.assertEqual(len(rows), 1, "rows in the file")
        self.assertFields(rows[0], dict(number=500, sessions=0))

    def test_only_pre_push_check_names_reach_the_file(self):
        # The file is public: a line of any other output that looks like a check's is no key of it.
        lines = "ok   Style check [9.9s]\nok   copied notes to backup [1.0s]\n    7\tok   Style check [2.5s]\n" \
                "FAIL Frozen files stay unedited [1.0s]: boom"
        rows = self.count([pull()], [self.write("a.jsonl", transcript_a(pre_push=lines))])
        self.assertIn(500, rows)
        self.assertIn("pre_push", rows[500])
        self.assertEqual(len(rows[500]["pre_push"]), 2, "names in pre_push")
        self.assertFields(rows[500], dict(pre_push={"Frozen files stay unedited": 1.0, "Style check": 2.5}))

    def test_two_sessions_made_one_pull_request_and_a_later_one_is_not_counted(self):
        first = [user(0, "start", "main"), call(10, "s1", "git checkout -b b/two", "main"),
                 result(12, "s1", "Switched", "main"), call(100, "s2", "git commit -m x", "b/two"),
                 result(110, "s2", "1 file changed", "b/two")]
        second = [user(1000, "open it", "b/two"), call(1990, "s3", "gh pr create --fill", "b/two"),
                  result(2000, "s3", "https://github.com/o/r/pull/700", "b/two")]
        third = [user(2100, "push", "b/two"), call(2110, "s4", "git push", "b/two"), result(2120, "s4", "pushed", "b/two")]
        paths = [self.write(f"{n}.jsonl", lines) for n, lines in enumerate((first, second, third))]
        rows = self.count([pull(700, 2000, 2600, headRefName="b/two")], paths, runs=[])
        self.assertIn(700, rows)
        self.assertFields(rows[700], dict(
            sessions=2, start="2026-12-25T10:00:00Z", total=2600, to_open=2000,
            steps={"open to merged, no CI seen": 600, "between sessions": 890, "other command": 22,
                   "session's own work": 98, "not accounted for": 990}))

    def test_ci_counts_each_job_once_by_its_first_green(self):
        pt = self.pt()
        pr = pull(800, 1000, 2000, headRefName="c/x", headRefOid="hhh")
        runs = [dict(databaseId=n, headSha=sha, createdAt=at(t, False))
                for n, sha, t in ((5, "hhh", 1700), (4, "hhh", 1400), (3, "hhh", 1100), (2, "old", 1050), (1, "zzz", 500))]
        gone = dict(job("Gone", 1110, 1120, "cancelled"))
        still = dict(job("Open", 1110, 1110), completed_at=None, conclusion=None)
        jobs = {5: [job("Lint", 1705, 1720), job("Late", 1900, 2010)], 4: [job("Build", 1410, 1500)],
                3: [job("Lint", 1105, 1135), job("Build", 1110, 1200, "failure"), gone, still]}

        def jobs_of_run(run_id):
            self.assertIn(run_id, jobs, "the jobs of a run on another commit were asked for")
            return jobs[run_id]
        part = pt.ci(pr, runs, jobs_of_run)
        self.assertFields(part, dict(pushes=2, jobs={"Build": 90, "Lint": 30}, green="2026-12-25T10:25:00Z", ci=400,
                                     rerun=220))
        jobs[5] = [job("Lint", 1500, 1504)]
        self.assertFields(pt.ci(pr, runs, jobs_of_run), dict(rerun=0))

    def test_small_rules_of_a_session(self):
        pt = self.pt()
        compacted = dict(user(10, "This session is being continued", "main"), isCompactSummary=True)
        meta = dict(user(20, "meta", "main"), isMeta=True)
        shell = call(40, "w1", "python tooling/breaks/seen-red.py -- x", "main")
        shell["message"]["content"][0]["name"] = "PowerShell"
        lines = [user(0, "go", "main"), compacted, meta, user(30, "<system-reminder>x", "main"), shell,
                 result(50, "w1", "red", "main"), agent(60, "g1", "general-purpose", "main"),
                 result(70, "g1", "done", "main"), call(80, "k1", "python tooling/agents/agent-cases.py reviewer", "main"),
                 result(90, "k1", "counted", "main")]
        s = pt.read(self.write("s.jsonl", lines))
        self.assertIsNotNone(s, "the transcript gave no session")
        self.assertEqual([round(t - DAY.timestamp()) for t in s["prompts"]], [0])
        spans = [(round(a - DAY.timestamp()), round(b - a), step) for a, b, step in s["spans"]]
        self.assertEqual(spans, [(40, 10, "breaks and seen-red"), (60, 10, "other agent"), (80, 10, "agent cases")])


if __name__ == "__main__":
    unittest.main()
