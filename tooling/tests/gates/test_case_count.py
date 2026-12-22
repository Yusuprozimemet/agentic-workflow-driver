"""tooling/gates/case-count.py: a pull request that edits a brief with cases shows their count on it.

python tooling/tests/gates/test_case_count.py
"""

import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("case_count", os.path.join(HERE, "gates", "case-count.py"))
case_count = importlib.util.module_from_spec(spec)
spec.loader.exec_module(case_count)

CASED = {"rules/reviewer.md": "reviewer"}
SHOWN = (
    "## How to run\nreviewer: 8 cases, 3 runs, brief abc1234\n"
    "bearing#65 expects blocker: blocker, blocker, none\n"
    "verdict: 7 of 8 agree at worst (8, 7, 8)\n"
)


class MissingTest(unittest.TestCase):
    def test_a_changed_brief_with_its_count_on_this_brief_passes(self):
        self.assertEqual(
            [],
            case_count.missing(
                ["rules/reviewer.md"], CASED, {"rules/reviewer.md": "abc1234"}, SHOWN
            ),
        )

    def test_no_count_or_a_count_on_another_brief_fails(self):
        bodies = {
            "no count": "## How to run\nnothing\n",
            "another brief": SHOWN.replace("abc1234", "fff0000"),
            "no count line": SHOWN.split("bearing")[0],
        }
        for name, body in bodies.items():
            got = case_count.missing(
                ["rules/reviewer.md"], CASED, {"rules/reviewer.md": "abc1234"}, body
            )
            self.assertEqual(1, len(got), f"{name}: not refused")
            self.assertEqual(
                "rules/reviewer.md changed: paste what `python tooling/agents/agent-cases.py reviewer`"
                " prints on it (its first line ends 'brief abc1234')",
                got[0],
            )

    def test_a_brief_with_no_cases_needs_nothing(self):
        self.assertEqual([], case_count.missing(["rules/session.md"], CASED, {}, ""))


CASES = {"agent": "reviewer", "brief": "rules/reviewer.md", "cases": [{"pr": 1}]}


class CasesStayTest(unittest.TestCase):
    """A brief's proposer never edits its cases in the same pull request."""

    def moved(self, after, changed=("rules/reviewer.md",), before=CASES):
        return case_count.cases_moved(list(changed), CASED, {"reviewer": (before, after)})

    def test_only_the_recorded_count_may_change_beside_the_brief(self):
        self.assertEqual([], self.moved(CASES))
        self.assertEqual([], self.moved(dict(CASES, recorded={"verdict": 3})))

    def test_a_case_added_or_rewritten_beside_its_brief_fails(self):
        for name, after in {
            "added": dict(CASES, cases=[{"pr": 1}, {"pr": 2}]),
            "rewritten": dict(CASES, cases=[{"pr": 9}]),
        }.items():
            got = self.moved(after)
            self.assertEqual(["specs/agent-cases/reviewer.json"], [m.split(":")[0] for m in got])
            self.assertEqual(
                [
                    (
                        "specs/agent-cases/reviewer.json: its cases changed in the PR that edits"
                        " rules/reviewer.md: a brief's proposer never edits its cases, so move"
                        " the case change to its own PR"
                    )
                ],
                got,
                name,
            )

    def test_a_case_file_in_the_agents_folder_counts_as_its_cases(self):
        got = self.moved(CASES, ("rules/reviewer.md", "specs/agent-cases/reviewer/day-1.md"))
        self.assertEqual(1, len(got))
        self.assertIn("specs/agent-cases/reviewer/day-1.md", got[0])

    def test_cases_alone_or_a_first_case_set_pass(self):
        self.assertEqual([], self.moved(dict(CASES, cases=[]), changed=()))
        self.assertEqual([], self.moved(CASES, before=None))


class RunTest(unittest.TestCase):
    """A scratch repository: main, then a branch that edits the brief."""

    def test_the_brief_changed_on_the_branch_needs_its_count(self):
        repo = tempfile.mkdtemp()
        git = [
            "git",
            "-C",
            repo,
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "-c",
            "core.autocrlf=false",
        ]

        def write(path, text):
            os.makedirs(os.path.dirname(os.path.join(repo, path)), exist_ok=True)
            with open(os.path.join(repo, path), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)

        write("rules/reviewer.md", "brief\n")
        write(
            "specs/agent-cases/reviewer.json",
            json.dumps({"agent": "reviewer", "brief": "rules/reviewer.md"}),
        )
        subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
        subprocess.run(git + ["add", "."], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "a"], check=True)
        write("rules/reviewer.md", "brief, edited\n")
        subprocess.run(git + ["commit", "-q", "-am", "b"], check=True)
        h = subprocess.run(
            git + ["rev-parse", "HEAD:rules/reviewer.md"], capture_output=True, check=True
        )
        body = os.path.join(repo, "body.md")
        cwd = os.getcwd()
        os.chdir(repo)
        try:
            for text, code in (
                ("nothing\n", 1),
                (SHOWN.replace("abc1234", h.stdout.decode()[:7]), 0),
            ):
                write("body.md", text)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(code, case_count.main(["HEAD~1", "HEAD", "--body", body]))
        finally:
            os.chdir(cwd)

    def test_a_brief_moved_unedited_needs_no_count_and_its_cases_file_follows_it(self):
        # The repository layout moved rules/ under driver/ (PR 4): the brief's text is the
        # count's, so a move alone is no edit; a move with an edit still needs its count.
        repo = tempfile.mkdtemp()
        git = ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.com"]
        git += ["-c", "core.autocrlf=false"]

        def write(path, text):
            os.makedirs(os.path.dirname(os.path.join(repo, path)), exist_ok=True)
            with open(os.path.join(repo, path), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)

        def cases(brief):
            write("specs/agent-cases/reviewer.json", json.dumps(dict(CASES, brief=brief)))

        write("rules/reviewer.md", "brief\n")
        cases("rules/reviewer.md")
        subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
        subprocess.run(git + ["add", "."], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "a"], check=True)
        subprocess.run(git + ["mv", "rules", "driver"], check=True)
        cases("driver/reviewer.md")
        subprocess.run(git + ["commit", "-q", "-am", "moved"], check=True)
        write("driver/reviewer.md", "brief, edited\n")
        subprocess.run(git + ["commit", "-q", "-am", "edited"], check=True)
        write("body.md", "nothing\n")
        cwd = os.getcwd()
        os.chdir(repo)
        try:
            for base, head, code in (("HEAD~2", "HEAD~1", 0), ("HEAD~2", "HEAD", 1), ("HEAD~1", "HEAD", 1)):
                with contextlib.redirect_stdout(io.StringIO()):
                    got = case_count.main([base, head, "--body", "body.md"])
                self.assertEqual(code, got, f"{base}..{head}")
            # A move does not open the cases: one rewritten beside it is refused, as beside an edit.
            subprocess.run(git + ["reset", "-q", "--hard", "HEAD~1"], check=True)
            write(
                "specs/agent-cases/reviewer.json",
                json.dumps(dict(CASES, brief="driver/reviewer.md", cases=[{"pr": 9}])),
            )
            subprocess.run(git + ["commit", "-q", "-am", "cases"], check=True)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                got = case_count.main(["HEAD~2", "HEAD", "--body", "body.md"])
            self.assertEqual(1, got, out.getvalue())
            self.assertIn("specs/agent-cases/reviewer.json: its cases changed", out.getvalue())
        finally:
            os.chdir(cwd)

    def scratch(self, files):
        """A scratch repository whose `main` holds `files`, and a function that commits on it."""
        repo = tempfile.mkdtemp()
        git = ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.com"]
        git += ["-c", "core.autocrlf=false"]

        def write(path, text):
            os.makedirs(os.path.dirname(os.path.join(repo, path)), exist_ok=True)
            with open(os.path.join(repo, path), "wb") as f:
                f.write(text.encode("utf-8"))

        def commit(changes):
            # A path mapped to None is deleted; `git add -A` takes new files in too.
            for path, text in changes.items():
                if text is None:
                    os.remove(os.path.join(repo, path))
                else:
                    write(path, text)
            subprocess.run(git + ["add", "-A"], check=True)
            subprocess.run(git + ["commit", "-q", "-m", "c"], check=True)

        subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
        commit(files)
        return repo, git, commit

    def run_main(self, repo, base="HEAD~1"):
        """case-count.py on the last commit, with a body that shows no count: (exit code, output)."""
        body = os.path.join(tempfile.mkdtemp(), "body.md")
        with open(body, "wb") as f:
            f.write(b"nothing\n")
        out = io.StringIO()
        cwd = os.getcwd()
        os.chdir(repo)
        try:
            with contextlib.redirect_stdout(out):
                got = case_count.main([base, "HEAD", "--body", body])
        finally:
            os.chdir(cwd)
        # A blob hash differs between machines: a failure shows a fixed word in its place.
        return got, re.sub(r"brief [0-9a-f]{7}\b", "brief <head>", out.getvalue())

    def test_a_brief_whose_cases_file_goes_with_the_edit_is_refused(self):
        # The briefs with cases are the base's too: a branch that deletes, repoints or renames the
        # cases file beside its edit, or moves the brief away from it, still needs the check.
        brief = "".join(f"line {i} of the brief\n" for i in range(40))
        edited = brief + "one line more\n"
        other = json.dumps({"agent": "other", "brief": "rules/other.md", "cases": [{"pr": 2}]})
        repo, git, commit = self.scratch({
            "rules/reviewer.md": brief,
            "rules/other.md": "other brief\n",
            "specs/agent-cases/reviewer.json": json.dumps(dict(CASES, brief="rules/reviewer.md")),
            "specs/agent-cases/other.json": other,
        })
        repointed = json.dumps(dict(CASES, brief="rules/other.md"))
        moved = {"rules/reviewer.md": None, "driver/reviewer.md": edited}
        changed = "specs/agent-cases/reviewer.json: its cases changed"
        gone = "rules/reviewer.md is gone"
        cases = {
            "deleted": ({"rules/reviewer.md": edited, "specs/agent-cases/reviewer.json": None}, 1, changed),
            "repointed": ({"rules/reviewer.md": edited, "specs/agent-cases/reviewer.json": repointed}, 1, changed),
            "renamed": (
                {
                    "rules/reviewer.md": edited,
                    "specs/agent-cases/reviewer.json": None,
                    "specs/agent-cases/second.json": json.dumps(dict(CASES, agent="second")),
                },
                1,
                changed,
            ),
            "moved": (dict(moved, **{"specs/agent-cases/reviewer.json": None}), 1, changed),
            "moved and repointed": (dict(moved, **{"specs/agent-cases/reviewer.json": repointed}), 1, changed),
            "moved onto another": (
                dict(moved, **{"specs/agent-cases/reviewer.json": repointed, "rules/other.md": "other, edited\n"}),
                1,
                changed,
            ),
            "copied": (
                {
                    "rules/reviewer.md": edited,
                    "driver/reviewer.md": brief,
                    "specs/agent-cases/reviewer.json": json.dumps(dict(CASES, brief="driver/reviewer.md")),
                },
                1,
                changed,
            ),
            "gone, still named": ({"rules/reviewer.md": None}, 1, gone),
            "moved, still named": (moved, 1, gone),
            "retired": ({"rules/reviewer.md": None, "specs/agent-cases/reviewer.json": None}, 1, changed),
            "cases alone": ({"specs/agent-cases/reviewer.json": None}, 0, None),
        }
        for name, (changes, code, text) in cases.items():
            with self.subTest(name):
                commit(changes)
                try:
                    got, out = self.run_main(repo)
                except subprocess.CalledProcessError as e:
                    got, out = None, f"git {e.cmd[1]} failed"
                finally:
                    subprocess.run(git + ["reset", "-q", "--hard", "HEAD~1"], check=True)
                self.assertEqual(code, got, f"{name}: {out}")
                if text:
                    self.assertIn(text, out, name)

    def test_the_briefs_with_cases_are_read_where_the_branch_left_main(self):
        # main took the cases out after the branch left it: the branch still took them out beside its edit.
        cases = "specs/agent-cases/reviewer.json"
        repo, git, commit = self.scratch(
            {"rules/reviewer.md": "brief\n", cases: json.dumps(dict(CASES, brief="rules/reviewer.md"))}
        )
        subprocess.run(git + ["switch", "-q", "-c", "branch"], check=True)
        commit({"rules/reviewer.md": "brief, edited\n", cases: None})
        subprocess.run(git + ["switch", "-q", "main"], check=True)
        commit({cases: None})
        subprocess.run(git + ["switch", "-q", "branch"], check=True)
        got, out = self.run_main(repo, "main")
        self.assertEqual(1, got, out)
        self.assertIn(f"{cases}: its cases changed", out)

    def test_a_base_with_no_cases_folder_has_no_known_briefs(self):
        repo, _, commit = self.scratch({"rules/reviewer.md": "brief\n"})
        commit({"specs/agent-cases/reviewer.json": json.dumps(dict(CASES, brief="rules/reviewer.md"))})
        got, out = self.run_main(repo)
        self.assertEqual(0, got, out)


if __name__ == "__main__":
    unittest.main()
