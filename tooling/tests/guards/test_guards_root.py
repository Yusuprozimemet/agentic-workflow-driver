"""Without CLAUDE_PROJECT_DIR, each guard that keeps state finds the repository's root, the folder that
holds .claude/: two folders above tooling/guards/, where the guards sit since #337.

    python tooling/tests/guards/test_guards_root.py
"""

import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
HERE = os.path.join(ROOT, "tooling", "guards")
SHOW = ("import importlib.util, sys; s = importlib.util.spec_from_file_location('m', sys.argv[1]); "
        "m = importlib.util.module_from_spec(s); s.loader.exec_module(m); print({})")


def shown(script, expression):
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PROJECT_DIR", "GUARD_REFUSAL_LOG")}
    done = subprocess.run([sys.executable, "-c", SHOW.format(expression), os.path.join(HERE, script)],
                          env=env, capture_output=True, text=True, cwd=os.path.dirname(ROOT))
    return done.stdout.strip() or done.stderr.strip().splitlines()[-1]


class GuardsRootTest(unittest.TestCase):
    def test_the_refusal_log_is_the_repositorys(self):
        self.assertEqual(shown("refusal_log.py", "m.log_path()"),
                         os.path.join(ROOT, ".claude", "state", "refusals.jsonl"))

    def test_the_step_guards_marker_is_the_repositorys(self):
        self.assertEqual(shown("step-guard.py", "m.MARKER"), os.path.join(ROOT, ".claude", "state", "step-guard.json"))

    def test_the_session_size_state_is_the_repositorys(self):
        self.assertEqual(shown("session-size.py", "m.STATE"),
                         os.path.join(ROOT, ".claude", "state", "session-size.json"))


if __name__ == "__main__":
    unittest.main()
