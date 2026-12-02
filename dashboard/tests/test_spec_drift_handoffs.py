"""The hand-offs the Days' Notes leave to later Days, and the look-ahead that reads them.

    python dashboard/tests/test_spec_drift_handoffs.py
"""
import unittest

from test_spec_drift import sd, Repo, a_day


class HandOffTest(unittest.TestCase):
    """What finished days leave to days not yet run, and whether the receiving spec took it."""

    def test_an_excerpt_ends_at_a_word_and_outside_a_code_span(self):
        self.assertEqual(sd.excerpt("alpha  beta\n gamma", 40), "alpha beta gamma")
        self.assertEqual(sd.excerpt("alpha beta gamma", 12), "alpha beta…")
        self.assertEqual(sd.excerpt("see `foo bar baz` now", 12), "see…")

    def test_the_days_a_sentence_names(self):
        self.assertEqual(sd.days_named("Day 17 adds it; Days 18-19 and Days 19, 21 and 24 build theirs"),
                         {17, 18, 19, 21, 24})
        self.assertEqual(sd.days_named("Days 26–28, or Day 30"), {26, 27, 28, 30})

    def test_a_code_comment_is_picked_up_by_the_spec_that_names_its_file_and_a_notes_item_without_an_id_is_none(self):
        # Day 11's "Picks up no hand-off" and Day 10's Defect lines naming Day 13 were listed as hand-offs (#212, S2).
        repo = Repo().merge({
            "specs/day-01-a.md": "## Notes\n- For Day 03: the key.\n- Day 02's findings for Day 04 are there.\n"
                                 "- Day 05 has nothing from this day.\n",
            "specs/day-02-b.md": "# Day 02\n",
            "specs/day-03-c.md": "# Day 03\n\nFrom Day 01: the key.\n",
            "specs/day-04-d.md": "# Day 04\n\nFrom Day 02.\n",
            "specs/day-05-e.md": "# Day 05\n\nIt reads `Foo`.\n",
            "src/Foo.java": "// Day 05 moves this.\nclass Foo {} // Day 05\n",
            "src/Bar.java": "/* Day 04 deletes this. */\n",
        })
        days = [dict(day=n, file=f"specs/day-0{n}-{c}.md", status="done" if n < 3 else "ready")
                for n, c in zip(range(1, 6), "abcde")]
        try:
            found = repo.inside(lambda blobs: sd.hand_offs(days, [1, 2, 3, 4, 5], repo.snaps[-1]["sha"], blobs))
        finally:
            repo.close()
        self.assertEqual([(h["to"], h["source"], h["picked"]) for h in found], [
            (4, "src/Bar.java:1", False),       # Day 04 never names Bar
            (5, "src/Foo.java:1", True)])       # the code line after it is not a comment
        self.assertEqual(found[1]["text"], "Day 05 moves this.")

    def test_a_later_spec_restating_a_hand_off_moves_it_to_the_day_it_names(self):
        # Day 13's spec restates H09.2 and H10.2 → Day 14 (#212, S2); the latest restatement wins.
        repo = Repo().merge({
            "specs/day-01-a.md": "## Notes\n- **Hand-off** H01.1 → Day 02: the key.\n"
                                 "- **Hand-off** H01.2 → Day 02: the queue, for Day 03 too.\n",
            "specs/day-02-b.md": "# Day 02\n\n- **Hand-off** H01.1 → Day 03: not this day.\n"
                                 "- **Hand-off** H01.2 → Day 03: later.\n",
            "specs/day-03-c.md": "# Day 03\n\n- **Hand-off** H01.2 → Day 04: later still.\n",
            "src/Foo.java": "// Day 01 wrote this.\n",
        })
        days = [dict(day=n, file=f"specs/day-0{n}-{c}.md", status="done" if n < 2 else "ready")
                for n, c in zip(range(1, 4), "abc")]
        try:
            found = repo.inside(lambda blobs: sd.hand_offs(days, [1, 2, 3, 4], repo.snaps[-1]["sha"], blobs))
        finally:
            repo.close()
        self.assertEqual([(h["to"], h["id"]) for h in found], [(3, "H01.1"), (4, "H01.2")])
        self.assertEqual([(h["source"], h["picked"], h["text"]) for h in found], [
            ("Day 02 spec", False, "Hand-off H01.1 → Day 03"),  # Day 02 restating it is no pick-up
            ("Day 03 spec", False, "Hand-off H01.2 → Day 04")])

    def test_a_hand_off_with_an_id_is_picked_up_only_by_a_spec_citing_it(self):
        repo = Repo().merge({
            "specs/day-01-a.md": "## Notes\n- **Hand-off** H01.1 → Day 03: the key.\n"
                                 "- **Hand-off** H01.2 → Day 02: the queue.\n"
                                 "- **Hand-off** H01.3 → the maintainer: branch protection.\n"
                                 "- **Hand-off** H01.4 → the maintainer: the volume.\n",
            "specs/day-02-b.md": "# Day 02\n\nFrom Day 01: nothing cited.\n",
            "specs/day-03-c.md": "# Day 03\n\nFrom Day 01: the key.\n\n## Notes\n- H01.4 done by hand.\n",
            "specs/day-04-d.md": "# Day 04\n\nPicks up H01.1.\n",
            "src/Foo.java": "// Day 01 wrote this.\n",
        })
        days = [dict(day=n, file=f"specs/day-0{n}-{c}.md", status="done" if n < 3 else "ready")
                for n, c in zip(range(1, 5), "abcd")]
        try:
            found = repo.inside(lambda blobs: sd.hand_offs(days, [1, 2, 3, 4], repo.snaps[-1]["sha"], blobs))
        finally:
            repo.close()
        self.assertEqual([(h["to"], h["id"], h["picked"]) for h in found], [
            (3, "H01.1", False),                # Day 03 names Day 01, not the ID; Day 04 cites it
            (None, "H01.2", False),             # Day 02 finished without citing it
            (None, "H01.3", False)])            # no day takes it; H01.4 is cited by Day 03's Notes

    def test_a_day_plan_md_puts_ahead_takes_its_hand_off_before_its_spec_is_written(self):
        # a pilot, order 1, 3, 2, 4, 5: at its #5 H1.1 and H1.2 sat under "No later day picks these
        # up"; at its #10 H1.1 was gone, as Day 3's spec cites its ID.
        repo = Repo().merge({
            "specs/day-01-a.md": "## Notes\n- **Hand-off** H1.1 → Day 2: the stopwords.\n"
                                 "- **Hand-off** H1.2 → Day 3: the exit code.\n",
            "specs/day-03-c.md": "# Day 03\n\nH1.2 is picked up here; H1.1 stays with Day 2.\n",
            "src/Foo.java": "// Day 01 wrote this.\n",
        })
        one = dict(day=1, file="specs/day-01-a.md", status="done")
        three = dict(day=3, file="specs/day-03-c.md", status="done")
        try:
            found = [repo.inside(lambda blobs: sd.hand_offs(days, [1, 3, 2, 4, 5], repo.snaps[-1]["sha"], blobs))
                     for days in ([one], [one, three])]
        finally:
            repo.close()
        self.assertEqual([[(h["to"], h["id"], h["picked"]) for h in f] for f in found], [
            [(3, "H1.2", False), (2, "H1.1", False)],   # at #5: Days 3 and 2 have no spec yet
            [(2, "H1.1", False)]])                      # at #10: Day 3 done; Day 2 has no spec yet

    def test_a_track_a_pr_announces_that_no_branch_names_is_the_next_step(self):
        prs = [dict(number=298, headRefName="day-25/track-e1b-x", body="**E1c** (next). Not Day 21's E1d; `grep -A3`."),
               dict(number=297, headRefName="day-25/track-e1a-x", body="Track E1 splits; B1 stays."),
               dict(number=290, headRefName="day-25/track-b-x", body="B1 here")]
        self.assertEqual(sd.unopened_tracks(prs), [dict(track="E1c", pr=298)])
        self.assertEqual(sd.unopened_tracks(prs + [dict(number=305, headRefName="day-25/track-e1c-y", body="")]), [])
        day = dict(a_day(25), status="active", prs=[dict(kind="spec")], tracks_merged=["A"],
                   tracks_unopened=sd.unopened_tracks(prs))
        self.assertEqual(sd.next_step([day], [], [25], None), "Day 25 Track E1c: announced in #298, no branch names it")

    def test_a_criterion_id_is_not_a_track(self):
        self.assertEqual(sd.unopened_tracks([dict(number=1, headRefName="day-32/track-c1-x", body="Ticks C32.5 and H32.1.")]), [])

    def test_a_day_numbered_name_is_not_a_track(self):
        body = 'It read `C32.x` as "C32", a track C32: wrong.'
        self.assertEqual(sd.unopened_tracks([dict(number=1, headRefName="day-32/track-c1-x", body=body)]), [])

    def test_a_notes_item_that_only_cites_its_days_hand_off_is_not_one(self):
        # a pilot, Day 1: a Note ending "(H1.2)" was listed as H1.2 a second time, to no day.
        repo = Repo().merge({
            "specs/day-01-a.md": "## Notes\n- The condition is in one place, so Day 03 decides it (H01.2).\n"
                                 "- **Hand-off** H01.2 → Day 03: the stop decides it.\n",
            "specs/day-03-c.md": "# Day 03\n\nNothing cited.\n",
            "src/Foo.java": "// Day 01 wrote this.\n",
        })
        days = [dict(day=1, file="specs/day-01-a.md", status="done"), dict(day=3, file="specs/day-03-c.md", status="ready")]
        try:
            found = repo.inside(lambda blobs: sd.hand_offs(days, [1, 3], repo.snaps[-1]["sha"], blobs))
        finally:
            repo.close()
        self.assertEqual([(h["to"], h["id"], h["text"][:12]) for h in found], [(3, "H01.2", "Hand-off H01")])

    def test_a_hand_off_range_names_every_id_in_it(self):
        self.assertEqual(sd.hand_off_ids("H34.1–H34.3 and H35.2-4, H36.7"),
                         {"H34.1", "H34.2", "H34.3", "H35.2", "H35.3", "H35.4", "H36.7"})

    def test_a_hand_off_range_picks_up_each_id_in_it(self):
        repo = Repo().merge({
            "specs/day-01-a.md": "## Notes\n- **Hand-off** H01.2 → the maintainer: the middle one.\n",
            "specs/day-02-b.md": "# Day 02\n\nPicks up H01.1–H01.3.\n",
            "src/App.java": "// Day 01 wrote this.\n",  # git grep fails on a tree with no day in its code
        })
        days = [dict(day=1, file="specs/day-01-a.md", status="done"),
                dict(day=2, file="specs/day-02-b.md", status="ready")]
        try:
            found = repo.inside(lambda blobs: sd.hand_offs(days, [1, 2], repo.snaps[-1]["sha"], blobs))
        finally:
            repo.close()
        self.assertEqual(found, [])  # Day 02's range cites H01.2, so no hand-off is left open

    def test_a_code_comment_is_not_handed_to_the_day_whose_pr_wrote_it(self):
        repo = Repo().merge({
            "specs/day-01-a.md": "# Day 01\n",
            "specs/day-02-b.md": "# Day 02\n",
            "specs/day-03-c.md": "# Day 03\n",
            "src/Foo.java": "// Day 02 finishes this.\n// Day 03 removes this.\n",
        })
        repo.git("commit", "--amend", "-q", "-m", "Merge pull request #7 from o/day-02/track-a-x")
        repo.snaps[-1]["sha"] = repo.git("rev-parse", "--short", "HEAD").strip()
        days = [dict(day=n, file=f"specs/day-0{n}-{c}.md", status="done" if n < 2 else "ready")
                for n, c in zip(range(1, 4), "abc")]
        try:
            found = repo.inside(lambda blobs: sd.hand_offs(days, [1, 2, 3], repo.snaps[-1]["sha"], blobs))
        finally:
            repo.close()
        self.assertEqual([(h["to"], h["source"]) for h in found], [(3, "src/Foo.java:2")])


class LookAheadTest(unittest.TestCase):
    """What the graph that looks ahead reads: at each merge, the promises built and written and the hand-offs open."""

    NOTES = ("## Notes\n- **Hand-off** H01.1 → Day 02: the key.\n- **Hand-off** H01.2 → Day 03: the queue, after H01.1.\n"
             "- For Day 02: the rest.\n")

    def test_a_hand_off_has_the_merge_that_opened_it_and_the_merge_that_closed_it(self):
        repo = Repo().merge({"specs/day-01-a.md": "# Day 01\n", "specs/day-02-b.md": "# Day 02\n",
                             "src/Foo.py": "# Day 02 moves this.\n"})
        repo.merge({"specs/day-01-a.md": "# Day 01\n\n" + self.NOTES + "- For Day 03: later.\n"})
        repo.merge({"specs/day-02-b.md": "# Day 02\n\nPicks up H01.1. It reads `Foo`.\n",
                    "src/Bar.py": "# Day 02 keeps this.\n"})
        repo.merge({"specs/day-01-a.md": "# Day 01\n\n" + self.NOTES})
        repo.snaps[2]["branch"] = "day-02/spec-x"
        days = [dict(day=1, file="specs/day-01-a.md", status="done", prs=[dict(number=1, kind="close")]),
                dict(day=2, file="specs/day-02-b.md", status="done",
                     prs=[dict(number=2, kind="spec"), dict(number=3, kind="close")])]
        try:
            got = repo.inside(lambda blobs: sd.look_ahead(repo.snaps, days, [], [1, 2, 3], blobs))
        finally:
            repo.close()
        self.assertEqual([(h["id"] or h["source"], h["to"], h["opened_pr"], h["closed_pr"], h["how"])
                          for h in got["hand_offs"]], [
            ("src/Foo.py", [2], None, 2, "picked"),         # there from the start; Day 02's spec names the file
            ("Day 01 Notes", [2], 1, 3, "lapsed"),          # Day 02 closed and its spec never named Day 01
            ("Day 01 Notes", [3], 1, 3, "withdrawn"),       # the line was taken out of the Notes
            ("H01.1", [2], 1, 2, "picked"),
            ("H01.2", [3], 1, None, None)])                 # it cites H01.1, and Day 02 citing that picks up only H01.1
        # src/Bar.py's comment names Day 02 and Day 02's own merge wrote it: never a hand-off.
        self.assertEqual([(c["open"], c["open_numbered"], c["opened"], c["closed"]) for c in got["columns"]],
                         [(1, 0, 1, 0), (5, 2, 4, 0), (3, 1, 0, 2), (1, 1, 0, 2)])

    def test_a_promise_is_built_at_the_last_merge_its_evidence_cites_and_written_when_its_spec_merged(self):
        one = "## Acceptance criteria\n- [{0}] C01.1 **new** — a.\n- [{0}] C01.2 **new** — b.\n- [{0}] C01.3 **hold** — c.\n"
        two = "## Acceptance criteria\n- [ ] C02.1 **new** — a.\n- [ ] C02.2 **new** — b.\n- [ ] C02.3 **hold** — c.\n"
        repo = Repo().merge({"specs/day-01-a.md": one.format(" ")})
        repo.merge({"src/a.py": "a = 1\n"}).merge({"src/b.py": "b = 1\n"})
        repo.merge({"specs/day-01-a.md": one.format("x")}).merge({"specs/day-02-b.md": two}).merge({"src/c.py": "c = 1\n"})
        repo.snaps[5]["branch"] = "day-02/track-a-x"
        days = [dict(day=1, status="done", tracks=["A", "B"],
                     prs=[dict(number=1, kind="code"), dict(number=2, kind="code"), dict(number=3, kind="close")]),
                dict(day=2, status="active", tracks=["A", "B"], tracks_merged=["A"],
                     track_work=dict(A="The first: C02.1", B="The second: C02.2"),
                     prs=[dict(number=4, kind="spec"), dict(number=5, kind="code")])]
        index = [dict(id="C01.1", day=1, ticked=True, prs=[1], track="A"),
                 dict(id="C01.2", day=1, ticked=True, prs=[1, 2], track="B"),
                 dict(id="C01.3", day=1, ticked=True, prs=[], track=None),     # cites no PR: built at its day's close
                 dict(id="C02.1", day=2, ticked=False, prs=[], track="A"),     # the open day: built when its track merged
                 dict(id="C02.2", day=2, ticked=False, prs=[], track="B"),
                 dict(id="C02.3", day=2, ticked=False, prs=[], track=None)]
        try:
            got = repo.inside(lambda blobs: sd.look_ahead(repo.snaps, days, index, [1, 2], blobs))
        finally:
            repo.close()
        self.assertEqual([(c["pr"], c["built"], c["written"], c["got"]) for c in got["columns"]], [
            (None, 0, 3, []), (1, 1, 3, ["C01.1"]), (2, 2, 3, ["C01.2"]), (3, 3, 3, ["C01.3"]),
            (4, 3, 6, []), (5, 4, 6, ["C02.1"])])
        self.assertEqual((got["built"], got["written"]), (4, 6))
        self.assertEqual(got["pending"], dict(day=2, tracks=[dict(track="B", ids=["C02.2"])], at_close=["C02.3"]))


if __name__ == "__main__":
    unittest.main()
