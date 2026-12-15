"""Day 22, C22.20 and C22.21 (driver/once.py url_of, own_repository): the driver's own repository
is seen however its origin is spelled (.git, a trailing /, the host's case, ssh or scp, a user, the
path's case on github.com), and another repository is not refused. Real git folders, no box."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import once
from driver.tests.test_dry_run import git
from driver.tests.test_review_loop import same

HOME = "https://github.com/o/r"


class OwnRepositoryUrlTest(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        self.home, self.project = root / "home", root / "project"
        for folder, url in ((self.home, HOME), (self.project, HOME)):
            folder.mkdir()
            git(folder, "init")
            git(folder, "remote", "add", "origin", url)

    def own(self, urls):
        # The project's origin set to each URL in turn, and own_repository read for each.
        found = []
        for url in urls:
            git(self.project, "remote", "set-url", "origin", url)
            found.append(once.own_repository(str(self.home), str(self.project)))
        return tuple(found)

    def test_same_repository_spelled_differently(self):
        # C22.20
        urls = (
            "https://github.com/o/r.git",
            "https://github.com/o/r/",
            "https://GitHub.com/o/r",
            "git@github.com:o/r.git",
            "ssh://git@github.com/o/r.git",
            "https://user@github.com/o/r",
            "https://github.com/O/R",
        )
        same(self, self.own(urls), (True,) * 7)

    def test_other_repository_not_refused(self):
        # C22.21
        urls = (
            "https://github.com/o/r2",
            "https://github.com/p/r",
            "https://gitlab.com/o/r",
            "git@github.com:o/r2.git",
            "https://github.com/o/r.git.bak",
        )
        same(self, self.own(urls), (False,) * 5)


if __name__ == "__main__":
    unittest.main()
