"""tooling/README.md indexes every script under the folder it sits in, and only the held tests stay
beside the commands. The dashboard's build has its own index and layout test (dashboard/tests/test_build_layout.py).

    python tooling/tests/test_scripts_layout.py
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(HERE, "README.md")

# Each heading of the index, in order, and the folder of tooling/ its scripts sit in ("" for tooling/ itself).
CONCERNS = [
    ("Starting: `start/`", "start"),
    ("Gates on a pull request: `gates/`", "gates"),
    ("Seen red and breaks on purpose: `breaks/`", "breaks"),
    ("The close: `close/`", "close"),
    ("Agents with cases: `agents/`", "agents"),
    ("Counts from outside git: `counts/`", "counts"),
    ("Guards on a session: `guards/`", "guards"),
    ("Beside the folders", ""),
]
FOLDERS = dict(CONCERNS)

HELD = {
    "start": ["test_setup_check.py"],  # Day 10's break record runs it beside setup-check.py (C10.29)
    "": ["test_token_usage.py"],  # frozen by C16.19, a hold in force: it reads the repository as its folder's parent
}


def readme_rows():
    """(heading, name) for each table row of tooling/README.md, and the ## headings in order."""
    rows, headings, heading = [], [], None
    with open(README, encoding="utf-8") as f:
        for line in f:
            if line.startswith("## "):
                heading = line[3:].strip()
                headings.append(heading)
                continue
            cell = re.match(r"\|\s*`([^`]+\.py)`\s*\|", line)
            if cell:
                rows.append((heading, cell.group(1)))
    return rows, headings


def listed(folder, tests=False):
    """The .py files of tooling/<folder>: the commands, or with tests the test files."""
    path = os.path.join(HERE, folder)
    return sorted(n for n in os.listdir(path) if n.endswith(".py") and n.startswith("test_") == tests)


class ScriptsLayoutTest(unittest.TestCase):
    def test_the_index_names_every_script_once_under_its_folder(self):
        self.assertTrue(os.path.isfile(README), "tooling/README.md is missing")
        rows = readme_rows()[0]
        names = [name for _, name in rows]
        self.assertEqual(sorted({n for n in names if names.count(n) > 1}), [], "named more than once")
        # The guards have their own index (tooling/guards/README.md): their section names no script.
        for heading, folder in CONCERNS:
            if folder == "guards":
                continue
            here = [n for n in listed(folder) if n != "__init__.py"]
            indexed = sorted(name for h, name in rows if h == heading)
            self.assertEqual(sorted(set(here) - set(indexed)), [], f"scripts in tooling/{folder} the index lacks")
            self.assertEqual(sorted(set(indexed) - set(here)), [], f"named under {heading} but not in tooling/{folder}")

    def test_every_script_sits_under_a_concern(self):
        self.assertTrue(os.path.isfile(README), "tooling/README.md is missing")
        rows, headings = readme_rows()
        concerns = [h for h, _ in CONCERNS]
        # The differences, not the two lists: unittest shortens a long list, and break.py refuses such a report.
        self.assertEqual([h for h in headings if h not in concerns], [], "headings that are no concern")
        self.assertEqual([c for c in concerns if c not in headings], [], "concerns with no heading")
        self.assertEqual([concerns.index(h) for h in headings], list(range(len(concerns))), "the concerns' order")
        self.assertEqual(sorted(name for heading, name in rows if heading not in concerns), [])
        # every folder of tooling/ is a concern's: a new folder needs a heading
        folders = sorted(n for n in os.listdir(HERE) if os.path.isdir(os.path.join(HERE, n)) and n not in ("tests", "__pycache__"))
        self.assertEqual(folders, sorted(f for f in FOLDERS.values() if f))

    def test_only_the_held_tests_stay_beside_the_commands(self):
        for folder in FOLDERS.values():
            self.assertEqual(listed(folder, tests=True), HELD.get(folder, []), f"tooling/{folder}")
        tests = os.path.join(HERE, "tests")
        self.assertTrue(any(n.startswith("test_") and n.endswith(".py") for n in os.listdir(tests)))
        # A package would shadow the driver's tests/, and a script here would have no station and no index row.
        self.assertEqual(sorted(n for n in os.listdir(tests) if n.endswith(".py") and not n.startswith("test_")), [])
        # the tests of a folder's scripts sit in the folder of tests by the same name
        sub = sorted(n for n in os.listdir(tests) if os.path.isdir(os.path.join(tests, n)) and n != "__pycache__")
        self.assertEqual([n for n in sub if n not in FOLDERS.values()], [], "test folders with no folder of scripts")

    def test_the_dashboards_build_is_not_beside_the_commands(self):
        beside = sorted(n for n in os.listdir(HERE) if re.fullmatch(r"spec_drift_\w+\.py|spec-drift\.py", n))
        self.assertEqual(beside[:1], [], "the dashboard's build is in dashboard/build/")
        self.assertFalse(os.path.exists(os.path.join(HERE, "pipeline")), "the pipeline is in dashboard/build/")


if __name__ == "__main__":
    unittest.main()
