"""The session image's Dockerfile and the container page that tells the maintainer how to build it.
Reads two files and checks the words each one must hold; the built image is checked by
driver/tests/test_image_live.py."""

import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

DOCKERFILE = "driver/docker/Dockerfile"
DOC = "docs/container.md"
DOCKERFILE_NEEDLES = [
    "FROM node:22-trixie-slim",
    "ARG CLAUDE_VERSION",
    "ARG GIT_NAME",
    "ARG GIT_EMAIL",
    "@anthropic-ai/claude-code@${CLAUDE_VERSION}",
    "/opt/venv",
    "USER node",
    "safe.directory",
    "/work",
    "autocrlf",
    "filemode",
    "gh auth git-credential",
]
DOC_NEEDLES = [
    "docker build",
    "CLAUDE_VERSION",
    "GIT_NAME",
    "claude setup-token",
    "GH_TOKEN",
    "CLAUDE_CODE_OAUTH_TOKEN",
    "container_image",
    "container_secrets",
    "pip install",
    "Do not allow bypassing the above settings",
]
# The six folders the box mounts, named as the page names them: the project, the driver's hooks and
# rules, and the state folder with its refusals and the session's own Claude settings.
MOUNT_SOURCES = {
    "<project>",
    "<home>/driver/hooks",
    "<home>/driver/rules",
    "<state>",
    "<state>/refusals",
    "<state>/claude",
}


class ImageFilesTest(unittest.TestCase):
    def test_dockerfile_and_doc(self):
        # C10.5: the Dockerfile holds the pinned base, the build arguments and the git settings,
        # and the page holds the steps a maintainer follows to build and secure the image.
        # Each file is checked to exist first, so a missing one fails by name.
        self.assertTrue((ROOT / DOCKERFILE).exists(), f"{DOCKERFILE} does not exist")
        self.assertTrue((ROOT / DOC).exists(), f"{DOC} does not exist")
        dockerfile = (ROOT / DOCKERFILE).read_bytes().decode("utf-8")
        doc = (ROOT / DOC).read_bytes().decode("utf-8")
        for needle in DOCKERFILE_NEEDLES:
            with self.subTest(file=DOCKERFILE, needle=needle):
                self.assertTrue(needle in dockerfile, f"{DOCKERFILE} does not hold {needle!r}")
        for needle in DOC_NEEDLES:
            with self.subTest(file=DOC, needle=needle):
                self.assertTrue(needle in doc, f"{DOC} does not hold {needle!r}")
        completed = subprocess.run(
            [sys.executable, "tooling/gates/check-links.py", DOC],
            check=False,
            cwd=ROOT,
            capture_output=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout.decode("utf-8", "replace"))

    def test_doc_mounts_the_six(self):
        # C10.6: every mount the page shows is one of the six the box makes, and none is a -v flag.
        self.assertTrue((ROOT / DOC).exists(), f"{DOC} does not exist")
        text = (ROOT / DOC).read_bytes().decode("utf-8")
        sources = re.findall(r"source=([^,\s`|]+)", text)
        self.assertTrue(sources, f"{DOC} shows no mount source")
        for source in sources:
            self.assertTrue(
                source in MOUNT_SOURCES, f"{DOC} shows the unknown mount source {source!r}"
            )
        self.assertTrue("-v " not in text, f"{DOC} shows a -v flag")
        self.assertTrue("--volume" not in text, f"{DOC} shows a --volume flag")

    def test_numpy_for_spec_drift(self):
        # C21.10: the image holds numpy, which the kit's spec-drift.py imports, installed as node
        # into the venv after USER node; the page says so. Lines, not assertIn on the list: its
        # failure would print the whole Dockerfile.
        dockerfile = (ROOT / DOCKERFILE).read_bytes().decode("utf-8")
        self.assertTrue(
            "pip install --no-cache-dir numpy" in dockerfile,
            f"{DOCKERFILE} does not hold 'pip install --no-cache-dir numpy'",
        )
        lines = [line.rstrip("\r") for line in dockerfile.split("\n")]
        self.assertTrue("USER node" in lines, f"{DOCKERFILE} has no line 'USER node'")
        # A line not found gives an index that fails the order, not a StopIteration.
        venv = next(
            (i for i, line in enumerate(lines) if "python3 -m venv /opt/venv" in line), len(lines)
        )
        user = lines.index("USER node")
        numpy = next((i for i, line in enumerate(lines) if "--no-cache-dir numpy" in line), -1)
        self.assertTrue(venv < user < numpy, "the numpy line is not after USER node")
        doc = (ROOT / DOC).read_bytes().decode("utf-8")
        self.assertTrue("numpy" in doc, f"{DOC} does not hold 'numpy'")
