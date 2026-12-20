"""Day 23, C23.4 and C23.5: driver.json's optional telegram, the bot's file. A key that is not an
absolute path to a file, or a file without a token or an integer chat_id, refuses the start; so does
a file a session's container could read: the secrets file, or one under the project, the state
folder or <home>/driver. Each sub-case runs --once from its own copy of the driver, as the
own-repository test does, with a --docker that does not exist, so no run reaches the real docker.
The checks compare bools and lines with the paths put back as <path> and <folder>, so a failure
message holds no absolute path and never the token."""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests.test_dry_run import drift_of
from driver.tests.test_once import DASHED, OPENED, driver_copy, once
from driver.tests.test_once_park_issues import build
from driver.tests.test_review_loop import same

TOKEN = "123456:SECRET-TOKEN-TEXT"
GOOD = {"token": TOKEN, "chat_id": 1234567}
MOUNTED = "cannot start: <path> is inside <folder>, which a session's container mounts"


def write_bot(path, data):
    # Written as bytes: on Windows, text mode would add a carriage return to the file.
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(json.dumps(data).encode("utf-8"))


class TelegramConfigTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.count = 0

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def case(self):
        # Each sub-case has its own folder, copy and project: a file left in one copy's driver/ makes
        # every later run there refuse with "the driver's repository has changes".
        self.count += 1
        folder = Path(self.root) / f"case{self.count}"
        folder.mkdir()
        copy = driver_copy(folder)
        flags = build(folder, drift=drift_of(DASHED))
        return folder, copy, flags

    def run_once(self, folder, copy, flags, telegram, **keys):
        # build wrote driver.json; the key is added to it and the file written back as bytes.
        config = folder / "driver.json"
        data = {**json.loads(config.read_bytes()), **keys, "telegram": telegram}
        config.write_bytes(json.dumps(data).encode("utf-8"))
        return once(copy, *flags, "--docker", str(folder / "no-docker"))

    def calls(self, folder):
        gh_calls = folder / "gh" / "calls.jsonl"
        claude_calls = folder / "claude" / "calls.jsonl"
        no_gh = not gh_calls.exists() or gh_calls.read_bytes() == b""
        return no_gh, not claude_calls.exists()

    def test_bad_key_refused(self):
        # (name, what the key holds, the file written first or None, the key the line names). The
        # first exits 0 today, which ignores the key, so the red is the exit code alone. It names a
        # file that exists from the run's working directory (once() sets none, so it is this
        # process's), so only the absolute-path check refuses it.
        cases = [
            (
                "relative",
                lambda folder: os.path.relpath(folder / "bot" / "telegram.json"),
                GOOD,
                "telegram",
            ),
            ("no file", lambda folder: str(folder / "bot" / "none.json"), None, "telegram"),
            ("no token", lambda folder: str(folder / "bot" / "bot.json"), {"chat_id": 1}, "token"),
            (
                "chat_id text",
                lambda folder: str(folder / "bot" / "bot.json"),
                {"token": TOKEN, "chat_id": "1234567"},
                "chat_id",
            ),
        ]
        for name, key, data, named in cases:
            folder, copy, flags = self.case()
            telegram = key(folder)
            if data is not None:
                write_bot(telegram, data)
            code, out, err = self.run_once(folder, copy, flags, telegram)
            self.assertEqual(code, 2)
            no_gh, no_claude = self.calls(folder)
            lines = err.splitlines()
            # The relative key's line exactly, driver.json's path put back as <path>.
            shown = err.replace(str(folder / "driver.json"), "<path>").splitlines()
            relative = ["cannot start: <path>'s telegram must be an absolute path"]
            same(
                self,
                {
                    f"{name} stdout": out == "",
                    f"{name} one line": len(lines) == 1,
                    f"{name} cannot start": err.startswith("cannot start: "),
                    f"{name} key": named in err,
                    f"{name} gh": no_gh,
                    f"{name} claude": no_claude,
                    f"{name} state": not (folder / "state").exists(),
                    f"{name} token": TOKEN not in out + err,
                    f"{name} line": name != "relative" or shown == relative,
                },
                {
                    f"{name} {check}": True
                    for check in (
                        "stdout",
                        "one line",
                        "cannot start",
                        "key",
                        "gh",
                        "claude",
                        "state",
                        "token",
                        "line",
                    )
                },
            )

    def test_file_in_a_mounted_folder_refused(self):
        # Each: (name, the path written in driver.json and the file it names, the folder the line
        # names as the driver holds it, or None for the secrets file, and the keys beside it).
        # The first lies outside the project and the copy, so it exits 0 today.
        def in_state(folder, copy):
            path = folder / "state" / "bot" / "telegram.json"
            return str(path), path, str(folder / "state"), {}

        def in_project(folder, copy):
            path = folder / "project" / "telegram.json"
            return str(path), path, str((folder / "project").resolve()), {}

        def secrets(folder, copy):
            path = folder / "bot" / "secrets.json"
            keys = {"container_secrets": str(path), "container_image": "driver-image"}
            return str(path), path, None, keys

        def in_driver(folder, copy):
            path = copy / "driver" / "telegram.json"
            return str(path), path, os.path.join(str(copy.resolve()), "driver"), {}

        def dotted(folder, copy):
            # Out of the project and back, through a folder that exists (on Linux isfile fails
            # through a missing one): only the resolved path lies inside the project.
            (folder / "bot").mkdir(exist_ok=True)
            written = folder / "bot" / ".." / "project" / "telegram.json"
            path = folder / "project" / "telegram.json"
            return str(written), path, str((folder / "project").resolve()), {}

        def upper(folder, copy):
            written = str(folder / "project").upper() + os.sep + "telegram.json"
            path = folder / "project" / "telegram.json"
            return written, path, str((folder / "project").resolve()), {}

        cases = [
            ("state", in_state),
            ("project", in_project),
            ("secrets", secrets),
            ("driver", in_driver),
            ("dotted", dotted),
        ]
        # Another case is the same file only where the file system folds case.
        if os.name == "nt":
            cases.append(("upper", upper))
        for name, make in cases:
            folder, copy, flags = self.case()
            written, path, mounted, keys = make(folder, copy)
            write_bot(path, GOOD)
            code, out, err = self.run_once(folder, copy, flags, written, **keys)
            self.assertEqual(code, 2)
            if mounted is None:
                expected = ["cannot start: <path> is the secrets file"]
                shown = err.replace(written, "<path>")
            else:
                expected = [MOUNTED]
                shown = err.replace(written, "<path>").replace(mounted, "<folder>")
            no_gh, no_claude = self.calls(folder)
            same(
                self,
                {
                    f"{name} line": shown.splitlines() == expected,
                    f"{name} stdout": out == "",
                    f"{name} gh": no_gh,
                    f"{name} claude": no_claude,
                    f"{name} lock": not (folder / "state" / "lock").exists(),
                },
                {f"{name} {check}": True for check in ("line", "stdout", "gh", "claude", "lock")},
            )
        # A file beside the project, in none of the folders: the run goes on as today.
        folder, copy, flags = self.case()
        path = folder / "bot" / "telegram.json"
        write_bot(path, GOOD)
        (folder / "state").mkdir(exist_ok=True)
        (folder / "state" / "quiet").write_bytes(b"")
        code, out, err = self.run_once(folder, copy, flags, str(path))
        self.assertEqual((code, out.splitlines() == [OPENED], err == ""), (0, True, True))


if __name__ == "__main__":
    unittest.main()
