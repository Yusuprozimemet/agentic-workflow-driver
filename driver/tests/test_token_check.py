"""The session's token tried in the image before a step (Day 23, H22.1; C23.1 to C23.3): with the
container keys, `gh api user` runs in the image as the container driver-gh-<suffix>, after the box's
checks and before the image's claude. A token GitHub refuses, no token, or no answer in the bound
stops --once and `run-steps.py preflight` with one line and exit 2, with no session started and no
issue read; a token that passes lets the session run as before; without the keys no docker runs.
The fake docker of tests/fake_docker.py answers the runs, as in tests/test_box_session.py."""

import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_box_preflight as preflight
from driver.tests import test_box_session as box_session
from driver.tests.fake_docker import docker_calls
from driver.tests.test_on import OnCase
from driver.tests.test_once import OPENED

U = box_session.U
GH = ["gh", "api", "user"]
# gh's answers in the session's image, as the spec's Notes ("Assumed") record them.
REFUSED = {
    "tail": GH,
    "code": 1,
    "stdout": '{"message":"Bad credentials","status":"401"}',
    "stderr": "gh: Bad credentials (HTTP 401)\n",
}
NO_TOKEN = {
    "tail": GH,
    "code": 4,
    "stderr": (
        "To get started with GitHub CLI, please run:  gh auth login\n"
        "Alternatively, populate the GH_TOKEN environment variable with a GitHub API "
        "authentication token.\n"
    ),
}
REFUSED_LINE = "cannot start: GitHub refuses the token in <secrets>: gh: Bad credentials (HTTP 401)"
SESSION = {"tail": ["--session-id", U], "stdout": box_session.result(U)}


class TokenCheckTest(OnCase, unittest.TestCase):
    # Each check after the exit code is a short fixed value (a bool), so that a break's report is
    # never cut to "[N chars]" by unittest and reads the same on every machine.
    # The runner and the case builder are borrowed, not inherited: a subclass would run every
    # test of BoxSessionTest again.
    run_steps = preflight.BoxPreflightTest.run_steps
    issue_read = preflight.BoxPreflightTest.issue_read
    box = box_session.BoxSessionTest.box
    no_docker = box_session.BoxSessionTest.no_docker
    hidden = box_session.BoxSessionTest.hidden
    plain = box_session.BoxSessionTest.plain
    names = box_session.BoxSessionTest.names
    named = box_session.BoxSessionTest.named

    def once(self, command="--once"):
        # The run with the session's uuid and every helper's suffix fixed, so that the fake docker
        # answers the session and the token check is driver-gh-U.
        helpers = mock.patch("driver.containers.suffix", return_value="U")
        with mock.patch("uuid.uuid4", return_value=uuid.UUID(U)), helpers:
            return self.run_steps(command)

    def test_refused_token_stops_the_run(self):
        # C23.1: GitHub refuses the token, so --once stops on one line before the image's claude
        # and the session, and reads no issue.
        self.box("refused", run=[REFUSED, SESSION])
        code, _, err = self.once()
        self.assertEqual(code, 2)
        check = ["run", "--rm", "--name", "driver-gh-U", "--env-file", "<secrets>", "img:1", *GH]
        self.assertEqual(
            (
                err.splitlines() == [REFUSED_LINE],
                self.named("driver-gh-U") == [check],
                self.names() == ["driver-gh-U"],
                self.issue_read(),
            ),
            (True, True, True, False),
        )

    def test_no_token_stops_the_run(self):
        # C23.2: gh finds no token in the secrets file and exits 4; its last line is the reason.
        self.box("no-token", run=[NO_TOKEN, SESSION])
        code, _, err = self.once()
        self.assertEqual(code, 2)
        want = (
            "cannot start: `gh api user` in the box failed (exit 4): Alternatively, populate the "
            "GH_TOKEN environment variable with a GitHub API authentication token."
        )
        self.assertEqual((err.splitlines() == [want], self.issue_read()), (True, False))

    def test_token_check_bounded(self):
        # C23.2: a check that gives no answer is killed by name past the bound, and --once stops.
        self.box("no-answer", run=[{"tail": GH, "until_kill": "driver-gh-U"}, SESSION])
        with mock.patch("driver.containers.BOUND_SECONDS", 1):
            code, _, err = self.once()
        self.assertEqual(code, 2)
        killed = ["kill", "driver-gh-U"] in docker_calls(self.folder / "docker")
        want = "cannot start: `gh api user` in the box gave no answer in 1 s"
        self.assertEqual(
            (err.splitlines() == [want], killed, self.issue_read()), (True, True, False)
        )

    def test_preflight_refuses_the_token(self):
        # C23.2: run-steps.py preflight, boxed, stops on the same line as --once.
        self.box("preflight", run=[REFUSED])
        code, out, err = self.once("preflight")
        self.assertEqual(code, 2)
        self.assertEqual((out == "", err.splitlines() == [REFUSED_LINE]), (True, True))

    def test_silent_failure_says_so(self):
        # A failure with no line on stderr still gives a line of its own, with its exit code.
        self.box("silent", run=[{"tail": GH, "code": 1}, SESSION])
        code, _, err = self.once()
        self.assertEqual(code, 2)
        want = "cannot start: `gh api user` in the box failed (exit 1): no output"
        self.assertEqual(err.splitlines() == [want], True)

    def test_good_token_goes_on(self):
        # C23.2: a token gh accepts lets the session's run follow, as before the check.
        self.box("good", run=[{"tail": GH, "stdout": '{"login":"x"}'}, SESSION])
        code, out, _ = self.once()
        self.assertEqual(
            (code, OPENED in out.splitlines(), self.names()[-1:]),
            (0, True, ["driver-<uuid>"]),
        )

    def test_unboxed_no_docker(self):
        # C23.3: without the container keys no token check runs, nor any docker call.
        self.no_docker("unboxed")
        code, _, _ = self.once()
        self.assertEqual((code, docker_calls(self.folder / "docker") == []), (0, True))


if __name__ == "__main__":
    unittest.main()
