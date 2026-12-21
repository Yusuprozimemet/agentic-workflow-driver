"""Day 25 Track D: boxed, the project's `spec-drift.py` runs on a copy inside the box, the project
mounted read-only, and its cache is kept between reads in the state folder (C25.16)."""

import importlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.fake_docker import docker_box_runs, fake_docker
from driver.tests.test_box_drift import COMMAND, mounts, same, secrets_in
from driver.tests.test_box_git import SPEC_DRIFT_LINE, planted
from driver.tests.test_dry_run import SCRIPT_TEMPLATE, drift_of, git
from driver.tests.test_once import DASHED
from driver.tests.test_tree import behind

# Put after SCRIPT_TEMPLATE: the script writes into its --cache file what it found there and a
# number of its own run, and appends the same line to found.jsonl in the test's root, which outlives
# the temporary folder the cache is in.
CACHE = """
import os
import time

found = None
if os.path.exists(args.cache):
    with open(args.cache, "rb") as f:
        found = f.read().decode("utf-8")
mark = json.dumps({"found": found, "n": time.time_ns()})
with open(args.cache, "wb") as f:
    f.write(mark.encode("utf-8"))
with open(__FOUND__, "ab") as f:
    f.write(mark.encode("utf-8") + b"\\n")
"""
# Put before CACHE: a script that exits 3 when it is given a cache.
EXIT_ON_CACHE = """
import os
import sys

if os.path.exists(args.cache):
    sys.exit(3)
"""
# Put after SCRIPT_TEMPLATE: a script that deletes the cache it was given and writes none.
DELETE_CACHE = """
import os

if os.path.exists(args.cache):
    os.remove(args.cache)
"""
HAND = b"a cache put here by hand\n"


def script_of(root, *parts):
    # SCRIPT_TEMPLATE, which writes the drift, then each part with the test's paths in place.
    text = SCRIPT_TEMPLATE.format(drift=json.dumps(drift_of(DASHED)))
    for part in parts:
        text += part
    text = text.replace("__PLANTED__", repr((root / "planted.txt").as_posix()))
    return text.replace("__FOUND__", repr((root / "found.jsonl").as_posix()))


def commit_script(project, text):
    # Committed, so the tree stays clean; a script the checkout already holds commits nothing new.
    (project / "scripts" / "spec-drift.py").write_bytes(text.encode("utf-8"))
    git(project, "commit", "--allow-empty", "-am", "spec-drift.py replaced")


def found_lines(root):
    # The lines the runs appended to found.jsonl, raw, in order; none when none ran.
    path = Path(root) / "found.jsonl"
    if not path.exists():
        return []
    return path.read_bytes().decode("utf-8").splitlines()


def found_of(line):
    return json.loads(line)["found"]


def sh_runs(folder):
    # The boxed runs whose command after img:1 starts with sh, in order.
    return [
        args
        for args in docker_box_runs(folder)
        if "img:1" in args and args[args.index("img:1") + 1 :][:1] == ["sh"]
    ]


def read_only(args):
    # Whether the run's one /work mount, as given, ends `,target=/work,readonly`.
    texts = [arg for arg in args if ",target=/work" in arg]
    return len(texts) == 1 and texts[0].endswith(",target=/work,readonly")


def kept_bytes(state):
    path = Path(state) / "drift-cache.json"
    return path.read_bytes() if path.exists() else None


class DriftCopyTest(unittest.TestCase):
    def scratch(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        return Path(root)

    def setting(self, *parts):
        # A checkout whose committed spec-drift.py is SCRIPT_TEMPLATE and the parts, the fake
        # docker, the secrets, a home and a state folder: (root, project, docker, secrets, home, state).
        root = self.scratch()
        project = behind(root)
        commit_script(project, script_of(root, *parts))
        (root / "docker").mkdir()
        docker = fake_docker(root / "docker")
        secrets = secrets_in(root)
        (root / "home").mkdir()
        (root / "state").mkdir()
        return root, project, docker, secrets, root / "home", root / "state"

    def test_read_on_a_copy_with_the_cache_kept(self):
        # C25.16: two boxed reads with a state folder each run the sh form on a read-only /work;
        # the second finds the cache the first wrote, and the second's is the one kept.
        boxgit = importlib.import_module("driver.boxgit")
        preflight = importlib.import_module("driver.preflight")
        root, project, docker, secrets, home, state = self.setting(SPEC_DRIFT_LINE, CACHE)
        with boxgit.held(docker, "img:1", str(secrets), str(project), str(home), state=state):
            first = preflight.run_drift(project)
            second = preflight.run_drift(project)
        runs = sh_runs(root / "docker")
        found = found_lines(root)
        # Each part a bool or a count, so unittest prints the whole tuple and no path.
        two = len(runs) == 2
        self.assertEqual(
            (
                first == (drift_of(DASHED), None),
                second == (drift_of(DASHED), None),
                len(runs),
                two and all(args[args.index("img:1") + 1 :] == COMMAND for args in runs),
                two and all([t for t, _ in mounts(args)] == ["/work", "/out"] for args in runs),
                two
                and all(
                    any(t == "/work" and same(s) == same(project) for t, s in mounts(args))
                    for args in runs
                ),
                two and all(read_only(args) for args in runs),
                [line for line in planted(root) if line.startswith("spec-drift ")]
                == ["spec-drift box", "spec-drift box"],
                len(found),
                len(found) == 2 and found_of(found[0]) is None,
                len(found) == 2 and found_of(found[1]) == found[0],
                len(found) == 2 and kept_bytes(state) == found[1].encode("utf-8"),
            ),
            (True, True, 2, True, True, True, True, True, 2, True, True, True),
        )

    def test_a_bad_cache_is_dropped(self):
        # C25.16: a read that fails with a kept cache runs once more with none, and its cache is
        # kept; a read that fails without one leaves no kept file and today's line.
        boxgit = importlib.import_module("driver.boxgit")
        preflight = importlib.import_module("driver.preflight")
        root, project, docker, secrets, home, state = self.setting(CACHE)
        with boxgit.held(docker, "img:1", str(secrets), str(project), str(home), state=state):
            first = preflight.run_drift(project)
            kept_first = kept_bytes(state) is not None
            commit_script(project, script_of(root, EXIT_ON_CACHE, CACHE))
            before = len(sh_runs(root / "docker"))
            again = preflight.run_drift(project)
            runs = len(sh_runs(root / "docker")) - before
            found = found_lines(root)
            kept_new = bool(found) and kept_bytes(state) == found[-1].encode("utf-8")
            commit_script(project, "import sys\nsys.exit(3)\n")
            failed = preflight.run_drift(project)
        self.assertEqual(
            (
                first == (drift_of(DASHED), None),
                kept_first,
                again == (drift_of(DASHED), None),
                runs,
                len(found),
                kept_new,
                failed == (None, "cannot read the project: scripts/spec-drift.py exited 3"),
                kept_bytes(state) is None,
            ),
            (True, True, True, 2, 2, True, True, True),
        )

    def test_failures_keep_their_lines(self):
        # C25.16: a script that writes no JSON keeps today's line and leaves no kept file; one that
        # leaves --cache as it found it has that cache kept, bytes as they were (the host does not
        # tell it from a cache the script rewrote); one that deletes the cache it was given and
        # writes none keeps none.
        boxgit = importlib.import_module("driver.boxgit")
        preflight = importlib.import_module("driver.preflight")
        root, project, docker, secrets, home, state = self.setting()
        kept = state / "drift-cache.json"
        with boxgit.held(docker, "img:1", str(secrets), str(project), str(home), state=state):
            kept.write_bytes(HAND)
            commit_script(project, "pass\n")
            no_json = preflight.run_drift(project)
            left = kept_bytes(state) is None
            kept.write_bytes(HAND)
            commit_script(project, script_of(root))
            untouched = preflight.run_drift(project)
            untouched_kept = kept_bytes(state) == HAND
            commit_script(project, script_of(root, DELETE_CACHE))
            deleted = preflight.run_drift(project)
            gone = kept_bytes(state) is None
        self.assertEqual(
            (
                no_json == (None, "cannot read the project: scripts/spec-drift.py wrote no JSON"),
                left,
                untouched == (drift_of(DASHED), None),
                untouched_kept,
                deleted == (drift_of(DASHED), None),
                gone,
                len(sh_runs(root / "docker")),
            ),
            (True, True, True, True, True, True, 4),
        )

    def test_no_state_keeps_no_cache(self):
        # C25.16: boxed with no state folder no cache is kept, and a script that writes no
        # cache.json leaves no kept file, with a state folder or without.
        boxgit = importlib.import_module("driver.boxgit")
        preflight = importlib.import_module("driver.preflight")
        root, project, docker, secrets, home, state = self.setting(CACHE)
        with boxgit.held(docker, "img:1", str(secrets), str(project), str(home)):
            first = preflight.run_drift(project)
            second = preflight.run_drift(project)
            found = found_lines(root)
            commit_script(project, script_of(root))
            plain = preflight.run_drift(project)
        with boxgit.held(docker, "img:1", str(secrets), str(project), str(home), state=state):
            stated = preflight.run_drift(project)
        self.assertEqual(
            (
                first == (drift_of(DASHED), None),
                second == (drift_of(DASHED), None),
                [found_of(line) for line in found],
                plain == (drift_of(DASHED), None),
                stated == (drift_of(DASHED), None),
                sorted(str(p.relative_to(root)) for p in root.rglob("drift-cache.json")),
                len(sh_runs(root / "docker")),
            ),
            (True, True, [None, None], True, True, [], 4),
        )


if __name__ == "__main__":
    unittest.main()
