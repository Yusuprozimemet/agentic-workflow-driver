"""Day 22, C22.16 and C22.17 (driver/hooks/guard.py names_folder): in the box the driver's folder is
/driver, so a project's own driver folders pass the guard, and the driver's folder is still refused."""

import importlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.test_review_loop import same

# The hook is a script beside its own helpers: it is loaded as the hook runs, from driver/hooks.
HOOKS = str(ROOT / "driver" / "hooks")
if HOOKS not in sys.path:
    sys.path.insert(0, HOOKS)
guard = importlib.import_module("guard")


class GuardBoxFolderTest(unittest.TestCase):
    def test_project_driver_folders_pass(self):
        # C22.16: a folder named driver inside the project, or in the home folder, is not /driver.
        cases = (
            "pytest tests/driver/test_x.py",
            "cd src/driver",
            "ls ./driver",
            "cat my/driver/a.py",
            "ls ~/driver",
        )
        found = tuple(guard.names_folder("/driver", c) for c in cases)
        same(self, found, (False,) * 5)

    def test_box_driver_folder_refused(self):
        # C22.17: /driver itself, in any of the ways a command can name it.
        cases = (
            "cat /driver/hooks/guard.py",
            "ls /driver",
            "cd /driver && ls",
            "x=/driver/rules",
            'cat "/driver/state"',
            "ls '/driver'",
            "a;cat /driver/x",
            "ls\t/driver",
            "ls \\driver\\hooks",
        )
        found = tuple(guard.names_folder("/driver", c) for c in cases)
        same(self, found, (True,) * 9)


if __name__ == "__main__":
    unittest.main()
