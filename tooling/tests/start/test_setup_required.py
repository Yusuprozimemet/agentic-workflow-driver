"""The required checks of tooling/start/setup-check.py and the rule docs/kit.md tells a copy to
write. G1 of issue #374: four pull request checks ran on every pull request and nothing required
them, and the kit's rule turned enforce_admins off, so an admin's merge bypassed them all."""

import importlib.util
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def load_setup_check():
    spec = importlib.util.spec_from_file_location(
        "setup_check", ROOT / "tooling" / "start" / "setup-check.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


setup_check = load_setup_check()


class RequiredChecksTest(unittest.TestCase):
    def test_every_pull_request_check_is_required_or_named_optional(self):
        text = (ROOT / ".github" / "workflows" / "pr-checks.yml").read_text(encoding="utf-8")
        names = {m.strip().strip('"') for m in re.findall(r"^    name: (.+)$", text, re.MULTILINE)}
        named = set(setup_check.REQUIRED + setup_check.OPTIONAL)
        missing = sorted(names - named)
        if missing:
            self.fail("not required and not named optional: " + "; ".join(missing))

    def test_the_kit_rule_lets_no_one_bypass(self):
        text = (ROOT / "docs" / "kit.md").read_text(encoding="utf-8")
        rule = re.search(r"```json\s*\n\s*(\{\"required_status_checks\".*?)```", text, re.DOTALL)
        self.assertIs(json.loads(rule.group(1))["enforce_admins"], True)


if __name__ == "__main__":
    unittest.main()
