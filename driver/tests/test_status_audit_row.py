"""status names a phase-end audit's row in its steps: block as an audit (C18.3). A new file,
because test_status.py and test_status_trial.py are frozen."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import status
from driver.tests.test_status import T1, T2, T3, end, start

AUDIT_STEP = "Day 06: read the spec against the code, then the spec-change PR"


def audit_start(session, at):
    # A start line of an audit session: the prefix is the only change from a step's start line.
    record = dict(start(session, AUDIT_STEP, at))
    record["prefix"] = "audit"
    return record


RECORDS = [
    start("s1", "Day 05 Track A: x", T1),
    end("s1", "merged", 1.25, 0, at=T1),
    audit_start("a1", T2),
    end("a1", "audit: Phase 5, verdict: no plan change", 0.5, 0, at=T2),
    audit_start("a2", T3),
]

STEP_ROW = "  2026-11-08T10:00:00Z Day 05 Track A: x: merged, $1.25, refusals 0, session `s1`"
A1_ROW = (
    "  2026-11-08T11:00:00Z phase-end audit before Day 06: read the spec against the code, "
    "then the spec-change PR: audit: Phase 5, verdict: no plan change, $0.50, refusals 0, "
    "session `a1`"
)
A2_ROW = (
    "  2026-11-08T12:00:00Z phase-end audit before Day 06: read the spec against the code, "
    "then the spec-change PR: no end, $0.00, refusals 0, session `a2`"
)


class StatusAuditRowTest(unittest.TestCase):
    # The failure line is the msg alone: unittest would shorten the long values to [N chars].
    longMessage = False

    def test_audit_row_named(self):
        lines = status._steps(RECORDS)
        self.assertTrue(
            lines == ["steps:", STEP_ROW, A1_ROW, A2_ROW],
            msg="the audit's row has no phase-end audit label",
        )

    def test_audit_with_no_end(self):
        lines = status._steps(RECORDS)
        self.assertEqual(len(lines), 4, msg="the steps block has not four lines")
        self.assertTrue(
            lines[3] == A2_ROW, msg="the audit with no end has no phase-end audit label"
        )


if __name__ == "__main__":
    unittest.main()
