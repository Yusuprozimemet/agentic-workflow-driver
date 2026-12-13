"""The required checks of tooling/start/setup-check.py and the rule docs/kit.md tells a copy to
write. G1 of issue #374: four pull request checks ran on every pull request and nothing required
them, and the kit's rule turned enforce_admins off, so an admin's merge bypassed them all."""

import importlib.util
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REPO = "me/project"
PROTECTION = "repos/me/project/branches/main/protection"
RULES = "repos/me/project/rules/branches/main"


def load_setup_check():
    spec = importlib.util.spec_from_file_location(
        "setup_check", ROOT / "tooling" / "start" / "setup-check.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


setup_check = load_setup_check()


class RequiredChecksTest(unittest.TestCase):
    def test_every_pull_request_check_left_unrequired_fails_its_line(self):
        # Branch protection requires every job of every workflow but one, and the project's tests:
        # setup-check.py names that one as not required, unless it is named optional.
        jobs = set()
        for flow in (ROOT / ".github" / "workflows").glob("*.yml"):
            text = flow.read_text(encoding="utf-8")
            jobs |= {
                m.strip().strip('"') for m in re.findall(r"^    name: (.+)$", text, re.MULTILINE)
            }
        text = (ROOT / ".github" / "workflows" / "pr-checks.yml").read_text(encoding="utf-8")
        checks = {m.strip().strip('"') for m in re.findall(r"^    name: (.+)$", text, re.MULTILINE)}
        unseen = []
        for name in sorted(checks - set(setup_check.OPTIONAL)):
            body = {
                "required_status_checks": {"contexts": sorted(jobs - {name}) + ["Tests"]},
                "enforce_admins": {"enabled": True},
            }
            answers = {PROTECTION: (200, body), RULES: (200, [])}
            lines = setup_check.protection_lines(REPO, lambda path, given=answers: given[path])
            if ("FAIL", f'main requires "{name}": not required') not in lines:
                unseen.append(name)
        if unseen:
            self.fail("left unrequired and not reported: " + "; ".join(unseen))

    def test_the_kit_rule_lets_no_one_bypass(self):
        text = (ROOT / "docs" / "kit.md").read_text(encoding="utf-8")
        rule = re.search(r"```json\s*\n\s*(\{\"required_status_checks\".*?)```", text, re.DOTALL)
        self.assertIs(json.loads(rule.group(1))["enforce_admins"], True)


if __name__ == "__main__":
    unittest.main()
