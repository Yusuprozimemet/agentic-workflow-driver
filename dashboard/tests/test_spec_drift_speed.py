"""What keeps spec-drift.py fast: the cache's parts outlive an edit to a file that does not make
them, and a file is read once however many merges hold it."""

import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
SCRIPTS = os.path.join(ROOT, "dashboard", "build")
sys.path.insert(0, SCRIPTS)
import pipeline  # importing it puts the pipeline's three folders on the path


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


specs = load("spec_drift_specs", pipeline.path("spec_drift_specs.py"))
metrics = load("spec_drift_metrics", pipeline.path("spec_drift_metrics.py"))

PARTS = {
    "git": {"ls-tree\0abc": "plan.md\n"},
    "code": {"abc": {"load_cache": {"dashboard/build/spec-drift.py": 2}}},
    "flags": {"abc": {"asked": ["--out"], "found": ["--out"]}},
    "comments": {"abc": "abc:run-steps.py:7:# Day 3\n"},
}


class CacheKeptTest(unittest.TestCase):
    """load_cache on a copy of the script's files, one of them edited between two runs."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        shutil.copy(os.path.join(SCRIPTS, "spec-drift.py"), self.dir)
        shutil.copytree(
            pipeline.HERE,
            os.path.join(self.dir, "pipeline"),
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        self.drift = load("spec_drift_copy", os.path.join(self.dir, "spec-drift.py"))
        self.addCleanup(lambda: self.dir in sys.path and sys.path.remove(self.dir))
        self.addCleanup(self.drift.CACHE.clear)
        self.cache = os.path.join(self.dir, "cache.json")
        self.drift.load_cache(self.cache)
        self.drift.CACHE.update(json.loads(json.dumps(PARTS)))
        self.drift.save_cache(self.cache)

    def kept_after_editing(self, name):
        # a module by its place in dashboard/build/pipeline/, the script itself beside the folder
        rel = (
            os.path.relpath(pipeline.path(name), SCRIPTS)
            if name.startswith("spec_drift_")
            else name
        )
        with open(os.path.join(self.dir, rel), "ab") as f:
            f.write(b"# edited\n")
        self.drift.load_cache(self.cache)
        return sorted(part for part in PARTS if self.drift.CACHE.get(part) == PARTS[part])

    def test_an_unedited_script_keeps_every_part(self):
        self.drift.load_cache(self.cache)
        self.assertEqual({part: self.drift.CACHE.get(part) for part in PARTS}, PARTS)

    def test_an_edit_to_a_view_keeps_every_part(self):
        self.assertEqual(
            self.kept_after_editing("spec_drift_views.py"), ["code", "comments", "flags", "git"]
        )

    def test_an_edit_to_the_script_itself_keeps_every_part(self):
        self.assertEqual(
            self.kept_after_editing("spec-drift.py"), ["code", "comments", "flags", "git"]
        )

    def test_an_edit_to_the_counting_starts_the_counts_over(self):
        self.assertEqual(self.kept_after_editing("spec_drift_metrics.py"), ["comments", "git"])

    def test_an_edit_to_the_patterns_starts_the_counts_over(self):
        self.assertEqual(self.kept_after_editing("spec_drift_common.py"), ["comments", "git"])

    def test_an_edit_to_the_hand_offs_starts_their_grep_over(self):
        self.assertEqual(
            self.kept_after_editing("spec_drift_handoffs.py"), ["code", "flags", "git"]
        )

    def test_an_edit_to_the_git_reader_starts_every_part_over(self):
        self.assertEqual(self.kept_after_editing("spec_drift_git.py"), [])

    def test_a_cache_written_before_the_parts_starts_over(self):
        with open(self.cache, "w", encoding="utf-8") as f:
            json.dump(dict(PARTS, version="0" * 64), f)
        self.drift.load_cache(self.cache)
        self.assertEqual([part for part in PARTS if part in self.drift.CACHE], [])

    def test_every_part_the_script_fills_is_one_load_cache_checks(self):
        """A part with no files named would never start over: each CACHE key in the code has them."""
        import re

        used = set()
        for folder in pipeline.FOLDERS:
            for name in os.listdir(os.path.join(pipeline.HERE, folder)):
                if name.startswith("spec_drift_"):
                    with open(os.path.join(pipeline.HERE, folder, name), encoding="utf-8") as f:
                        used.update(re.findall(r'CACHE(?:\.setdefault\(|\[)"(\w+)"', f.read()))
        self.assertEqual(sorted(used), sorted(self.drift.CACHE_PARTS))


class Blobs:
    """Stands in for git cat-file: the text of each path at each commit, and how often it was asked."""

    def __init__(self, texts):
        self.texts, self.reads = texts, 0

    def read(self, sha, path):
        self.reads += 1
        return self.texts[sha][path]


CLI = "class CliTest(unittest.TestCase):\n    def test_help(self):\n        pass\n"
SLOW = '@EnabledIfSystemProperty(named = "slow", matches = "true")\nclass SlowIT {}\n'
PATHS = ("tests/test_cli.py", "src/test/java/SlowIT.java", ".github/workflows/tests.yml")
NAMED = {"CliTest.test_help", "CliTest.test_gone", "SlowIT", "Absent"}


def tree(*ids):
    return "\n".join(f"100644 blob {i}\t{p}" for i, p in zip(ids, PATHS))


class ReadOnceTest(unittest.TestCase):
    """test_state at two commits: what the second one reads again."""

    def setUp(self):
        getattr(
            specs, "BLOB_TEXTS", {}
        ).clear()  # absent before the change, which read every file each time

    def states(self, trees, texts):
        blobs = Blobs(texts)
        with mock.patch.object(specs, "at_commits", side_effect=lambda *args: trees[args[-1]]):
            return [specs.test_state(NAMED, sha, blobs) for sha in trees], blobs.reads

    def test_files_unchanged_at_the_next_commit_are_not_read_again(self):
        at = dict(zip(PATHS, (CLI, SLOW, "run: mvn -Dslow=true verify\n")))
        (first, second), reads = self.states(
            {"one": tree("a1", "b1", "c1"), "two": tree("a1", "b1", "c1")}, {"one": at, "two": at}
        )
        self.assertEqual(
            first,
            {
                "CliTest.test_help": "present",
                "CliTest.test_gone": "missing",
                "SlowIT": "present",
                "Absent": "missing",
            },
        )
        self.assertEqual(second, first)
        self.assertEqual(reads, 3)

    def test_a_changed_file_is_read_again_and_judged_as_it_is_now(self):
        at = dict(zip(PATHS, (CLI, SLOW, "run: mvn -Dslow=true verify\n")))
        now = dict(
            at,
            **{
                PATHS[0]: "class CliTest(unittest.TestCase):\n    pass\n",
                PATHS[2]: "run: mvn verify\n",
            },
        )
        (first, second), reads = self.states(
            {"one": tree("a1", "b1", "c1"), "two": tree("a2", "b1", "c2")}, {"one": at, "two": now}
        )
        self.assertEqual((first["CliTest.test_help"], first["SlowIT"]), ("present", "present"))
        self.assertEqual((second["CliTest.test_help"], second["SlowIT"]), ("missing", "skippable"))
        self.assertEqual(reads, 5)


INDEX = {"load_cache": 0, "FooService": 1}
TREES = {
    "new1": "100644 blob a1\trun.py\n100755 blob b1\tscripts/load_cache.py\n100644 blob c1\tspecs/load_cache.py\n",
    "new2": "100644 blob a1\trun.py\n100644 blob b2\tscripts/load_cache.py\n100644 blob d1\tpicture.png\n"
    "120000 blob e1\tlink.py\n160000 commit f1\tmodule\n",
}
TEXTS = {
    "a1": "load_cache()\n# load_cache in a comment\nx = load_cache, my_load_cache\n",
    "b1": "pass\n",
    "b2": "FooService()\r\n",
    "d1": "\0load_cache\n",
}


class CountedOnceTest(unittest.TestCase):
    """count_code: which commits it counts, and that a file version is read once over all of them."""

    def setUp(self):
        self.addCleanup(metrics.CACHE.clear)
        metrics.CACHE.clear()
        metrics.CACHE["code"] = {"old": {"kept": {"a.py": 1}}}
        self.read = []

    def read_blob(self, oid):
        self.read.append(oid)
        return TEXTS[oid]

    def count(self):
        with mock.patch.object(metrics, "at_commits", side_effect=lambda *args: TREES[args[-1]]):
            metrics.count_code(
                ["old", "new1", "new2", "new1"], INDEX, mock.Mock(read_blob=self.read_blob)
            )

    def test_only_the_commits_the_cache_lacks_are_counted(self):
        self.count()
        self.assertEqual(
            metrics.CACHE["code"],
            {
                "old": {"kept": {"a.py": 1}},
                "new1": {"load_cache": {"run.py": 2, "scripts/load_cache.py": 1}},
                "new2": {
                    "load_cache": {"run.py": 2, "scripts/load_cache.py": 1},
                    "FooService": {"scripts/load_cache.py": 1},
                },
            },
        )

    def test_a_binary_file_has_no_names(self):
        self.assertEqual(metrics.names_in_text(TEXTS["d1"], INDEX), {})

    def test_a_file_two_commits_share_is_read_once(self):
        self.count()
        self.assertEqual(self.read, ["a1", "b1", "b2", "d1"])


if __name__ == "__main__":
    unittest.main()
