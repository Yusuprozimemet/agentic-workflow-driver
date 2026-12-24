"""tooling/close/relabel.py hides a day's Defect tags from the rater and finds where its labels disagree.

The first test reads two small day specs, with the qualified found: values older Notes use. The
rest take one spec written the way specs/_template.md asks.

    python tooling/tests/close/test_relabel.py
"""
import importlib.util
import json
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("relabel", os.path.join(HERE, "close", "relabel.py"))
relabel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(relabel)

NOTES = """## Notes
- Not a defect · cause: spec.
- **Defect** — found: auditor · cause: spec · made: Day 44 · C44.2 counted 9 files; there
  are 11. Fixed in this spec-change PR.
- **Defect** — found: review · cause: implementation · made: Day 44 · the draft kept a
  `found: close` comment · made: by hand · and a dead branch (#501).

- **Defect** — found: Track A · cause: spec · made: Day 42 · Day 42's grep matched comments.
- **Defect** — found: live run · cause: environment · made: none · the runner ran out of disk.
"""


def write_spec(text):
    d = tempfile.mkdtemp()
    path = os.path.join(d, "day-44-example.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return d, path


SAMPLE = {
    "day-21-a.md": """## Notes
- **Defect** — found: auditor (spec-auditor) · cause: spec · made: Day 21 · C21.3 counted the wrong files.
- **Defect** — found: review (Track A) · cause: implementation · made: Day 21 · a dead branch.
- **Defect** — found: Track B, C · cause: spec · made: Day 20 · Day 20's grep matched comments.
- **Defect** — found: the close · cause: process · made: Day 21 · a box ticked without its
  evidence.
""",
    "day-22-b.md": """## Notes
- **Defect** — found: review (Day 22) · cause: spec · made: Day 22 · the hold was never broken.
- **Defect** — found: break on purpose · cause: implementation · made: Day 22 · the test passed broken.
- **Defect** — found: spec-change PR · cause: spec · made: none · the premise was wrong.
""",
}


class SampleTest(unittest.TestCase):
    def test_two_days_give_seven_entries_three_escapes_and_a_stage_for_each(self):
        d = tempfile.mkdtemp()
        for name, text in SAMPLE.items():
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)
        rows = [r for f in sorted(os.listdir(d)) for r in relabel.entries(os.path.join(d, f))]
        self.assertEqual(7, len(rows))
        self.assertEqual(3, sum(relabel.stage(r) == "escape" for r in rows))
        self.assertEqual([], [r["found"] for r in rows if not relabel.stage(r)])


class EntriesTest(unittest.TestCase):
    def setUp(self):
        _, self.path = write_spec(NOTES)
        self.rows = relabel.entries(self.path)

    def test_each_defect_line_with_its_continuation_and_nothing_else(self):
        self.assertEqual(["D44-1", "D44-2", "D44-3", "D44-4"], [r["id"] for r in self.rows])
        self.assertEqual("C44.2 counted 9 files; there are 11. Fixed in this spec-change PR.", self.rows[0]["text"])

    def test_a_dot_or_a_tag_word_inside_the_text_stays_text(self):
        self.assertEqual("the draft kept a `found: close` comment · made: by hand · and a dead branch (#501).", self.rows[1]["text"])
        self.assertEqual(("review", "implementation", "Day 44"),
                         (self.rows[1]["found"], self.rows[1]["cause"], self.rows[1]["made"]))

    def test_a_defect_made_on_an_earlier_day_is_an_escape_whatever_found_says(self):
        self.assertEqual(["before_code", "before_merge", "escape", ""], [relabel.stage(r) for r in self.rows])
        self.assertEqual(["this", "this", "earlier", "none"], [relabel.made(r) for r in self.rows])

    def test_the_track_reviewers_catch_is_before_the_merge(self):
        self.assertEqual("before_merge", relabel.stage(dict(self.rows[1], found="track-reviewer")))

    def test_ci_and_the_drivers_reviewer_catch_before_the_merge(self):
        self.assertEqual(["before_merge", "before_merge"],
                         [relabel.stage(dict(self.rows[1], found=f)) for f in ("CI", "driver reviewer")])

    def test_seen_red_is_before_the_merge_and_the_evidence_replay_an_escape(self):
        self.assertEqual(["before_merge", "escape"], [relabel.stage(dict(found=f, made="Day 44", day=44))
                                                      for f in ("seen red", "evidence replay")])

    def test_the_rehearsal_is_an_escape(self):
        # specs/README.md lists it with close, after the track merged (#374 D7).
        self.assertEqual("escape", relabel.stage(dict(found="rehearsal", made="Day 44", day=44)))

    def test_the_blind_file_holds_no_tag(self):
        out = tempfile.mkdtemp()
        relabel.blind([self.path], out)
        text = open(os.path.join(out, "blind.md"), encoding="utf-8").read()
        for tag in ("found: auditor", "found: review", "cause:", "made: Day", "made: none", "live run"):
            self.assertNotIn(tag, text)
        self.assertIn("### D44-3 (Day 44)\nDay 42's grep matched comments.", text)
        self.assertEqual(4, len(json.load(open(os.path.join(out, "key.json"), encoding="utf-8"))))

    def test_the_blind_file_holds_no_same_as_but_says_the_day_it_repeats(self):
        # same-as: names an earlier defect, whose tags the rater could otherwise look up. Without
        # it, Day 12's three repeated flaky tests read as new: 9 of its 12 disagreements (#212, S22).
        _, path = write_spec("## Notes\n- **Defect** D44.1 — found: close · cause: spec · made: Day 44 · "
                             "same-as: D21.2 ·\n  the grep matched comments again.\n")
        out = tempfile.mkdtemp()
        rows = relabel.blind([path], out)
        text = open(os.path.join(out, "blind.md"), encoding="utf-8").read()
        self.assertIn("It repeats a defect recorded on Day 21.", text)
        self.assertEqual("### D44-1 (Day 44)\nthe grep matched comments again.\n"
                         "It repeats a defect recorded on Day 21.\n\n",
                         open(os.path.join(out, "blind.md"), encoding="utf-8").read())
        self.assertEqual(("close", "D21.2"), (rows[0]["found"], rows[0]["same-as"]))

    def test_the_blind_file_holds_no_catchable(self):
        # catchable: names the earliest layer that could have caught the defect: a stage, which the
        # rater would otherwise read beside the text.
        _, path = write_spec("## Notes\n- **Defect** D44.1 — found: close · cause: spec · made: Day 44 · "
                             "catchable: auditor · the count was wrong.\n")
        out = tempfile.mkdtemp()
        rows = relabel.blind([path], out)
        self.assertEqual("### D44-1 (Day 44)\nthe count was wrong.\n\n",
                         open(os.path.join(out, "blind.md"), encoding="utf-8").read())
        self.assertEqual(("close", "auditor"), (rows[0]["found"], rows[0]["catchable"]))

    def test_the_blind_file_holds_no_at(self):
        # at: names the step the defect was caught at, which the rater would read as its stage.
        _, path = write_spec("## Notes\n- **Defect** D16.1 — found: track-reviewer · at: Track A brief · "
                             "cause: process · made: Day 16 · catchable: auditor · the brief named the wrong "
                             "file (#1).\n")
        out = tempfile.mkdtemp()
        rows = relabel.blind([path], out)
        text = open(os.path.join(out, "blind.md"), encoding="utf-8").read()
        self.assertEqual(1, len(rows))
        self.assertEqual(("Track A brief", "process"), (rows[0].get("at", "<no at>"), rows[0]["cause"]))
        self.assertEqual((False, False), ("at:" in text, "Track A brief" in text))


class CompareTest(unittest.TestCase):
    def setUp(self):
        _, path = write_spec(NOTES)
        self.key = relabel.entries(path)
        self.labels = [dict(id=r["id"], stage=relabel.stage(r) or "escape", cause=r["cause"], made=relabel.made(r),
                            confidence="high", note="") for r in self.key]

    def test_full_agreement_lists_no_disagreement(self):
        self.assertEqual(["stage: 3 of 3 agree (1 untagged or not a README value, not compared)",
                          "cause: 4 of 4 agree", "made: 4 of 4 agree"], relabel.compare(self.key, self.labels))

    def test_each_disagreement_is_one_line_with_the_raters_note(self):
        self.labels[1].update(cause="spec", confidence="low", note="the spec asked for the comment")
        self.labels[2].update(stage="before_merge", made="unclear")
        lines = relabel.compare(self.key, self.labels)
        self.assertIn("cause: 3 of 4 agree", lines)
        self.assertIn("rater unclear: made 1", lines)
        self.assertIn("- D44-2 cause: tagged implementation, rater spec (low): the spec asked for the comment", lines)
        self.assertIn("- D44-3 stage: tagged escape, rater before_merge (high): ", lines)
        self.assertIn("- D44-3 made: tagged earlier, rater unclear (high): ", lines)

    def test_a_phase_of_days_gives_one_block_per_day_then_the_disagreements(self):
        # The phase's last close relabels every Day of the phase at once; the dashboard counts each
        # Day from its own block.
        other = [dict(r, id=r["id"].replace("D44", "D45"), day=45, made="Day 45") for r in self.key[:2]]
        labels = self.labels + [dict(l, id=r["id"], made="this") for l, r in zip(self.labels[:2], other)]
        labels[-1].update(cause="spec", note="n")
        self.assertEqual(["Day 44:", "stage: 3 of 3 agree (1 untagged or not a README value, not compared)",
                          "cause: 4 of 4 agree", "made: 4 of 4 agree",
                          "Day 45:", "stage: 2 of 2 agree", "cause: 1 of 2 agree", "made: 2 of 2 agree",
                          "- D45-2 cause: tagged implementation, rater spec (high): n"],
                         relabel.compare(self.key + other, labels))

    def test_an_entry_the_rater_left_out_stops_the_comparison(self):
        with self.assertRaises(SystemExit) as e:
            relabel.compare(self.key, self.labels[:3])
        self.assertEqual("no label for D44-4", str(e.exception))


if __name__ == "__main__":
    unittest.main()
