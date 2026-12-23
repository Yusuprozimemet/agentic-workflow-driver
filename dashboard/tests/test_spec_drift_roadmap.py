"""The roadmap: the run order, each Day's status and the next step.

    python dashboard/tests/test_spec_drift_roadmap.py
"""
import os
import subprocess
import tempfile
import unittest

from test_spec_drift import HERE, sd, Repo, a_day


class RoadmapTest(unittest.TestCase):
    """Where the dashboard says the work is: the run order plan.md gives, and what counts as done."""

    PLAN = """## Day-by-day specs

Days keep their numbers; they run in this order:

1. The record fix and the platform step (new day specs, numbered from 38).
2. Phase 3: Days 18, 19, 17, 20.
3. Phase 4: the profile endpoint out of Day 24 first, then Days 21, 22, 23, the rest of 24.
4. Phase 5: Days 26, 27, 25, 28. **Stop and evaluate.**
5. Phases 6–7 (Days 29–37): rewritten after the evaluation, or not started.
"""

    def test_a_spec_change_must_touch_a_spec(self):
        self.assertEqual(sd.kind("Spec change: every criterion is new or hold", "specs/criterion-kinds",
                                 ["specs/README.md", "specs/_template.md"]), "other")
        self.assertEqual(sd.kind("Day 16 spec change: checks", "day-16/spec-x", ["specs/day-16-cutover.md"]), "spec")
        self.assertEqual(sd.kind("Plan change: seam first", "plan/course", ["plan.md"]), "spec")
        self.assertEqual(sd.kind("Add spec-drift.py", "tooling/spec-drift-script", []), "other")

    def test_code_is_a_track_and_an_early_day_has_no_exception(self):
        self.assertEqual(sd.kind("Day 01 track A: the harness", "day-01/track-a-harness"), "code")
        self.assertEqual(sd.kind("Day 01: the harness", "day-01/harness"), "other")
        self.assertEqual(sd.kind("Day 02: a fix", "day-02/fix"), "other")

    def test_a_close_is_named_by_the_word_tick_not_by_its_letters_inside_another_word(self):
        # #96's title held "yardsticks", and the page drew a dashboard PR as Day 7's close.
        self.assertEqual(sd.kind("Dashboard: each promise's abilities and the plan's yardsticks, as data",
                                 "dashboard/promise-abilities-and-yardsticks"), "other")
        self.assertEqual(sd.kind("Day 06: tick C06.1-C06.13 with evidence", "day-06/evidence"), "close")
        self.assertEqual(sd.kind("Day 06: criteria ticked", "day-06/evidence"), "close")
        self.assertEqual(sd.kind("Day 06 close: the Notes", "day-06/close-the-day"), "close")

    def test_a_commit_with_no_pr_keeps_its_subject_and_a_repo_without_main_says_so(self):
        repo = Repo().merge({"plan.md": "# Plan\n"})
        self.addCleanup(repo.close)
        repo.git("commit", "--amend", "-q", "-m", "Start the toy project")
        repo.git("branch", "-M", "trunk")
        try:
            said = repo.inside(lambda blobs: sd.snapshots({}))
        except SystemExit as e:
            said = str(e)
        except subprocess.CalledProcessError as e:
            said = f"git exited {e.returncode}"
        self.assertEqual(said, "spec-drift.py reads the branch main, and this repository has none: git branch -m main")
        repo.git("branch", "-M", "main")
        snaps = repo.inside(lambda blobs: sd.snapshots({}))
        self.assertEqual([(s["pr"], s["title"]) for s in snaps], [(None, "Start the toy project")])

    def test_a_merge_is_named_by_its_full_sha(self):
        # The cache is keyed by it: git's short form grows with the repository, and every key then misses.
        repo = Repo().merge({"plan.md": "# Plan\n"})
        self.addCleanup(repo.close)
        repo.git("branch", "-M", "main")
        snaps = repo.inside(lambda blobs: sd.snapshots({}))
        self.assertEqual([len(s["sha"]) for s in snaps], [40])

    def test_a_squash_commit_reads_the_merged_pr_like_a_merge(self):
        repo = Repo().merge({"plan.md": "# Plan\n"})
        self.addCleanup(repo.close)
        repo.git("branch", "-M", "main")
        repo.git("commit", "--allow-empty", "-q", "-m", "Day 01 track A: thing (#5)")
        prs = {5: dict(number=5, state="MERGED", headRefName="day-01/track-a-thing",
                       title="Day 01 track A: thing")}
        squash = repo.inside(lambda blobs: sd.snapshots(prs))[-1]
        repo.git("checkout", "-q", "-b", "side")
        repo.git("commit", "--allow-empty", "-q", "-m", "side")
        repo.git("checkout", "-q", "main")
        repo.git("merge", "--no-ff", "-q", "side", "-m", "Merge pull request #5 from side")
        merge = repo.inside(lambda blobs: sd.snapshots(prs))[-1]
        self.assertEqual((squash["pr"], squash["title"], squash["branch"]),
                         (5, prs[5]["title"], prs[5]["headRefName"]))
        self.assertEqual(sd.kind(squash["title"], squash["branch"]), sd.kind(merge["title"], merge["branch"]))
        self.assertEqual(sd.kind(squash["title"], squash["branch"]), "code")

    def test_a_squash_subject_without_a_merged_pr_keeps_the_subject(self):
        repo = Repo().merge({"plan.md": "# Plan\n"})
        self.addCleanup(repo.close)
        repo.git("branch", "-M", "main")
        subject = "Day 01 track A: thing (#5)"
        repo.git("commit", "--allow-empty", "-q", "-m", subject)
        for prs in ({}, {5: dict(number=5, state="OPEN", title="other", headRefName="day-01/track-a-thing")}):
            with self.subTest(prs=prs):
                snap = repo.inside(lambda blobs: sd.snapshots(prs))[-1]
                self.assertEqual((snap["pr"], snap["title"], snap["branch"]), (None, subject, ""))

    def test_a_two_parent_commit_with_a_squash_subject_is_not_a_pr(self):
        repo = Repo().merge({"plan.md": "# Plan\n"})
        self.addCleanup(repo.close)
        repo.git("branch", "-M", "main")
        repo.git("checkout", "-q", "-b", "side")
        repo.git("commit", "--allow-empty", "-q", "-m", "side")
        repo.git("checkout", "-q", "main")
        subject = "Day 01 track A: thing (#5)"
        repo.git("merge", "--no-ff", "-q", "side", "-m", subject)
        prs = {5: dict(number=5, state="MERGED", title="other", headRefName="day-01/track-a-thing")}
        snap = repo.inside(lambda blobs: sd.snapshots(prs))[-1]
        self.assertEqual((snap["pr"], snap["title"], snap["branch"]), (None, subject, ""))

    def test_phases_are_the_plans_headings_and_stops_the_days_its_list_marks(self):
        plan = """# Toy plan

### Phase 0 — Lay the ground
### Phase 2 – Build it (later)

## Day-by-day specs

1. Phase 0: Days 3, 1, 2. **Stop and evaluate.**
2. Phase 2: Days 4-6. **Stop and evaluate.**
3. Phase 2: Day 7.

## Course correction after Phase 0

Go on.
"""
        self.assertEqual(sd.phases(plan), ["Lay the ground", "", "Build it (later)"])
        self.assertEqual(sd.stops(plan), [2, 6])  # Day 2's stop, lifted since, is still marked
        self.assertEqual(sd.run_order(plan, list(range(1, 8)))[1], 6)
        self.assertEqual((sd.phases("# Plan\n"), sd.stops("# Plan\n")), ([], []))

    def test_where_we_are_has_a_row_per_phase_with_its_days_its_stop_and_the_unwritten_days_names(self):
        plan = """# Toy plan

## Phases

### Phase 1 — Build it
- Day 3: the reviewer (item 7).
- Day 4: the trial's record at level 2: what merged, what
  parked.

## Course correction after Phase 0

Go on.

## Day-by-day specs

1. Phase 0: Days 1-2. **Stop and evaluate.**
2. Phase 1: Days 3-4. **Stop and evaluate.**
3. Phase 2: numbered from 5.
4. Phase 9: Days 8-9. **cut**
"""
        out = sd.where_rows(plan, [0, 1, 2, 5, 6])
        self.assertEqual([(r["phase"], r["days"], r["stop"], r["lifted"], r["from_day"], r["cut"]) for r in out["rows"]],
                         [(None, [0], None, False, None, False), (0, [1, 2], 2, True, None, False),
                          (1, [3, 4], 4, False, None, False), (2, [5, 6], None, False, 5, False), (9, [8, 9], None, False, None, True)])
        self.assertEqual(out["names"], {"3": "the reviewer", "4": "the trial's record at level 2"})
        self.assertEqual(sd.where_rows("# Plan\n", []), dict(rows=[], names={}))

    def test_a_course_corrections_entry_naming_the_phase_lifts_its_stop(self):
        # a pilot, Day 4: the stop's decisions went under the template's "Course corrections",
        # and Days 2, 4 and 5 ran under "Day 03 is done: stop".
        plan = ("# Plan\n\n## Course corrections\n\n<!-- A stop's decision, e.g. after Phase 0. -->\n\n{}\n"
                "## Day-by-day specs\n\n1. Phase 0: Days 3, 1. **Stop and evaluate.**\n2. Phase 1: Days 2, 4.\n")
        stop = lambda entry: sd.run_order(plan.format(entry), list(range(1, 5)))[1]
        self.assertEqual([stop(""), stop("- **Phase 0 stop:** go on.\n"), stop("- **Phase 10 stop:** go on.\n")],
                         [1, None, 1])  # the comment's "Phase 0" lifts nothing

    def test_naming_the_phase_in_passing_lifts_no_stop(self):
        # bearing, Day 4: a correction written before Day 2 mentioned Phase 1, and the stop read as lifted.
        plan = ("# Plan\n\n## Course corrections\n\n{}\n"
                "## Day-by-day specs\n\n1. Phase 0: Day 1.\n2. Phase 1: Days 2-4. **Stop and evaluate.**\n"
                "3. Phase 2: Days 5-7.\n")
        stop = lambda entry: sd.run_order(plan.format(entry), [])[1]
        self.assertEqual([stop("### 2026-11-04: after the Phase 0/1 audit\n\nPhase 1 keeps its days.\n"),
                          stop("### 2026-11-05: Course correction after Phase 1\n\nGo on.\n"),
                          stop("### 2026-11-05: Course correction after Phase 10\n")],
                         [4, None, 4])

    def test_the_plan_templates_list_marks_its_stop_once_filled(self):
        with open(os.path.join(HERE, "..", "..", "plan.md"), encoding="utf-8") as f:
            plan = f.read()
        if not plan.startswith("# <Project> plan"):
            self.skipTest("plan.md is filled in")
        self.assertEqual((sd.phases(plan), sd.stops(plan)), (["<name>", "<name>"], []))  # no day yet
        filled = plan.replace("Days <NN>, <NN>.", "Days 1, 2.").replace("Days <NN>-<NN>.", "Days 3-5.")
        self.assertEqual((sd.stops(filled), sd.run_order(filled, [])), ([2], ([1, 2, 3, 4, 5], 2)))

    def test_the_run_order_is_the_plans(self):
        order, stop = sd.run_order(self.PLAN, list(range(1, 38)))
        self.assertEqual(order[:17], list(range(1, 17)) + [sd.PLATFORM])
        self.assertEqual(order[17:29], [18, 19, 17, 20, 21, 22, 23, 24, 26, 27, 25, 28])
        self.assertEqual(order[29:], list(range(29, 38)))
        self.assertEqual(stop, 28)
        self.assertEqual(sd.run_order(self.PLAN, list(range(1, 40)))[0][16:18], [38, 39])

    def test_a_day_under_10_is_a_day_and_only_a_phase_number_is_not(self):
        plan = "## Day-by-day specs\n\n1. Phase 0: Days 3, 1, 2. **Stop and evaluate.**\n2. Phase 1: Days 4-5.\n"
        self.assertEqual(sd.run_order(plan, [1, 2, 3, 4, 5]), ([3, 1, 2, 4, 5], 2))

    def test_the_first_stop_not_lifted_is_the_one_work_waits_at(self):
        # bearing's plan, stops at Days 4 and 10: the last one won, so Day 5 was offered after Day 4.
        plan = ("## Day-by-day specs\n\n1. Phase 0: Day 1.\n2. Phase 1: Days 2-4. **Stop and evaluate.**\n"
                "3. Phase 2: Days 5-7.\n4. Phase 3: Days 8-10. **Stop and evaluate.**\n5. Phase 4: Days 11-12.\n")
        lift = "## Course corrections\n\n- **Phase 1 stop:** go on.\n\n"
        self.assertEqual([sd.run_order(plan, [])[1], sd.run_order(lift + plan, [])[1]], [4, 10])

    def test_the_source_projects_plan_runs_in_its_order(self):
        # The source project's list as it ended: phase numbers inside words and after "after".
        plan = """## Day-by-day specs

1. The record fix and the platform step (new day specs, numbered from 38).
2. Phase 3: Days 18, 19, 17, 20.
3. Phase 4: Day 41 (the profile endpoint and user id, split out of Day 24) first, then Days 21, 22
   (no dual write), 23, 24.
4. Phase 5: Days 26, 27, 25, 28. **Stop and evaluate.**
5. The cleanup day (course correction after Phase 5), Day 42; done.
6. Phase 7 for the cloud, in this order: Days 32, 33 (the code before the cloud), 36 (the services in
   the cloud), 34, 35; done.
7. Phase 6 (Days 29–31): **cut** after Phase 7 (*Phase 7 outcome*).
8. The close-out day, Day 43: the end-of-Phase-7 audits' findings; done.

## Course correction after Phase 5

The cleanup day first.
"""
        specs = list(range(1, 37)) + list(range(38, 44))  # its specs: no Day 37; Days 29-31 written, then cut
        order, stop = sd.run_order(plan, specs)
        self.assertEqual(order, list(range(1, 17)) + [38, 39, 40, 18, 19, 17, 20, 41, 21, 22, 23, 24, 26, 27, 25, 28,
                                                      42, 32, 33, 36, 34, 35, 43])
        self.assertIsNone(stop)

    def test_the_days_out_of_order_are_those_that_break_the_rising_run(self):
        order = list(range(1, 17)) + [38, 39, 40, 18, 19, 17, 20, 21, 26, 27, 25, 28, sd.PLATFORM]
        self.assertEqual(sd.out_of_order(order), [38, 39, 40, 17, 25])
        self.assertEqual(sd.out_of_order(list(range(1, 10))), [])
        self.assertEqual(sd.out_of_order([]), [])

    def test_a_plan_and_its_specs_parse(self):
        root = tempfile.mkdtemp()
        os.mkdir(os.path.join(root, "specs"))
        for n in range(10, 19):
            open(os.path.join(root, "specs", f"day-{n}-x.md"), "w").close()
        with open(os.path.join(root, "plan.md"), "w", encoding="utf-8") as f:
            f.write("## Day-by-day specs\n\n1. Phase 2: Days 12, 11, 13.\n"
                    "2. Phase 3: Days 14, 15. **Stop and evaluate.**\n3. Phase 4 (Days 16–17): **cut**.\n"
                    "4. Phase 5: Day 18.\n\n## Course correction after Phase 3\n\nGo on.\n")
        with open(os.path.join(root, "plan.md"), encoding="utf-8") as f:
            plan = f.read()
        days = sorted({sd.day_of(n) for n in os.listdir(os.path.join(root, "specs")) if sd.day_of(n)})
        order, stop = sd.run_order(plan, days)
        self.assertEqual(sorted(d for d in order if d not in sd.PLACEHOLDERS), [d for d in days if d not in (16, 17)])
        self.assertIsNone(stop)  # evaluated: the plan has the course correction after Phase 3

    def test_the_cleanup_day_comes_after_the_stop_once_it_is_evaluated(self):
        plan = self.PLAN.replace("5. Phases 6–7 (Days 29–37): rewritten after the evaluation, or not started.",
                                 "5. The cleanup day: its spec is written next, numbered\n"
                                 "   after the last.\n"
                                 "6. Phases 6–7 (Days 29–37).") + "\n## Course correction after Phase 5\n\nCleanup first.\n"
        order, stop = sd.run_order(plan, list(range(1, 39)))
        self.assertIsNone(stop)
        self.assertEqual(order[order.index(28) + 1], sd.CLEANUP)
        days = sd.settle([a_day(28, kinds=["close"]), a_day(29)], [28, sd.CLEANUP, 29])
        self.assertEqual(sd.next_step(days, [], [28, sd.CLEANUP, 29], None, sd.unwritten_lines(plan)),
                         'Day 30: write its day spec (plan.md: "The cleanup day: its spec is written next, numbered after the last.")')
        days[0]["phase"], days[1]["phase"] = 5, 6
        self.assertEqual(sd.unwritten(days, [28, sd.CLEANUP, 29]),
                         dict(day=30, phase=5, title="The cleanup day"))  # the roadmap shows it after Day 28
        self.assertIsNone(sd.unwritten(days, [28, 29]))
        order, _ = sd.run_order(plan, list(range(1, 40)))
        self.assertEqual(order[order.index(28) + 1], 39)  # written: the day takes the placeholder's place
        self.assertEqual(sd.run_order(plan.split("\n## Course correction")[0], list(range(1, 42)))[1], 28)

    def test_a_cut_phase_leaves_the_order_and_the_close_out_day_comes_last(self):
        plan = self.PLAN.replace("5. Phases 6–7 (Days 29–37): rewritten after the evaluation, or not started.",
                                 "5. Phase 7: Days 32-35.\n"
                                 "6. Phase 6 (Days 29–31): **cut** after Phase 7.\n"
                                 "7. The close-out day, numbered after the last.") + "\n## Course correction after Phase 5\n"
        order, stop = sd.run_order(plan, list(range(1, 36)))
        self.assertNotIn(29, order)  # not first, as a day the list does not name would be
        self.assertEqual(order[-2:], [35, sd.CLOSEOUT])
        days = sd.settle([a_day(35, kinds=["close"]), a_day(36)], [35, sd.CLOSEOUT])
        days[0]["phase"] = 7
        self.assertEqual(sd.next_step(days, [], [35, sd.CLOSEOUT], None, sd.unwritten_lines(plan)),
                         'Day 37: write its day spec (plan.md: "The close-out day, numbered after the last.")')
        self.assertEqual(sd.unwritten(days, [35, sd.CLOSEOUT]), dict(day=37, phase=7, title="The close-out day"))
        order, _ = sd.run_order(plan, list(range(1, 36)) + [39])  # after the last named, Day 38
        self.assertEqual(order[-1], 39)  # written: the day takes the placeholder's place
        self.assertEqual(sd.run_order(plan.replace("**cut**", "cut"), list(range(1, 36)))[0][-4:-1], [29, 30, 31])

    def test_a_higher_number_does_not_finish_a_day_that_runs_later(self):
        days = sd.settle([a_day(17), a_day(18, kinds=["code"])], [18, 17])
        self.assertEqual([d["status"] for d in days], ["provisional", "active"])  # 17 waits for 18

    def test_a_planned_day_without_a_spec_is_next_to_write(self):
        plan = "## Day-by-day specs\n\n1. Phase 1: Days 10-12.\n"
        order, _ = sd.run_order(plan, [10, 12])
        self.assertEqual(order, [10, 11, 12])  # plan.md lists Day 11; specs/ has no file for it
        days = sd.settle([a_day(10), a_day(12)], order)
        self.assertEqual(sd.next_step(days, [], order, None),
                         "Day 10: read the spec against the code, then the spec-change PR")  # as before
        days = sd.settle([a_day(10, kinds=["close"]), a_day(12)], order)
        self.assertEqual([d["status"] for d in days], ["done", "provisional"])  # none active: between days
        self.assertEqual(sd.next_step(days, [], order, None),
                         "Day 11: write its day spec (plan.md lists it, specs/ has none)")

    def test_an_unwritten_day_quotes_the_plan_item_it_comes_from(self):
        plan = ("## Day-by-day specs\n\n1. Phase 1: Days 1-2.\n2. A step the plan adds, numbered\n"
                "   from 20.\n3. One more day, numbered after the last.\n")
        self.assertEqual(sd.unwritten_lines(plan), {sd.PLATFORM: "A step the plan adds, numbered from 20.",
                                                    sd.CLEANUP: "One more day, numbered after the last."})
        order, _ = sd.run_order(plan, [1, 2])
        days = sd.settle([a_day(1, kinds=["close"]), a_day(2, kinds=["close"])], order)
        self.assertEqual(sd.next_step(days, [], order, None, sd.unwritten_lines(plan)),
                         'Day 20: write its day spec (plan.md: "A step the plan adds, numbered from 20.")')
        order, _ = sd.run_order(plan, [1, 2, 20])
        days = sd.settle([a_day(1, kinds=["close"]), a_day(2, kinds=["close"]), a_day(20, kinds=["close"])], order)
        self.assertEqual(sd.next_step(days, [], order, None, sd.unwritten_lines(plan)),
                         'Day 21: write its day spec (plan.md: "One more day, numbered after the last.")')

    def test_a_finished_day_with_boxes_open_is_closed_not_done(self):
        days = sd.settle([a_day(1, ticked=0, total=7), a_day(2), a_day(3, kinds=["code"])], [1, 2, 3])
        self.assertEqual([d["status"] for d in days], ["closed", "done", "active"])

    def test_a_split_close_ends_the_day_only_with_its_last_part(self):
        part1 = a_day(43, ticked=1, total=27, kinds=["close"], titles=["Day 43 close, part 1: the ledger"])
        self.assertEqual(sd.settle([part1], [43])[0]["status"], "active")  # #428: boxes still open
        part2 = a_day(43, ticked=27, total=27, kinds=["close", "close"], titles=["Day 43 close, part 1", "Day 43 close, part 2"])
        self.assertEqual(sd.settle([part2], [43])[0]["status"], "done")
        whole = a_day(5, ticked=5, total=7, kinds=["close"], titles=["Day 05: tick the boxes"])
        self.assertEqual(sd.settle([whole], [5])[0]["status"], "closed")  # one close, boxes left open

    def test_the_next_step_is_the_platform_then_the_stop(self):
        days = sd.settle([a_day(16, kinds=["close"]), a_day(17)], [16, sd.PLATFORM, 17])
        lines = {sd.PLATFORM: "New day specs, numbered from 38."}
        self.assertEqual(sd.next_step(days, [], [16, sd.PLATFORM, 17], None, lines),
                         'Day 38: write its day spec (plan.md: "New day specs, numbered from 38.")')
        days = sd.settle([a_day(28, kinds=["close"]), a_day(29)], [28, 29])
        self.assertIn("stop and evaluate", sd.next_step(days, [], [28, 29], 28))

    def test_with_no_day_specs_the_next_step_is_not_that_every_day_is_done(self):
        # The empty starter read "Every day is done." with 0 days.
        self.assertEqual(sd.next_step([], [], [], None),
                         "No day specs yet: fill in plan.md, then write the first day's spec (specs/README.md).")
        self.assertEqual(sd.next_step(sd.settle([a_day(1, kinds=["close"])], [1]), [], [1], None), "Every day is done.")

    def test_a_track_the_spec_gives_no_pr_is_the_next_step_only_until_a_later_track_merges(self):
        # L2 (#374): Day 24's Track 0, "live checks ... (no PR)", was the next step from the spec's
        # merge to the close: no branch can merge for it, so it never left the list.
        day = dict(a_day(24), status="active", prs=[dict(kind="spec")], tracks=["0", "A", "B", "L"],
                   track_work={"0": "live checks of the buttons (no PR)", "A": "the buttons", "B": "the start",
                               "L": "the live day (no PR)"})
        self.assertEqual(sd.next_step([day], [], [24], None), "Day 24 Track 0: live checks of the buttons (no PR)")
        day["tracks_merged"] = ["A"]
        self.assertEqual(sd.next_step([day], [], [24], None), "Day 24 Track B: the start")
        day["tracks_merged"] = ["A", "B"]  # no track after L has merged: it is still owed
        self.assertEqual(sd.next_step([day], [], [24], None), "Day 24 Track L: the live day (no PR)")
        # a track that only has no branch yet is still owed, in the table's order
        day["track_work"]["0"], day["tracks_merged"] = "the tests", ["A"]
        self.assertEqual(sd.next_step([day], [], [24], None), "Day 24 Track 0: the tests")

    def test_a_days_name_from_the_plan_reaches_the_ring_and_is_not_cut_inside_backticks(self):
        # D3 (#374): the names were stored under numbers and the views look them up under text, as
        # JSON gives them, so the views the same run builds found none; and Day 21's name was cut at
        # the full stop of its `.git`.
        plan = ("# Toy plan\n\n## Phases\n\n### Phase 1 — Build it\n- Day 3: the host's own `.git` (H20.1): no hook\n"
                "  runs.\n- Day 4: watch and stop: the bot.\n\n## Day-by-day specs\n\n1. Phase 1: Days 3-4.\n")
        where = sd.where_rows(plan, [])
        self.assertEqual(where["names"], {"3": "the host's own `.git`", "4": "watch and stop"})
        ring = sd.where_ring(dict(meta=dict(where=where), order=[3, 4]))
        self.assertEqual([s["name"] for s in ring["slots"]], ["the host's own .git", "watch and stop"])

    def test_numbered_tracks_are_their_own_and_a_split_track_is_its_letter(self):
        tracks_section = """| Track | Owner | Work |
|---|---|---|
| 0 | | Work |
| A1 | | Work |
| A2 | | Work |
| B | | Work |"""
        self.assertEqual(sd.track_names(tracks_section), ["0", "A1", "A2", "B"])
        self.assertEqual(sd.merged_tracks(["day-39/track-0-x", "day-39/track-a1-key"], ["0", "A1", "A2", "B"]),
                         ["0", "A1"])
        self.assertEqual(sd.merged_tracks(["day-15/track-c1-rate", "day-15/track-c2-cors", "day-38/track-c-fix-harness"],
                                          ["0", "A", "B", "C", "D"]),
                         ["C"])
        self.assertEqual(sd.merged_tracks(["day-39/spec-written"], ["0", "A1", "A2", "B"]), [])
        # A track split again past the gate (Day 17's B1 into b1a..b1c): the letter after the digits
        # is a part of that track, not a track of its own.
        self.assertEqual(sd.merged_tracks(["day-17/track-b1a-service-key", "day-17/track-b1c-trusted-callers",
                                           "day-17/track-b2b-internal-client-and-breaker"],
                                          ["0", "A1", "A2", "B1", "B2", "C1"]),
                         ["B1", "B2"])
        # A table that names the letter (Day 20's 0a, 0b) makes it a track of its own.
        self.assertEqual(sd.track_names("| 0a | | Work |\n| 0b | | Work |\n| A | | Work |"), ["0a", "0b", "A"])
        self.assertEqual(sd.merged_tracks(["day-20/track-0a-jobs-db-seams"], ["0a", "0b", "A"]), ["0a"])

    def test_a_branch_that_names_no_day_is_read_by_its_title(self):
        # #321, Day 28's Track D, came from a branch that named no day.
        pr = dict(headRefName="claude/focused-bell-qqwqdx",
                  title="ABC-82 Day 28 track D: stopping-point review, plan changed after Phase 5")
        self.assertEqual(sd.merged_tracks([sd.day_branch(pr)], ["0", "A1", "E", "D"]), ["D"])
        # A day's own branch wins over its title, and a title that names no track changes nothing.
        own = dict(headRefName="day-28/track-e-ABC-84-account-healthcheck", title="Day 28 track D: wrong")
        self.assertEqual(sd.day_branch(own), own["headRefName"])
        other = dict(headRefName="claude/focused-sagan-96xo1w", title="account-service README: pull the image")
        self.assertEqual(sd.day_branch(other), other["headRefName"])

    def test_own_day_is_the_day_the_branch_names_and_none_for_area_work(self):
        self.assertEqual(sd.own_day(dict(headRefName="day-07/track-a-x", title="t")), 7)
        self.assertIsNone(sd.own_day(dict(headRefName="dashboard/one-day-rule", title="Show one rule on every graph")))
        self.assertIsNone(sd.own_day(dict(headRefName="specs/status-day-05", title="t")))
        self.assertEqual(sd.own_day(dict(headRefName="claude/focused-bell", title="ABC-82 Day 28 track D: stopping-point review")), 28)


if __name__ == "__main__":
    unittest.main()
