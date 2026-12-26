# The earned counts can be waived

## What changes
`driver.json` takes an optional `waive_earned_counts`, true or false; absent is false. When it is
true and the level in force is 2 or 3, the three checks that read an earned count are skipped:
level 2's start (15 pull requests in a row), level 2's merge (the same count, read again before
each merge) and level 3's start (two phases in a row at level 2). `on` then says each waived
count, as `status` reads it, before the session, and the switch log's `on` line carries
`waived_counts: true`. Nothing else is waived: the review, the container, `main`'s protection,
each Defect line's `found`, the path check, the driver's own repository and the reviewed head are
checked as before, and an escape still lowers the level. Before, nothing could waive a count: a
project with no run log could not run above level 1.

## Why
The maintainer asked on 2026-12-26 for a first run at level 3 on a new project, woordjes, as a
test, and chose to build the setting here, as a pull request. A new project has a fresh state
folder, so its counts are 0 of 15 and 0 of 2, and the counts are earned only by runs at the
level below. `plan.md`, "Levels", gives the count as the way into each level; this change adds
the exception there, in the same pull request.

## Acceptance criteria
Tick each box in this PR once its evidence is in the PR body; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").
- [x] S-waive-earned-counts.1 **new** — `config.problems` gives the one line `cannot start:
      driver.json's waive_earned_counts must be true or false` for the values 1, "true", null
      and [], and no line for true, for false and for an absent key.
      Test: `WaiveCountsConfigTest.test_true_or_false`.
      Red today: the key is not read, so the four bad values give no line.
      broken: the config takes any value for waive_earned_counts → AssertionError: differs: "true", 1, [], null
      Plan: none — the maintainer's decision of 2026-12-26; "Levels" says so in this PR
- [x] S-waive-earned-counts.2 **new** — `on` at level 2 with `waive_earned_counts` true and a
      run log that counts 14 (`LevelInForceTest`'s set-up, seeded with 14) is not refused: one
      session starts, the only line that begins `level 2: waived` or `level 3: waived` is
      `level 2: waived count: 14 of 15 pull requests in a row merged without a change asked`,
      and the switch log's first line is event "on" with `waived_counts` true and no
      `waived_checks`.
      Test: `WaiveCountsTest.test_level_2_starts_below_the_count`.
      Red today: `on` exits 2 with the count's line, no session and no switch line.
      broken: the waiver never read from the config → AssertionError: differs: code, on, refused, said, sessions
      broken: the on line carries no waived_counts → AssertionError: differs: on
      Plan: none — the maintainer's decision of 2026-12-26; "Levels" says so in this PR
- [x] S-waive-earned-counts.3 **new** — In the same run the driver asks the merge of #12 on the
      reviewed head, once, and the run log holds no `level` line ("waits for the maintainer").
      Test: `WaiveCountsTest.test_merges_below_the_count`.
      Red today: no merge is asked, the run was refused at its start.
      broken: the merge checks the count under the waiver → AssertionError: differs: merges, waits
      Plan: none — the maintainer's decision of 2026-12-26; "Levels" says so in this PR
- [x] S-waive-earned-counts.4 **new** — The count alone is waived at the start: `on` at level 2
      with `waive_earned_counts` true, a run log that counts 14 and no `review` key
      (`LevelStartTest.test_needs_review`'s set-up) exits 2 with exactly one line, the review's,
      starts no session, creates no issue and reads no protection.
      Test: `WaiveCountsTest.test_the_other_checks_still_refuse`.
      Red today: two lines, the review's and the count's.
      broken: the waiver skips the review's line too → AssertionError: differs: api, code, issues, lines, sessions
      Plan: P52 "Level 2 now needs the sessions in the container"
- [x] S-waive-earned-counts.5 **new** — `on` at level 3 with `waive_earned_counts` true and a
      run log that counts 15 pull requests and 1 phase (`Level3StartTest.test_needs_two_phases`'s
      set-up) is not refused: one session starts, its start line carries level 3, one merge is
      asked, the waived lines are `level 2: waived count: 15 of 15 pull requests in a row merged
      without a change asked` then `level 3: waived count: 1 of 2 phases in a row at level 2 with
      no escape, no merge by hand and no step at level 1`, and the switch log's first line is
      event "on" with `waived_counts` true.
      With no run log at all, a new project's state, the two lines say `0 of 15` and `0 of 2`
      and one session starts.
      Test: `WaiveCountsLevel3Test.test_level_3_starts_below_two_phases` and
      `WaiveCountsLevel3Test.test_no_run_log_starts_at_0`.
      Red today: `on` exits 2 with level 3's count line, no session and no merge.
      broken: level 3 checks its count under the waiver → AssertionError: differs: level, merges, on, refused, said
      broken: a missing run log read as a count under the waiver → FAILED (errors=1)
      Plan: none — the maintainer's decision of 2026-12-26; "Levels" says so in this PR
- [x] S-waive-earned-counts.6 **hold** — Without the key the three checks refuse as before, and
      `waive_earned_counts` false or a level in force of 1 waives nothing: at level 2 with false
      and a count of 14 `on` exits 2 with the count's line; at level 1 with true, `on` says no
      waived line, its switch line is event "on" alone, and no merge is asked.
      Test: `LevelStartTest.test_needs_the_count`, `LevelMergeTest.test_count_fallen_waits`,
      `Level3StartTest.test_needs_two_phases`, `WaiveCountsTest.test_false_waives_nothing` and
      `WaiveCountsTest.test_level_1_waives_nothing`.
      broken: the counts said at level 1 → AssertionError: differs: on, said
      broken: false read as a waiver → AssertionError: differs: api, code, issues, lines, sessions
      broken: the count not checked without the key → AssertionError: differs: 0, 1, 2, 3, 4
      Plan: P52 "15 PRs in a row merged at level 1 without the maintainer asking for a change"; N40 "two phases in a row at level 2 with no escape, no merge by hand and no step at level 1"

## Verify
```bash
python -m unittest driver.tests.test_waive_counts driver.tests.test_level_2_start driver.tests.test_level_2_merge driver.tests.test_level_3
```

## Notes
- `status` does not say that the counts are waived: it prints the counts as before. The record
  of a waiver is `on`'s lines and the switch log's `on` line.
- **A run under the waiver still counts.** `status` counts merges and phases from the run log
  alone and reads no waiver, so after 15 merges and two phases run this way the key can be
  removed and both levels start as if earned. For a project that is to earn its level, start
  from a fresh state folder once the test is over.
- A count that is met is still said (`15 of 15`): the line reports the setting and the count,
  not whether the count was short.
- Of "nothing else is waived", only the review's line is tested with the key (criterion 4).
  The container, the protection and the `found` lines at the start, and the driver's own
  repository and the reviewed head at the merge, run the code they ran before, which no
  condition of this change wraps; no test runs them with the key.
- At level 3 with the key, `steps` no longer reads the switch log a second time; the first
  read, for the level in force, has already refused when it cannot be read.
- No `Replaces:`: C13.7, C13.10 and C16.14 are true as written, on a config without the key,
  and their tests are unedited (criterion 6). This is the writer's reading of
  `specs/README.md`, "Rules"; no auditor read it.
- The merge reads the waiver from `args`, where `once.run` puts it beside the config's level:
  `level_2_merge` gets no config, `wait_merge` is listed at its size in
  `tooling/gates/code-size.json`, and the line that builds its `level2` is the find of a
  recorded break of Day 16.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: track-reviewer ·
  the brief's first design rewrote six lines that recorded breaks of Days 13, 15 and 16 find, so
  CI's replay of them would have failed; changed before any code to leave each line as it is.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: track-reviewer ·
  the spec and `plan.md` said a level run under the waiver says nothing about the counts, but
  `status` counts those runs; both now say so. Fixed in this PR.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: track-reviewer ·
  the brief counted a run's sessions from every start record, so the 14 seeded ones made 15 for
  1; fixed in the brief before it was sent.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: track-reviewer ·
  the brief's seen-red command expected `differs: `, which one red test of five satisfies;
  changed to the count of failures, and each test is seen red alone for this PR.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: track-reviewer ·
  the brief's list of tests to run left out six files that run `on` at level 2 or 3 or read the
  `on` line; added before it was sent.
- **Defect** — found: self · cause: spec · made: none · catchable: track-reviewer · the brief
  listed six finds of recorded breaks and missed a seventh, Day 13's count line in
  `level_2_refusals`; the implementer found it and wrote `waivers`' count another way.
- **Defect** — found: self · cause: spec · made: none · catchable: self · the brief told the
  implementer to nest the count's `if` one deeper, which the style check refuses (a nested `if`
  to be joined); the implementer moved the run log's read inside the new `if` as well.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: track-reviewer ·
  no test ran the waiver on a state folder with no run log, a new project's state, so a crash
  there would have passed all seven; `test_no_run_log_starts_at_0` added in this PR.
- **Defect** — found: track-reviewer · cause: process · made: none · catchable: track-reviewer ·
  the pull request's draft said more than the diff shows in three places (a test of "exactly the
  other lines", "never mistaken for one that was earned", six lines for seven); reworded
  before it was opened.
