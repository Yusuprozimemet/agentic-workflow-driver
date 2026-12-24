"""tooling/path_map.py reads an old path at its new place, only where the commit read holds the move.

Each test gives the module a list of moves and what a commit holds, as its readers do, and checks
the path, test name or freeze it gives back.

    python tooling/tests/test_path_map.py
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import path_map  # noqa: E402

FREEZE = ["git", "-c", "core.safecrlf=false", "diff", "--exit-code", "97688d5", "--", "hooks", "driver/a.py"]


def holding(*paths):
    """What a commit holding these files has: each file and every folder above it."""
    there = set()
    for path in paths:
        parts = path.split("/")
        there |= {"/".join(parts[:i]) for i in range(1, len(parts) + 1)}
    return there.__contains__


class PathMapTest(unittest.TestCase):
    def test_an_old_path_missing_with_its_new_one_present_is_translated(self):
        moves = path_map.parse('{"moves": [{"from": "tests/test_x.py", "to": "driver/tests/test_x.py", "pr": 9}]}')
        self.assertEqual(moves, [("tests/test_x.py", "driver/tests/test_x.py")])
        self.assertEqual(path_map.translate("tests/test_x.py", moves, holding("driver/tests/test_x.py")),
                         "driver/tests/test_x.py")
        # neither end there: the commit is older than the file, and the path stays as written
        self.assertEqual(path_map.translate("tests/test_x.py", moves, holding()), "tests/test_x.py")

    def test_an_old_path_still_present_is_left_as_it_is(self):
        moves = [("tests/test_x.py", "driver/tests/test_x.py")]
        both = holding("tests/test_x.py", "driver/tests/test_x.py")
        self.assertEqual(path_map.translate("tests/test_x.py", moves, both), "tests/test_x.py")

    def test_a_path_moved_twice_is_followed_to_the_place_the_commit_holds(self):
        # scripts/ became a flat tooling/ (#338), then tooling/ split into categories (#339). The flat path is
        # written in two pieces: #339's rewrite of moved paths turned it into the new one and emptied this test.
        moves = [("scripts/break.py", "tooling/" + "break.py"), ("tooling/" + "break.py", "tooling/breaks/break.py")]
        self.assertEqual(path_map.translate("scripts/break.py", moves, holding("tooling/breaks/break.py")),
                         "tooling/breaks/break.py")
        # a commit between the two moves still reads the first one's place
        self.assertEqual(path_map.translate("scripts/break.py", moves, holding("tooling/" + "break.py")), "tooling/" + "break.py")
        self.assertEqual(path_map.translate_arg("scripts/break.py", moves, holding("tooling/breaks/break.py")),
                         "tooling/breaks/break.py")
        # a map that loops ends where it started, holding nothing new
        self.assertEqual(path_map.translate("a.py", [("a.py", "b.py"), ("b.py", "a.py")], holding()), "a.py")

    def test_a_path_under_a_moved_directory_moves_with_it_and_the_longest_from_wins(self):
        moves = [("hooks", "driver/hooks"), ("hooks/guard.py", "driver/guards/guard.py")]
        after = holding("driver/hooks/log.py", "driver/guards/guard.py")
        self.assertEqual(path_map.target("hooks/log.py", moves), "driver/hooks/log.py")
        self.assertEqual(path_map.target("hooks/guard.py", moves), "driver/guards/guard.py")
        self.assertEqual(path_map.target("hooksmith.py", moves), None)
        self.assertEqual(path_map.translate("hooks/guard.py", moves, after), "driver/guards/guard.py")
        self.assertEqual(path_map.translate("hooks", moves, after), "driver/hooks")

    def test_a_dotted_test_name_is_translated_with_its_class_and_test_kept(self):
        moves = [("tests/test_x.py", "driver/tests/test_x.py")]
        after = holding("driver/tests/test_x.py")
        self.assertEqual(path_map.translate_arg("tests.test_x.Cls.test_y", moves, after),
                         "driver.tests.test_x.Cls.test_y")
        self.assertEqual(path_map.translate_arg("tests.test_x", moves, after), "driver.tests.test_x")
        self.assertEqual(path_map.translate_arg("tests.test_z.Cls.test_y", moves, after), "tests.test_z.Cls.test_y")
        entry = {"what": "w", "file": "tests/test_x.py", "find": "a", "replace": "b",
                 "command": ["python", "-m", "unittest", "tests.test_x.Cls.test_y"]}
        moved = path_map.translate_entry(entry, moves, after)
        self.assertEqual(list(moved), list(entry))  # the same keys in the same order: the replay hashes it
        self.assertEqual((moved["file"], moved["command"][-1]), ("driver/tests/test_x.py", "driver.tests.test_x.Cls.test_y"))
        self.assertEqual(entry["file"], "tests/test_x.py")  # a copy, not the entry itself

    def test_a_freeze_command_is_not_translated_and_names_its_moved_paths(self):
        moves = [("hooks", "driver/hooks")]
        after = holding("driver/hooks/guard.py", "driver/a.py")
        entry = {"what": "w", "file": "driver/a.py", "find": "a", "replace": "b", "command": FREEZE}
        self.assertEqual(path_map.freeze_paths(FREEZE), ["hooks", "driver/a.py"])
        self.assertEqual(path_map.freeze_paths(["python", "-m", "unittest", "tests.test_x"]), None)
        self.assertEqual(path_map.translate_entry(entry, moves, after), entry)
        self.assertEqual(path_map.moved_freeze(entry, moves, after), ["hooks -> driver/hooks"])
        self.assertEqual(path_map.moved_freeze(entry, moves, holding("hooks/guard.py", "driver/a.py")), [])
        self.assertEqual(path_map.moved_freeze(dict(entry, command=["python", "x.py"]), moves, after), [])

    def test_the_repositorys_own_map_is_well_formed(self):
        # A loop is allowed (a file moved back needs one, and translate ends it), and a path need not
        # exist: a file deleted later would turn an unrelated pull request red.
        with open(os.path.join(os.path.dirname(HERE), *path_map.MAP.split("/")), encoding="utf-8") as f:
            data = json.load(f)
        for key in ("moves", "splits"):
            self.assertIn(key, data)
            for item in data[key]:
                self.assertIsInstance(item, dict, f"{key}: {item!r}")
                self.assertEqual(sorted(item), ["from", "pr", "to"], f"{key}: {item!r}")
                for end in ("from", "to"):
                    path = item[end]
                    self.assertTrue(isinstance(path, str) and path and "\\" not in path
                                    and not path.startswith("/") and not path.endswith("/"), f"{key}: {item!r}")
                self.assertTrue(type(item["pr"]) is int, f"{key}: {item!r}")
        froms = [item["from"] for item in data["moves"]]
        self.assertEqual(sorted({p for p in froms if froms.count(p) > 1}), [], "moved twice from")
        pairs = [(item["from"], item["to"]) for item in data["splits"]]
        self.assertEqual(sorted({p for p in pairs if pairs.count(p) > 1}), [], "split twice")

    def test_a_missing_map_file_gives_no_moves(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        self.assertEqual(path_map.load(root), [])
        self.assertEqual(path_map.parse(""), [])
        self.assertEqual(path_map.parse(None), [])
        self.assertEqual(path_map.test_dirs([]), ["tests"])
        self.assertEqual(path_map.test_dirs([("tests/test_x.py", "driver/tests/test_x.py"),
                                             ("tests/test_y.py", "dashboard/tests/test_y.py"),
                                             ("tests/test_z.py", "driver/tests/test_z.py"), ("hooks", "driver/hooks")]),
                         ["tests", "dashboard/tests", "driver/tests"])
        os.makedirs(os.path.join(root, "tooling"))
        with open(os.path.join(root, *path_map.MAP.split("/")), "wb") as f:
            f.write(b'{"moves": [{"from": "tests", "to": "driver/tests", "pr": 3}]}\n')
        self.assertEqual(path_map.load(root), [("tests", "driver/tests")])
        self.assertEqual(path_map.test_dirs(path_map.load(root)), ["tests", "driver/tests"])


ENTRY = {"what": "w", "file": "a.py", "find": "ok", "replace": "no", "command": ["python", "a.py"]}


def holds(**texts):
    """count() for a commit whose files hold these texts: how many times each holds find, 0 for none."""
    return lambda path, find: texts.get(path.replace("/", "_").replace(".", "_"), "").count(find)


class SplitTest(unittest.TestCase):
    def test_a_text_split_out_once_is_read_in_its_new_file_with_its_keys_in_order(self):
        got = path_map.follow_split(ENTRY, [("a.py", "b.py")], holds(b_py="ok"))
        self.assertEqual(list(got.items()), [("what", "w"), ("file", "b.py"), ("find", "ok"), ("replace", "no"),
                                             ("command", ["python", "a.py"])])
        self.assertEqual(ENTRY["file"], "a.py")  # the entry given is not changed in place

    def test_a_split_that_comes_back_to_its_file_ends(self):
        splits = [("a.py", "b.py"), ("b.py", "a.py"), ("b.py", "c.py")]
        self.assertEqual(path_map.follow_split(ENTRY, splits, holds(c_py="ok"))["file"], "c.py")
        self.assertIs(path_map.follow_split(ENTRY, splits, holds()), ENTRY)

    def test_a_freeze_and_an_entry_with_no_file_or_find_are_unchanged(self):
        count = holds(b_py="ok")
        for entry in (dict(ENTRY, command=FREEZE), {k: v for k, v in ENTRY.items() if k != "file"},
                      {k: v for k, v in ENTRY.items() if k != "find"}):
            self.assertIs(path_map.follow_split(entry, [("a.py", "b.py")], count), entry)

    def test_a_text_its_own_file_holds_twice_is_not_followed(self):
        self.assertIs(path_map.follow_split(ENTRY, [("a.py", "b.py")], holds(a_py="ok ok", b_py="ok")), ENTRY)

    def test_a_text_its_new_file_holds_twice_is_not_followed(self):
        got = path_map.follow_split(ENTRY, [("a.py", "b.py")], holds(b_py="ok ok"))
        self.assertEqual(got["file"], "a.py")

    def test_a_file_reached_by_two_routes_counts_once(self):
        splits = [("a.py", "b.py"), ("a.py", "c.py"), ("b.py", "d.py"), ("c.py", "d.py")]
        self.assertEqual(path_map.follow_split(ENTRY, splits, holds(d_py="ok"))["file"], "d.py")
        self.assertIs(path_map.follow_split(ENTRY, splits, holds(b_py="ok", d_py="ok")), ENTRY)

    def test_a_map_with_no_splits_gives_none(self):
        self.assertEqual(path_map.parse_splits('{"moves": []}'), [])
        self.assertEqual(path_map.parse_splits(None), [])
        self.assertEqual(path_map.parse_splits('{"moves": [], "splits": [{"from": "a.py", "to": "b.py", "pr": 1}]}'),
                         [("a.py", "b.py")])
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        self.assertEqual(path_map.load_splits(root), [])


if __name__ == "__main__":
    unittest.main()
