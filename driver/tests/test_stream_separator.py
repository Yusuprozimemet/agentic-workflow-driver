"""Day 22, C22.14 and C22.15 (driver/stream.py result, driver/once.py outcome): JSON allows U+2028,
U+2029 and U+0085 raw inside a string, so the session's result line and its PARK line are split on
"\\n" only, and a result holding one is read whole."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver import once, runlog, stream
from driver.tests.test_dry_run import drift_of
from driver.tests.test_github import fake_gh
from driver.tests.test_once import DASHED, driver_copy
from driver.tests.test_once import once as run_once
from driver.tests.test_once_park_issues import build
from driver.tests.test_review_loop import same

# The result with U+2028 raw in the JSON: the fake's own json.dumps would escape it.
RESULT = {
    "type": "result",
    "is_error": False,
    "result": "done\u2028line two",
    "total_cost_usd": 0.42,
}
# The fake claude's do: it writes the result line itself, as bytes, and exits.
DO = (
    'flag = "--resume" if "--resume" in args else "--session-id"\n'
    "session = args[args.index(flag) + 1] if flag in args else None\n"
    f"record = {{**{RESULT!r}, 'session_id': session}}\n"
    'sys.stdout.buffer.write(json.dumps(record, ensure_ascii=False).encode("utf-8") + b"\\n")\n'
    "sys.stdout.flush()\n"
    "sys.exit(0)\n"
)


class StreamSeparatorTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)

    def test_once_reads_a_result_with_a_line_separator(self):
        # C22.14: the line the fake writes holds U+2028 raw, so the test cannot pass on an escaped one.
        line = json.dumps(RESULT, ensure_ascii=False).encode("utf-8")
        self.assertIn(b"\xe2\x80\xa8", line)
        copy = driver_copy(self.folder)
        flags = build(self.folder, drift=drift_of(DASHED), do=DO)
        code, out, _ = run_once(copy, *flags)
        records, _ = runlog.read(str(self.folder / "state"))
        ends = [r for r in records or [] if r.get("event") == "end"]
        cost = ends[-1].get("cost_usd") if ends else None
        same(self, (code, out.strip(), cost), (0, "opened: #5 from `day-01/track-a-x`", 0.42))
        texts = ["a\u2028b", "a\u2029b", "a\u0085b"]
        found = []
        for text in texts:
            raw = json.dumps({"type": "result", "result": text}, ensure_ascii=False)
            data = stream.result(raw)
            found.append(data["result"] if data is not None else None)
        same(self, found, texts)

    def test_park_line_keeps_a_line_separator(self):
        # C22.15: json.dumps escapes U+2028 here, so stream.result reads the line; the PARK line is
        # the session's last, whole.
        gh = fake_gh(self.folder, prs=[])
        result = "Worked.\nPARK: needs the maintainer\u2028to choose"
        out = json.dumps({"type": "result", "is_error": False, "result": result})
        found = once.outcome(out, 0, "S", str(self.folder), gh, DASHED)
        same(
            self,
            found,
            ("park: the session parked: needs the maintainer\u2028to choose (session `S`)", 1),
        )


if __name__ == "__main__":
    unittest.main()
