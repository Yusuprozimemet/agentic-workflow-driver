"""tooling/breaks/track-breaks.py replays a track PR's recorded breaks before the close does.

Each test builds a scratch git repository with one file and a check, writes PR bodies holding
`manifest:` and `broken:` lines as break.py prints them, and runs the script there.

    python tooling/tests/breaks/test_track_breaks.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "breaks", "track-breaks.py")
CHECK = [sys.executable, "-c", "import sys; t = open('guard.py').read(); "
         "sys.exit('AssertionError: the guard is off') if 'False' in t else None"]


def body(find="ok = True", report="AssertionError: the guard is off", what="the guard off"):
    entry = {"what": what, "file": "guard.py", "find": find, "replace": "ok = False", "command": CHECK}
    return f"## Breaks\n\nmanifest: {json.dumps(entry)}\nbroken: {what} → {report}\n"


class Scratch(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.write("guard.py", "ok = True\n")
        subprocess.run(["git", "init", "-q"], cwd=self.dir, check=True)

    def write(self, path, text):
        with open(os.path.join(self.dir, path), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


class TrackBreaksTest(Scratch):
    def run_it(self, this, *earlier, branch="day-09/track-b-guard"):
        self.write("this.md", this)
        names = []
        for n, text in enumerate(earlier):
            self.write(f"earlier{n}.md", text)
            names.append(f"earlier{n}.md")
        return subprocess.run([sys.executable, SCRIPT, "--branch", branch, "--body", "this.md",
                               "--earlier", *names], cwd=self.dir, capture_output=True, text=True,
                              encoding="utf-8")

    def test_a_recorded_break_that_replays_passes(self):
        run = self.run_it(body())
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("replays: the guard off", run.stdout)
        self.assertIn("track-breaks: 1 of 1 breaks replay on this code", run.stdout)

    def test_a_report_recorded_on_another_machine_fails_here(self):
        # D08.83: a report recorded on Windows was 6 characters longer than Linux's.
        run = self.run_it(body(report="AssertionError: the guard is off (Windows)"))
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("differs: the guard off: recorded 'AssertionError: the guard is off (Windows)', "
                      "replayed 'AssertionError: the guard is off'", run.stdout)

    def test_an_earlier_track_s_find_this_code_changed_fails_until_recorded_again(self):
        # D08.82: Track C1 changed the line a break recorded on #111 replaced; the close found it.
        earlier = body(find="ok = True  # the guard", what="the guard off, by its comment")
        run = self.run_it("no breaks in this one\n", earlier)
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("failed: the guard off, by its comment: ", run.stdout)
        self.assertIn("--find occurs 0 times", run.stdout)
        run = self.run_it(body(what="the guard off, by its comment"), earlier)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_a_manifest_line_with_no_broken_line_fails(self):
        run = self.run_it(body().split("broken:")[0])
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("no broken: line: the guard off", run.stdout)

    def record(self, report="AssertionError: the guard is off", find="ok = True"):
        os.makedirs(os.path.join(self.dir, "specs", "breaks"), exist_ok=True)
        entry = {"what": "the guard off", "file": "guard.py", "find": find, "replace": "ok = False",
                 "command": CHECK, "report": report, "blob": "0" * 40}
        self.write("specs/breaks/day-09.json", json.dumps([entry]))

    def test_a_break_recorded_in_the_day_s_manifest_replays_with_no_body_line(self):
        self.record()
        run = self.run_it("no breaks in this one\n")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("replays: the guard off", run.stdout)
        self.assertIn("track-breaks: 1 of 1 breaks replay on this code", run.stdout)

    def test_the_record_replaces_a_body_line_of_the_same_name(self):
        self.record(report="AssertionError: the guard is off (Windows)")
        run = self.run_it(body())
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("differs: the guard off: recorded 'AssertionError: the guard is off (Windows)'", run.stdout)
        self.record()
        run = self.run_it(body(report="AssertionError: the guard is off (Windows)"))
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_a_recorded_report_linux_words_otherwise_is_saved_for_the_record(self):
        self.record(report="AssertionError: the guard is off (Windows)")
        self.write("this.md", "no breaks in this one\n")
        run = subprocess.run([sys.executable, SCRIPT, "--branch", "day-09/track-b-guard", "--body", "this.md",
                              "--reports", "linux-reports.json"], cwd=self.dir, capture_output=True, text=True,
                             encoding="utf-8", env=dict(os.environ, GITHUB_RUN_ID="77"))
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.dir, "linux-reports.json")), "no reports file written")
        self.assertIn("; saved for break.py --take-reports", run.stdout)
        self.assertIn("gh run download 77 -n linux-reports, then python tooling/breaks/break.py --take-reports "
                      "linux-reports.json", run.stdout)
        with open(os.path.join(self.dir, "linux-reports.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), [{"manifest": "specs/breaks/day-09.json", "what": "the guard off",
                                             "report": "AssertionError: the guard is off"}])

    def test_a_body_line_that_differs_is_not_saved(self):
        # only the record can take a report; a body line is fixed in the body
        self.write("this.md", body(report="AssertionError: the guard is off (Windows)"))
        run = subprocess.run([sys.executable, SCRIPT, "--branch", "day-09/track-b-guard", "--body", "this.md",
                              "--reports", "linux-reports.json"], cwd=self.dir, capture_output=True, text=True,
                             encoding="utf-8")
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "linux-reports.json")))

    def test_a_branch_that_is_not_a_track_has_nothing_to_replay(self):
        run = self.run_it(body(report="anything"), branch="tooling/catch-earlier")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("no PR body to replay", run.stdout)


def spec(cid, what, report, replaced=None):
    later = f"- [x] C02.1 **new** — the guard again.\n      Replaces: {replaced} — was: the guard.\n" if replaced else ""
    return (f"# Day\n\n## Acceptance criteria\n- [x] {cid} **hold** — the guard holds.\n"
            f"      broken: {what} → {report}\n{later}")


class EarlierDaysTest(Scratch):
    """An earlier Day's in-force break is checked on every branch: its find statically, its run when
    the change touches it. #184 re-recorded ten whose finds had gone stale unseen."""

    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.dir, "specs", "breaks"))
        self.day(find="ok = True")
        subprocess.run(["git", "add", "-A"], cwd=self.dir, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base"],
                       cwd=self.dir, check=True)

    def day(self, find, report="AssertionError: the guard is off", replaced=None):
        entry = {"what": "the guard off", "file": "guard.py", "find": find, "replace": "ok = False", "command": CHECK}
        self.write("specs/breaks/day-01.json", json.dumps([entry]))
        self.write("specs/day-01-guard.md", spec("C01.1", "the guard off", report))
        if replaced:
            self.write("specs/day-02-again.md", spec("C02.2", "none", "a reader", replaced=replaced))

    def run_branch(self, branch="tooling/catch-earlier"):
        return subprocess.run([sys.executable, SCRIPT, "--branch", branch, "--base", "HEAD"], cwd=self.dir,
                              capture_output=True, text=True, encoding="utf-8")

    def test_a_stale_find_fails_and_names_what_to_re_record(self):
        self.write("guard.py", "ok = True  # the guard\nok = True\n")
        run = self.run_branch()
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("no longer applies: the guard off (C01.1): the find occurs 2 times in guard.py: re-record it "
                      "with a find that occurs once at Day 01's close and here, python tooling/breaks/break.py --record "
                      "specs/breaks/day-01.json --what 'the guard off' --file guard.py --find <text> --replace <text> -- ",
                      run.stdout)
        self.assertIn(", or pin it where it last applied, python tooling/breaks/break.py --retire specs/breaks/day-01.json "
                      "--what 'the guard off'; then python tooling/breaks/break-lines.py --spec specs/day-01-guard.md",
                      run.stdout)
        self.assertIn("0 of 1 earlier Days' breaks still apply", run.stdout)

    def test_a_find_of_two_lines_applies_on_a_crlf_checkout(self):
        # #374 G10: a find typed with LF was counted in a CRLF file's raw bytes, 0 times; break.py converts it.
        self.day(find="a = 1\nok = True")
        with open(os.path.join(self.dir, "guard.py"), "wb") as f:
            f.write(b"a = 1\r\nok = True\r\n")
        subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=self.dir, check=True)
        subprocess.run(["git", "add", "-A"], cwd=self.dir, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "crlf"],
                       cwd=self.dir, check=True)
        run = self.run_branch()
        self.assertTrue("1 of 1 earlier Days' breaks still apply" in run.stdout,
                        "a find of two lines is stale on a CRLF checkout")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_a_replaced_criterion_s_break_is_not_checked(self):
        self.day(find="gone", replaced="C01.1")
        run = self.run_branch()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("0 of 0 earlier Days' breaks still apply", run.stdout)

    def test_the_break_runs_only_when_the_change_touches_its_file(self):
        self.day(find="ok = True", report="something else")
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "report"],
                       cwd=self.dir, check=True)
        run = self.run_branch()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("applies: the guard off (C01.1)", run.stdout)
        self.assertIn("1 of 1 earlier Days' breaks still apply, 0 run", run.stdout)
        self.write("guard.py", "ok = True\n\n")
        run = self.run_branch()
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("differs: the guard off (C01.1): recorded 'something else', "
                      "replayed 'AssertionError: the guard is off'", run.stdout)

    def test_an_earlier_day_s_report_linux_words_otherwise_is_saved_for_the_record(self):
        # #198 re-recorded a Day 10 break on a tooling/ branch: Linux replayed three of its Day's breaks
        # otherwise, and the run kept no file for break.py --take-reports.
        self.day(find="ok = True", report="AssertionError: the guard is off (Windows)")
        self.write("guard.py", "ok = True\n\n")
        run = subprocess.run([sys.executable, SCRIPT, "--branch", "tooling/catch-earlier", "--base", "HEAD",
                              "--reports", "linux-reports.json"], cwd=self.dir, capture_output=True, text=True,
                             encoding="utf-8", env=dict(os.environ, GITHUB_RUN_ID="77"))
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("replayed 'AssertionError: the guard is off'; saved for break.py --take-reports, and change "
                      "its broken: line in specs/day-01-guard.md to match", run.stdout)
        self.assertIn("gh run download 77 -n linux-reports", run.stdout)
        with open(os.path.join(self.dir, "linux-reports.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), [{"manifest": "specs/breaks/day-01.json", "what": "the guard off",
                                             "report": "AssertionError: the guard is off"}])

    def moved(self, files, entry, moves, splits=()):
        """Day 01's break recorded as entry, the files written and the path map naming the moves and the
        splits, all in the base commit: the move has merged."""
        for path, text in files.items():
            os.makedirs(os.path.join(self.dir, os.path.dirname(path)), exist_ok=True)
            self.write(path, text)
        os.makedirs(os.path.join(self.dir, "tooling"), exist_ok=True)
        pairs = lambda items: [{"from": f, "to": t, "pr": 1} for f, t in items]  # noqa: E731
        self.write("tooling/path-map.json", json.dumps({"moves": pairs(moves), "splits": pairs(splits)}))
        self.write("specs/breaks/day-01.json", json.dumps([entry]))
        subprocess.run(["git", "add", "-A"], cwd=self.dir, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "moved"],
                       cwd=self.dir, check=True)

    def earlier(self, run):
        """(what became of it, its label) per earlier Day's break line: the rest of a line can name a path of
        this machine."""
        return [tuple(line.split(": ")[:2]) for line in run.stdout.splitlines() if not line.startswith("track-breaks:")]

    def test_an_earlier_break_whose_file_moved_per_the_map_applies(self):
        os.makedirs(os.path.join(self.dir, "driver"))
        os.replace(os.path.join(self.dir, "guard.py"), os.path.join(self.dir, "driver", "guard.py"))
        entry = {"what": "the guard off", "file": "guard.py", "find": "ok = True", "replace": "ok = False",
                 "command": CHECK}
        self.moved({}, entry, [("guard.py", "driver/guard.py")])
        run = self.run_branch()
        self.assertEqual(self.earlier(run), [("applies", "the guard off (C01.1)")])
        self.assertEqual(run.returncode, 0)

    def test_an_earlier_freeze_whose_paths_moved_is_left_to_invariants(self):
        os.makedirs(os.path.join(self.dir, "driver"))
        os.replace(os.path.join(self.dir, "guard.py"), os.path.join(self.dir, "driver", "guard.py"))
        entry = {"what": "the guard off", "file": "guard.py", "find": "ok = True", "replace": "ok = False",
                 "command": ["git", "-c", "core.safecrlf=false", "diff", "--exit-code", "abc1234", "--", "guard.py"]}
        self.moved({}, entry, [("guard.py", "driver/guard.py")])
        run = self.run_branch()
        self.assertEqual(self.earlier(run), [("moved", "the guard off (C01.1)")])
        self.assertTrue("moved: the guard off (C01.1): its paths moved (guard.py -> driver/guard.py); invariants.py "
                        "holds the freeze on the new paths" in run.stdout.splitlines(), "the moved line words otherwise")
        self.assertEqual(run.returncode, 0)

    def test_an_earlier_break_whose_test_moved_runs_when_its_moved_test_changes(self):
        test = ("import unittest\n\n\nclass GuardTest(unittest.TestCase):\n    def test_on(self):\n"
                "        if 'False' in open('guard.py').read():\n            self.fail('the guard is off')\n")
        entry = {"what": "the guard off", "file": "guard.py", "find": "ok = True", "replace": "ok = False",
                 "command": [sys.executable, "-m", "unittest", "tests.test_x.GuardTest.test_on"]}
        self.moved({"driver/tests/test_x.py": test}, entry, [("tests/test_x.py", "driver/tests/test_x.py")])
        self.write("driver/tests/test_x.py", test + "# edited\n")
        run = self.run_branch()
        self.assertEqual(self.earlier(run), [("replays", "the guard off (C01.1)")])

    def split(self, files, splits, command=CHECK):
        """Day 01's break on guard.py, after a split that left guard.py without "ok = True" unless files
        give it back: the split has merged."""
        entry = {"what": "the guard off", "file": "guard.py", "find": "ok = True", "replace": "ok = False",
                 "command": command}
        self.moved({"guard.py": "ok = 1\n", **files}, entry, [], splits)

    def test_an_earlier_break_whose_text_was_split_out_applies(self):
        self.split({"driver/guard.py": "ok = True\n"}, [("guard.py", "driver/guard.py")])
        run = self.run_branch()
        self.assertEqual(self.earlier(run), [("applies", "the guard off (C01.1)")])
        self.assertEqual(run.returncode, 0)

    def test_a_split_break_runs_when_its_new_file_changes(self):
        reads_new = [sys.executable, "-c", "import sys; t = open('driver/guard.py').read(); "
                     "sys.exit('AssertionError: the guard is off') if 'False' in t else None"]
        self.split({"driver/guard.py": "ok = True\n"}, [("guard.py", "driver/guard.py")], command=reads_new)
        self.write("driver/guard.py", "ok = True\n\n")
        run = self.run_branch()
        self.assertEqual(self.earlier(run), [("replays", "the guard off (C01.1)")])
        self.assertEqual(run.returncode, 0)

    def test_a_text_split_into_two_files_is_not_guessed(self):
        self.split({"a.py": "ok = True\n", "b.py": "ok = True\n"}, [("guard.py", "a.py"), ("guard.py", "b.py")])
        run = self.run_branch()
        self.assertEqual(self.earlier(run), [("no longer applies", "the guard off (C01.1)")])
        self.assertEqual(run.returncode, 1)

    def test_a_split_that_names_no_file_is_said_not_raised(self):
        self.split({}, [("guard.py", "driver/gone.py")])
        run = self.run_branch()
        self.assertEqual(self.earlier(run), [("no longer applies", "the guard off (C01.1)")])
        self.assertEqual(run.returncode, 1)

    def test_a_text_still_in_its_file_is_not_followed(self):
        # read in guard.py, a change to the split's file alone does not make it run
        self.split({"guard.py": "ok = True\n", "driver/guard.py": "ok = True\n"}, [("guard.py", "driver/guard.py")])
        self.write("driver/guard.py", "ok = True\n\n")
        run = self.run_branch()
        self.assertEqual(self.earlier(run), [("applies", "the guard off (C01.1)")])
        self.assertEqual(run.returncode, 0)

    def test_a_file_split_twice_is_followed(self):
        self.split({"mid.py": "x = 1\n", "driver/guard.py": "ok = True\n"},
                   [("guard.py", "mid.py"), ("mid.py", "driver/guard.py")])
        run = self.run_branch()
        self.assertEqual(self.earlier(run), [("applies", "the guard off (C01.1)")])
        self.assertEqual(run.returncode, 0)

    def test_the_branch_s_own_day_is_left_to_its_close(self):
        self.write("guard.py", "ok = True  # the guard\nok = True\n")
        run = self.run_branch(branch="day-01/close-the-day")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("0 of 0 earlier Days' breaks", run.stdout)


class WorkflowTest(unittest.TestCase):
    def test_a_pull_request_and_an_edit_of_its_body_replay_the_track_s_breaks(self):
        import yaml
        path = os.path.join(os.path.dirname(SCRIPT), "..", "..", ".github", "workflows", "track-breaks.yml")
        with open(path, encoding="utf-8") as f:
            workflow = yaml.safe_load(f)
        triggers = workflow.get("on", workflow.get(True))  # YAML 1.1 reads the key `on` as true
        self.assertIn("edited", triggers["pull_request"]["types"])
        [step] = [s for s in workflow["jobs"]["track-breaks"]["steps"] if s.get("name") == "Replay the track's breaks"]
        self.assertEqual(step["run"], 'python tooling/breaks/track-breaks.py --branch "$BRANCH" --pr "$PR" --base HEAD^1 '
                                      "--reports linux-reports.json")
        # the saved reports survive the failed step, for break.py --take-reports
        [keep] = [s for s in workflow["jobs"]["track-breaks"]["steps"] if s.get("uses", "").startswith("actions/upload")]
        self.assertEqual((keep["with"]["path"], keep["with"]["name"]), ("linux-reports.json", "linux-reports"))
        self.assertIn("failure()", keep["if"])
        self.assertEqual(step["env"]["BRANCH"], "${{ github.head_ref }}")
        # HEAD^1, main's side of the merge commit, and the older commits an earlier Day's break checks
        # against (C10.31's 495bf69: "bad revision" at depth 2, in #198) are there with all of history.
        [checkout] = [s for s in workflow["jobs"]["track-breaks"]["steps"] if s.get("uses", "").startswith("actions/checkout")]
        self.assertEqual(checkout["with"]["fetch-depth"], 0)


if __name__ == "__main__":
    unittest.main()
