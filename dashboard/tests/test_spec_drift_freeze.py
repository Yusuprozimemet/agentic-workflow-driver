"""Which criteria are a freeze: a hold whose own words name a commit its spec's Verify holds files at (H24.11).

python -m unittest dashboard.tests.test_spec_drift_freeze
"""

import importlib.util
import os
import unittest

from test_spec_drift import PLAN, Repo, sd

SPEC = """# Day 4 — a day

## Acceptance criteria

- [x] C04.1 **hold** — These files stay unchanged since `abc1234`: `driver/a.py`.
      Evidence: #7.
- [x] C04.2 **new** — The list is read. Red today: no list.
      Evidence: #8, after `abc1234`.
- [x] C04.3 **new** — A new file, `driver/b.py`, written after `abc1234`.
- [x] C04.4 **hold** — `driver/c.py` still passes its tests.
      Replaces: C03.9 — was: unchanged since `abc1234`.
- [ ] C04.5 **hold** — The tests stay as they were at `def5678`.

## Verify

```bash
git diff --exit-code abc1234 -- driver/a.py
git --no-pager diff --exit-code def5678 -- driver/tests
python -m unittest
```

## Notes

```bash
git diff --exit-code 0000000 -- driver/never.py
```
"""


class FreezeTest(unittest.TestCase):
    def marked(self):
        return sd.mark_freezes(
            sd.criteria(sd.section(SPEC, "Acceptance criteria")), sd.freeze_shas(SPEC)
        )

    def test_the_verify_blocks_freeze_lines_give_their_commits(self):
        self.assertEqual(sd.freeze_shas(SPEC), ["abc1234", "def5678"])
        self.assertEqual(sd.freeze_shas("# Day 1 — no Verify\n"), [])

    def test_a_freeze_is_a_hold_whose_own_words_name_such_a_commit(self):
        # C04.2 names it on its Evidence: line only, C04.3 is a `new`, C04.4 names it on its Replaces: line only
        self.assertEqual([c["id"] for c in self.marked() if c["freeze"]], ["C04.1", "C04.5"])
        self.assertEqual(len(self.marked()), 5)

    def test_the_index_carries_each_criterions_freeze(self):
        repo, path = Repo(), "specs/day-04-a-day.md"
        self.addCleanup(repo.close)
        repo.merge({"plan.md": PLAN, path: SPEC})
        days = [{"day": 4, "phase": 1, "file": path, "status": "done", "evidence": self.marked()}]
        rows, _ = repo.inside(
            lambda blobs: sd.criterion_index(days, {"state": "absent"}, [], repo.snaps, blobs)
        )
        self.assertEqual([r["id"] for r in rows if r["freeze"]], ["C04.1", "C04.5"])
        self.assertEqual(len(rows), 5)

    def test_the_build_marks_the_freezes_of_a_spec_it_reads(self):
        repo = Repo()
        self.addCleanup(repo.close)
        repo.merge({"plan.md": PLAN, "specs/day-04-a-day.md": SPEC})
        days = repo.inside(lambda blobs: sd.roadmap(repo.snaps, {}, blobs))[0]
        self.assertEqual(
            [c["id"] for d in days for c in d["evidence"] if c.get("freeze")], ["C04.1", "C04.5"]
        )

    def test_the_two_patterns_are_the_gates(self):
        """tooling/gates/invariants.py decides what is frozen; the page must read a freeze the same way."""
        path = os.path.join(
            os.path.dirname(__file__), os.pardir, os.pardir, "tooling", "gates", "invariants.py"
        )
        loaded = importlib.util.spec_from_file_location("invariants_for_freeze", path)
        gate = importlib.util.module_from_spec(loaded)
        loaded.loader.exec_module(gate)
        self.assertEqual(sd.FREEZE.pattern, gate.FREEZE.pattern)
        self.assertEqual(sd.FREEZE_NOTE.pattern == gate.NOTE.pattern, True)


if __name__ == "__main__":
    unittest.main()
