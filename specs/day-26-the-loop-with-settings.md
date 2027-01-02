# Day 26 — The loop with settings

**Phase:** 6 · **Depends on:** Day 25 · **Expected PRs:** 4 (the spec change, Tracks A and B, the close)

## Goal
With two optional settings in `driver.json`, the driver at level 2 or 3 merges a pull request that
carries `Oversized:`, or that changes protected files the maintainer listed one by one, where
today it parks; every other check still decides, and the record names the setting each such merge
stood on (N66, N67).

## Why
`on` already goes from step to step; what ends it is a park. On woordjes (2026-12-27) six parks
were of the two kinds a fixed rule can answer: four pull requests carried `Oversized:` and two
touched a protected file. All six were merged, after an agent was asked each time. `plan.md`
("What to build", item 12; "Course correction after Phase 5") puts two settings in place of the
question. The agent for stuck sessions is Day 27.

What this spec decided where `plan.md` left it to the spec (each is in the spec-change PR's
"Where to look", for the maintainer to overrule):
- **The names.** `merge_oversized`, true or false; `merge_protected`, a list of file paths.
- **A folder is refused two ways:** an entry that ends in `/`, and an entry that is a folder in the
  project on disk (`docs`). Matching is by the exact path, so `docs` would lift nothing, but `on`
  would say it is in force.
- **A listed file that `human_only` does not cover is accepted** and lifts nothing: it never parked.
- **Below level 2 the settings are checked for their form and are otherwise silent:** `on` prints
  nothing about them and the switch log's `on` line does not carry them.
- **A merge that stood on a setting is the driver's merge** (`by` is `driver`), so `status` counts it
  toward the levels as any other.
- **Below level 2's count the pull request waits for the maintainer,** as any other does there, where
  today it parks: the setting replaces the park, and the count still decides who merges. A `/merge`
  from the phone may then merge it; that `merged` line has `by` `telegram` and no `settings`.
- **The folder check reads the config's `project`,** not a `--project` given on the command line, which
  `config.problems` does not see.
- **Only what was needed is named.** With both settings on, a pull request that only carries
  `Oversized:` names `merge_oversized` alone, and a plain one names none.

## In scope
- `driver/config.py`: the two keys, both optional, checked by `problems`.
- `driver/once.py`, `run`: the two values put on `args`, as `args.waive_counts` is today
  (`driver/once.py:85`): `args.merge_oversized` (False when absent) and `args.merge_protected`
  ([] when absent).
- `on`'s lines and the switch log's `on` line (`driver/night.py`, `steps`; `driver/level2.py`).
- `wait_merge`'s path check (`driver/loop.py`): the settings are read from `args`, with `getattr`
  and off when missing, and act only when `level2` is given, which is a level in force of 2 or 3.
- `runlog.merged`: an optional `settings` field.
- The pictures and sentences that say these pull requests always park: `docs/in-pictures.md` (the
  merge flow, the `driver.json` box, level 2's conditions, the states, the levels) and
  `docs/end-to-end.md` (the park box). No criterion reads them; Track B's PR body lists each sentence
  changed. The comment at the top of `driver/loop.py` says the same and changes with them.

## Out of scope
- An answer to a stuck session, its cost limit and its number of answers — Day 27.
- Any other park: `plan.md`, 3,000 files or more, red checks, a blocker, a moved head, a failed
  evidence run, a phase's end, a stopping point. They stay as they are.
- Patterns (`scripts/*.js`): an entry is one path, and `*` in it is only a character.
- The settings in `status`, in the phone's messages and in the run's report — nobody; the run log and
  the switch log are the record `plan.md` asks for.
- Any change to the driver's own `driver.json` or to a project's: turning a setting on is the
  maintainer's.

## Tracks

| Track | Owner | Work |
|---|---|---|
| A | implementer | C26.1–C26.3: the two keys checked, put on `args`, said by `on` and written to the switch log |
| B | implementer | C26.4–C26.10: the merge, its run-log line, the docs |

A first: a setting is said before anything acts on it. Between A and B, `on` says a setting is in
force that no merge reads yet; nobody turns one on before B has merged.

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

In the criteria, "the direct call" is `wait_merge` called as `LevelMergeTest.direct` calls it: #12,
15 merges in a row and a clean review of `HEAD` in the run log, `level2` given, `human_only`
`["docs/"]`, with the two settings set on `args` before the call. A test needs its own copy of that
helper: `driver/tests/test_level_2_merge.py` is frozen, and `direct` takes no `in_force`, no evidence
runs (C26.7 (d)) and no file rows in the fake gh's `api` (C26.5 (b), C26.6 (b) and (d); they are given
as `PathCheckTest.direct` gives them). "Both on" is `merge_oversized` true
and `merge_protected` `["docs/kit.md"]`.

- [x] C26.1 **new** — `config.problems` refuses a bad value of either key with one line for the key.
      `merge_oversized` of 1, `"true"`, null or []: `cannot start: driver.json's merge_oversized
      must be true or false`. `merge_protected` of `"docs/kit.md"`, null, `[1]`, `[""]`,
      `["docs/"]`, `["docs"]` where `docs` is a folder in the project, `["plan.md"]`,
      `["./docs/kit.md"]`, `["docs/../plan.md"]`, `["docs//kit.md"]`, `["../x"]`, `["."]`,
      `["docs\\kit.md"]`, `["/docs/kit.md"]` or the same path twice:
      `cannot start: driver.json's merge_protected must be a list of files, each once and as git
      writes its path: no folder, no plan.md`. No line for true, false, [], `["docs/kit.md"]`,
      `["docs/kit.md", ".github/workflows/ci.yml"]` and both keys absent. With `project` absent or 3
      and `["docs/kit.md"]` listed, only `project`'s own line is given and nothing is raised.
      Red today: neither key is read, so every bad value gives no line.
      Test: `MergeSettingsConfigTest.test_oversized_true_or_false`,
      `MergeSettingsConfigTest.test_protected_lists_files`.
      Plan: N66 "a folder and `plan.md` are refused in the list"
      Evidence: `MergeSettingsConfigTest.test_oversized_true_or_false` and `.test_protected_lists_files` in `driver/tests/test_merge_settings_config.py` pass on `main` at `108a6933`; landed in #460, seen red there on `9b320340`: `AssertionError: differs: oversized, protected`.
      broken: C26.1 merge_oversized takes any value → AssertionError: differs: "true", 1, [], null
      broken: C26.1 a folder on disk is accepted → AssertionError: differs: a folder on disk, relative folder
      broken: C26.1 a path git never writes is accepted → AssertionError: differs: a dot first, dot dot inside, two slashes
- [x] C26.2 **new** — `on` says each setting in force and the switch log carries it. Both on, with
      `.github/workflows/ci.yml` listed second, at level 2 with every condition of level 2 met
      (`LevelInForceTest.case`), and at level 3 with `waive_earned_counts` true: before the session
      `on` prints, in this order, `merge_oversized: a pull request that carries Oversized: is merged
      with no park`, ``merge_protected: a change to `docs/kit.md` is merged with no park`` and the
      same line for `.github/workflows/ci.yml`; the switch log's `on` line has `merge_oversized`
      true and `merge_protected` the two paths in the config's order. With one setting on, only its
      lines and its field are there.
      Red today: no line begins `merge_`, and the `on` line has neither field.
      Test: `MergeSettingsSaidTest.test_level_2`, `MergeSettingsSaidTest.test_level_3`,
      `MergeSettingsSaidTest.test_one_setting`.
      Plan: N67 "`on`, the switch log and the merge's run-log line name the setting a merge stood on"
      Evidence: `MergeSettingsSaidTest.test_level_2`, `.test_level_3` and `.test_one_setting` in `driver/tests/test_merge_settings_config.py` pass on `main` at `108a6933`; landed in #460, seen red there on `9b320340`: `AssertionError: differs: oversized, protected`.
      broken: C26.2 the switch log leaves out merge_protected → AssertionError: differs: on
      broken: C26.2 the settings are said at level 2 only → AssertionError: differs: on, said
      broken: C26.2 merge_oversized written when it is off → AssertionError: differs: protected
- [x] C26.3 **hold** — Nothing is said when nothing is in force: no line begins `merge_` and the `on`
      line has neither field (a) at level 2 with both keys absent, (b) at level 2 with
      `merge_oversized` false and `merge_protected` [], (c) with both on at level 1, (d) with both on
      at `driver.json`'s level 2 while the switch log holds the level at 1.
      Test: `MergeSettingsSaidTest.test_nothing_in_force`.
      Break: say the settings whatever the level in force; (c) and (d) must fail.
      Plan: N66 "off when absent, let the driver merge at levels 2 and 3"
      Evidence: `MergeSettingsSaidTest.test_nothing_in_force` in `driver/tests/test_merge_settings_config.py` passes on `main` at `108a6933`; landed in #460, a hold, broken once (below).
      broken: C26.3 the settings said whatever the level in force → AssertionError: differs: c, d
- [x] C26.4 **new** — `merge_oversized` lifts the `Oversized:` park. The direct call on an open pull
      request whose body has the line `Oversized: 500 lines`, then merged, with `merge_oversized`
      true and `merge_protected` []: returns `(None, 0, {})`; one `gh pr merge`, naming `HEAD`; the
      run log's `merged` line has `by` `driver` and `settings` `{"merge_oversized": true}`.
      Red today: `park: #12 carries Oversized:`, code 1, and no merge.
      Test: `MergeSettingsTest.test_oversized_merges`.
      Plan: N66 "a pull request that carries an `Oversized:` line"; N67 "the merge's run-log line name the setting a merge stood on"
      Evidence: `MergeSettingsTest.test_oversized_merges` in `driver/tests/test_merge_settings.py` passes on `main` at `108a6933`; landed in #461, seen red there on `55dac5df`: `AssertionError: Lists differ: ['park: #12 touches a human-only path: docs/kit.md'] != []`.
      broken: C26.4 merge_oversized lifts nothing → AssertionError: differs: 0, 1, 2
- [x] C26.5 **new** — `merge_protected` lifts the park of the files it lists. The direct call, then
      merged: (a) `docs/kit.md` changed, `["docs/kit.md"]` listed: merged, `settings`
      `{"merge_protected": ["docs/kit.md"]}`; (b) `docs/old.md` renamed to `docs/kit.md`, both
      listed: merged, `settings` naming both paths, the new one first; (c) `docs/kit.md` changed and
      an `Oversized:` line, both on: merged, `settings` naming both settings; (d) an
      `Oversized:` line and only `driver/once.py` changed, both on: merged, `settings`
      `{"merge_oversized": true}` alone.
      Red today: (a), (b) and (c) park on ``park: #12 touches a human-only path: `docs/kit.md` ``,
      and (d) on `park: #12 carries Oversized:`.
      Test: `MergeSettingsTest.test_protected_merges` ((a) to (c)),
      `MergeSettingsTest.test_only_what_was_needed` ((d)).
      Plan: N66 "one that changes protected files each listed by its exact path"
      Evidence: `MergeSettingsTest.test_protected_merges` and `.test_only_what_was_needed` in `driver/tests/test_merge_settings.py` pass on `main` at `108a6933`; landed in #461, seen red there on `55dac5df`: `AssertionError: Lists differ: ['park: #12 touches a human-only path: docs/kit.md'] != []`.
      broken: C26.5 merge_protected lifts nothing → AssertionError: differs: 0, 1, 2
      broken: C26.5 merge_oversized named with no Oversized: line → AssertionError: differs: 2
      broken: C26.5 a listed file named though human_only does not cover it → AssertionError: differs: 2
- [x] C26.6 **new** — What a setting does not cover still parks, on its own line, with #12 and its head
      in the keys and no merge asked. The direct call: (a) `docs/kit.md` and `docs/other.md`
      changed, the first listed: ``park: #12 touches a human-only path: `docs/other.md` ``;
      (b) `docs/old.md` renamed to `docs/kit.md`, only the new path listed: the same line with
      `docs/old.md`; (c) `docs/kit.md` changed and listed, an `Oversized:` line, `merge_oversized`
      false: `park: #12 carries Oversized:`; (d) both on, an `Oversized:` line and 3,000 files:
      `park: #12 has 3000 files or more: the path check cannot read them all`.
      Red today: (a), (b) and (c) park naming `docs/kit.md`, and (d) on `Oversized:`.
      Test: `MergeSettingsTest.test_what_is_not_covered_parks`.
      Plan: N66 "each listed by its exact path"; N67 "The settings replace the park, nothing else"
      Evidence: `MergeSettingsTest.test_what_is_not_covered_parks` in `driver/tests/test_merge_settings.py` passes on `main` at `108a6933`; landed in #461, seen red there on `55dac5df`: `AssertionError: Lists differ: ['park: #12 touches a human-only path: docs/kit.md'] != []`.
      broken: C26.6 one listed file lifts them all → AssertionError: differs: 0, 1, 2
- [x] C26.7 **new** — Past a lifted park the later checks decide as they do today. The direct call with
      an `Oversized:` line and `merge_oversized` true: (a) the pull request's head is not the
      reviewed one: `park: #12 moved after the review`, no merge asked; (b) 14 merges in a row: the
      pull request waits for the maintainer, no merge asked, and once merged the `merged` line has
      neither `by` nor `settings`; (c) `gh pr merge` exits 1 and the next read says merged: the
      `merged` line has neither; (d) merged by the driver at a level in force of 2, and the evidence
      run fails: ``park: the evidence run on `<head>` ended `failure` ``, and the switch log gains a
      `level` line, 1 from 2.
      Red today: all four end on `park: #12 carries Oversized:`.
      Test: `MergeSettingsTest.test_later_checks_decide`.
      Plan: N67 "the reviewed head and the evidence run stay"
      Evidence: `MergeSettingsTest.test_later_checks_decide` in `driver/tests/test_merge_settings.py` passes on `main` at `108a6933`; landed in #461, seen red there on `55dac5df`: `AssertionError: Lists differ: ['park: #12 touches a human-only path: docs/kit.md'] != []`.
      broken: C26.7 settings named on a merge the driver did not make → AssertionError: differs: 2
- [x] C26.8 **new** — The whole run. `on` at level 2 with both on, set up as
      `LevelMergeTest.test_on_merges` but with `human_only` `["docs/"]` in `driver.json` (that set-up
      has []), on a pull request that changes `docs/kit.md` and carries
      `Oversized:`: the session, the reviewer, one merge of `HEAD`, exit 0 on the night's count, no
      park line in the run log, and a `merged` line whose `settings` names both. The same at level 3
      with `waive_earned_counts` true.
      Red today: exit 1 on the human-only park, and no merge.
      Test: `MergeSettingsRunTest.test_level_2`, `MergeSettingsRunTest.test_level_3`.
      Plan: N66 "let the driver merge at levels 2 and 3"
      Evidence: `MergeSettingsRunTest.test_level_2` and `.test_level_3` in `driver/tests/test_merge_settings.py` pass on `main` at `108a6933`; landed in #461, seen red there on `55dac5df`: `AssertionError: Lists differ: ['park: #12 touches a human-only path: docs/kit.md'] != []`.
      broken: C26.8 merge_protected not taken from driver.json (level 2) → AssertionError: Lists differ: ['park: #12 touches a human-only path: `docs/kit.md`'] != []
      broken: C26.8 merge_protected not taken from driver.json (level 3) → AssertionError: Lists differ: ['park: #12 touches a human-only path: `docs/kit.md`'] != []
- [x] C26.9 **hold** — No setting reaches what it does not name. With both on: (a) `plan.md` changed:
      `park: #12 touches plan.md`; (b) `docs/other.md` changed, not listed, and an `Oversized:`
      line: the park names `docs/other.md`; (c) through `on`, a pull request found open whose
      required check is red: `park: the checks on #12 are red: tests`; (d) through `on`, one found open
      on which the reviewer has a blocker: `park: the reviewer has a blocker on #12: no test`. No merge
      is asked in any. (c) and (d) run at level 2: the container keys, 15 merges in a row and `main`'s
      protection as `LevelMergeTest.test_on_merges` has them, the drift with #12 open as
      `ReviewLoopTest.test_found_pr_blocker_parks` has it, the body carrying `Oversized:`, and an
      evidence run that closes the run's issue, so that a break that lets the merge through ends the
      run (a pull request found open does not count toward `steps_per_night`).
      Test: `MergeSettingsTest.test_plan_and_unlisted_park`, `MergeSettingsRunTest.test_red_check_parks`,
      `MergeSettingsRunTest.test_blocker_parks`.
      Break: (a) and (b) the path check skipped when a setting is on; (c) and (d) each with its own
      wait skipped when a setting is on.
      Plan: N67 "the required checks, the reviewer, the reviewed head and the evidence run stay"
      Evidence: `MergeSettingsTest.test_plan_and_unlisted_park`, `MergeSettingsRunTest.test_red_check_parks` and `.test_blocker_parks` in `driver/tests/test_merge_settings.py` pass on `main` at `108a6933`; landed in #461, a hold, broken three ways (below).
      broken: C26.9 the path check skipped when a setting is on → AssertionError: differs: 0, 1, 2
      broken: C26.9 red checks passed when a setting is on → AssertionError: Lists differ: [] != ['park: the checks on #12 are red: tests']
      broken: C26.9 a blocker passed when a setting is on → AssertionError: Lists differ: ['park: #12 moved after the review'] != ['park: the reviewer has a blocker on #12: no test']
- [x] C26.10 **hold** — Off is as before. `GateTest.test_parks`, `LevelMergeTest.test_path_check_first`
      and `PathCheckTest.test_old_path_and_file_101_park` pass with their files unedited, and the
      direct call parks on today's lines (a) with `merge_oversized` false and `merge_protected` [],
      (b) with both on and `level2` None, which is level 1. (c) With both on, a pull request that
      needs neither merges as today, and its `merged` line has no `settings`.
      Test: `GateTest.test_parks`, `LevelMergeTest.test_path_check_first`,
      `PathCheckTest.test_old_path_and_file_101_park`, `MergeSettingsTest.test_off_and_level_1_park`,
      `MergeSettingsTest.test_plain_names_none`.
      Break: the settings read whatever `level2` is; (b) must fail. Then `settings` names every setting
      that is on; (c) must fail.
      Plan: N66 "off when absent"
      Evidence: `MergeSettingsTest.test_off_and_level_1_park` and `.test_plain_names_none` in `driver/tests/test_merge_settings.py` pass on `main` at `108a6933`; landed in #461, a hold, broken four ways (below). `GateTest.test_parks`, `LevelMergeTest.test_path_check_first` and `PathCheckTest.test_old_path_and_file_101_park` pass there too, their files unedited.
      broken: C26.10 a pull request that carries Oversized: is let through → AssertionError: differs: 0, 1, 2
      broken: C26.10 a protected file is let through → AssertionError: differs: 0, 2
      broken: C26.10 the settings read whatever level2 is → AssertionError: differs: 0, 2
      broken: C26.10 settings names every setting that is on → AssertionError: differs: 2

## Verify
```bash
python -m unittest driver.tests.test_merge_settings_config driver.tests.test_merge_settings
python -m unittest driver.tests.test_merge_wait.GateTest driver.tests.test_level_2_merge.LevelMergeTest.test_path_check_first driver.tests.test_path_check.PathCheckTest.test_old_path_and_file_101_park
```

Track A's tests go in `driver/tests/test_merge_settings_config.py`, Track B's in
`driver/tests/test_merge_settings.py`.

## Notes
- **No `Replaces:`.** C13.9 and C20.5 hold the parks as they are with no setting, and both stay true
  (C26.10).
- **Two functions stand at their size limit** (`tooling/gates/code-size.json`): `steps` in
  `driver/night.py` at 228 lines and `wait_merge` in `driver/loop.py` at 105. The list only shrinks, so
  each line a track adds there is freed there; the choice of what to lift belongs in `gated` or a
  function beside it, and `on`'s lines beside `waivers` in `driver/level2.py`.
- **Finds of recorded breaks** to keep once each where the code allows: `line = gated(paths, body,
  human_only, number)` in `driver/loop.py` (Days 6 and 13), with its eight leading spaces and the lines
  just above it, from the state's read on (Day 22), and `waived_counts=waived_counts` in
  `driver/night.py` (`waive-earned-counts`).
- **Red by an assertion:** the settings travel on `args`, not as a new parameter of `wait_merge`, so a
  new test fails on `main` by the park it gets and not by a `TypeError`.
- **What was lifted is kept from the read that asked the merge.** The `merged` line is often written at
  the next read, when the pull request is no longer path-checked (C22.6), so it cannot be worked out
  then.
- **Known limit: a workflow file.** The session's token refuses a push that changes
  `.github/workflows/`, on purpose. Listing such a file lifts the merge's park, not that refusal: the
  session still parks, as twice on woordjes.
- **Known limit: a listed gate** can be weakened by the pull request it judges, with no person asked
  (`plan.md`, "What this does not stop"). The list is the maintainer's acceptance of that, file by file.
- **A pull request that parked before its setting was turned on** is found open by the next `on`, reviewed
  again and merged by the same `wait_merge`; it needs no code of its own.
- **Assumed** — nothing new of `gh`, `git`, Docker or the CLI: the files, the body, the merge and the
  evidence run are read by the calls in use today.
- **Red today was run** on `f27f4b30`, 2026-12-27, with a scratch script, for C26.1 (five of the bad
  values), C26.4, C26.5 (a) and (c), C26.6 (a) and C26.7 (a), (b) and (d), and by the
  spec-auditor for C26.8 at both levels. The others are read from the code.
- **Known limit: a folder in another case** (`DOCS`) is refused on Windows, whose disk ignores case, and
  accepted on Linux, where it lifts nothing. No test lists it.
- **Size.** Track B holds seven criteria; it is planned under 400 changed lines, and carries an
  `Oversized:` line if it cannot be.
- **Defect** D26.1 — found: auditor · at: audit · cause: spec · made: Day 26 · catchable: self · C26.9 (c) and (d) named a set-up that runs at level 1, where the settings are not in force, so the hold guarded nothing; a break that merged would also have hung the run. Fixed in the spec-change PR.
- **Defect** D26.2 — found: auditor · at: audit · cause: spec · made: Day 26 · catchable: self · C26.5 (d) was already true on `main` in a `new` criterion, so its test would have been green before the code. Fixed in the spec-change PR.
- **Defect** D26.3 — found: auditor · at: audit · cause: spec · made: Day 26 · catchable: self · C26.8 did not say `human_only`, and the set-up it names has none: the red would not have been the one written. Fixed in the spec-change PR.
- **Defect** D26.4 — found: auditor · at: audit · cause: spec · made: Day 26 · catchable: self · C26.1 left out paths git never writes (`docs/../plan.md`, `docs//kit.md`) and a config whose `project` is missing or wrong. Fixed in the spec-change PR.
- **Defect** D26.5 — found: auditor · at: audit · cause: spec · made: Day 26 · catchable: self · below level 2's count the setting turns a park into a wait that a `/merge` can end, and the spec did not say so. Fixed in the spec-change PR.
- **Defect** D26.6 — found: auditor · at: audit · cause: spec · made: Day 26 · catchable: self · "the direct call" named a helper that takes no level in force, no evidence run and no file rows. Fixed in the spec-change PR.
- **Defect** D26.7 — found: auditor · at: audit · cause: spec · made: Day 26 · catchable: self · the documents in scope had no criterion, and nothing said where their change is shown. Fixed in the spec-change PR.
- **Defect** D26.8 — found: track-reviewer · at: Track A brief · cause: process · made: Day 26 · catchable: track-reviewer · the brief's three `test-parallel.py` commands named the folder in the pattern, which matches no file, so they would have run no test.
- **Defect** D26.9 — found: track-reviewer · at: Track A brief · cause: process · made: Day 26 · catchable: track-reviewer · the brief's list of recorded breaks to keep left out Day 15's find in `is_waived`, and gave `problems` 58 lines where it has 56.
- **Defect** D26.10 — found: track-reviewer · at: Track A diff · cause: process · made: Day 26 · catchable: track-reviewer · the brief replaced `waived_checks=waived or None` in `driver/night.py`, the find of C15.17's recorded break, which is written under `driver/loop.py` and followed there by the path map; the text is kept.
- **Defect** D26.11 — found: track-reviewer · at: Track A diff · cause: implementation · made: Day 26 · catchable: track-reviewer · no test saw the refusal of `.` and `..` by name, since the folder check refused `.` first; two cases with no project on disk added.
- **Defect** D26.12 — found: track-reviewer · at: Track B brief · cause: process · made: Day 26 · catchable: track-reviewer · the brief expected `park: #12` in the red run's output, but `same` prints only which places differ, so the red run would have been refused.
- **Defect** D26.13 — found: track-reviewer · at: Track B brief · cause: process · made: Day 26 · catchable: self · the brief gave `wait_merge`'s opening comment eight lines where it has seven, so the function would have passed its size limit by one line.
- **Defect** D26.14 — found: track-reviewer · at: Track B brief · cause: process · made: Day 26 · catchable: track-reviewer · the brief left out that a pull request found open gives the reviewer the first uuid, and that the red-check case needs a reviewer's answer for its break to reach the merge.
- **Defect** D26.15 — found: track-reviewer · at: Track B diff · cause: implementation · made: Day 26 · catchable: self · no test saw that `merge_oversized` is named only when the pull request carries `Oversized:`, or a listed file only when `human_only` covers it: with either check deleted the tests stayed green; a case for each added.
- **Defect** D26.16 — found: track-reviewer · at: Track B diff · cause: implementation · made: Day 26 · catchable: self · the arrow from Reviewed to Parked in `docs/in-pictures.md` still read as if a human-only file always parks; reworded.
- **Hand-off** H26.1 → the maintainer, at this Day's close: CI's size check accepts `oversized:` in any
  case and after spaces (`.github/workflows/pr-checks.yml:140`), and the driver's path check only a
  line that starts with `Oversized:` (`driver/loop.py:190`). So at level 2 a pull request over the
  limit whose line reads `oversized: ...` is merged today with no park and no setting (run on
  `f27f4b30`). It is older than this Day and changes a park in force, so it is not widened into it.
- **Closed** 2027-01-02: ten of ten criteria ticked, seven `new` and three `hold`; the manifest's 22
  breaks are 2 by the spec change (#459), 7 by Track A (#460) and 13 by Track B (#461).
- **Departure:** Track B changed `README.md`, which "In scope" does not name: its sentence on the gates
  and its row for level 2 said such a pull request is always refused.
- **Departure:** Track B passed 400 changed lines and carried `Oversized:`, as "Size" above foresaw.
- **Not shown live:** no run on a real project has had either setting on. The runs on woordjes and
  trading-workflow since (2026-12-28 to 2027-01-02) parked on both kinds as before.
- **Hand-off** H26.1 stays open at the close: accepting `oversized:` as CI does changes a park in force,
  so it is the maintainer's to decide.
- **Hand-off** H26.2 → the maintainer, after this Day's close: `README.md` ("What it has not proven") and
  `plan.md` ("Levels") say level 3 has run once. The run logs of woordjes and trading-workflow
  show it on 22 of their 28 closed Days, all on waived counts. The README takes an area PR, `plan.md` a
  plan-change PR.
