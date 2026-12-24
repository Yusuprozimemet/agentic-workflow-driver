# The reviewer's floors, and a lost test refused

## What changes
Two checks that pass today when they should refuse:

- A recorded count of the driver's reviewer below 11 right verdicts or 6 named faults, at worst of its
  three runs, fails the tests. Before, 2 verdicts and 0 faults passed.
- A pull request that leaves the repository with fewer tests than it had where the branch left `main`
  fails "Frozen files stay unedited". Before, nothing counted the tests.

## Why
#374, Q2 and Q3. The reviewer's record is 12 of 16 verdicts and 7 of 12 faults at worst (brief
`5da58dd`), and `driver/tests/test_reviewer_bar.py` holds it to 2 verdicts and no fault, so a brief
that lost most of that would pass. `tooling/gates/invariants.py` can count tests, but only under a
`test_count` rule, and `dashboard/config.json` has none. The maintainer chose the floors on 2026-12-24.

## In scope
- **`specs/agent-cases/reviewer.json`** gets `"floors": {"verdicts": 11, "faults": 6}` beside
  `recorded`. There, and not only in the test, because `tooling/gates/case-count.py` refuses a pull
  request that edits a brief and anything in its cases file but `recorded`: the pull request that
  edits the reviewer's brief cannot lower the floors in that file. The keys are not `verdict` and `named`, so that
  the find of C16.18's break, `"verdict": `, still matches once.
- **`driver/tests/test_reviewer_bar.py`** gets a second test class, `ReviewerFloorTest`. It compares
  `recorded.verdict` with `verdicts` and `recorded.named` with `faults`, and reports `no floors`,
  `worst verdict <n>, the floor is <m>` or `worst named <n>, the floor is <m>`. It also holds the
  floors to at least 11 and 6, so they can be raised in the cases file alone and not lowered there.
  C16.18's own test, its constant 2 and its words stay. The docstring's "so the bar does not ratchet"
  and "`named` carries no bar" are rewritten: they are C16.18's, and the floors stand above them.
- **`dashboard/config.json`** gets
  `"test_count": {"files": "(^|/)test_[^/]*\\.py$", "test": "^ +(async )?def test_"}`. It counts 2,116
  tests in 249 files on `main` at `7f19cacb`.
- **`docs/procedure.md`**, "Before pushing", says how tests are removed on purpose (Notes, "The way
  through").

## Out of scope
- **The rest of Q3**, a warning when a pull request removes a test function or an assert. Q3 stays open
  for it.
- **An edit to `invariants.py`.** The rule is used as it is.
- **The reviewer's brief and its cases** (Q1).
- Floors for the other agents with cases.

## Acceptance criteria
Tick each box in the code's PR once its evidence is in the PR body; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").
- [x] S-checks-that-refuse.1 **new** — `specs/agent-cases/reviewer.json`'s `floors` are at least 11
      `verdicts` and 6 `faults`, and its `recorded.verdict` and `recorded.named` are not below them.
      Test: `ReviewerFloorTest.test_record_meets_the_floors` (`driver/tests/test_reviewer_bar.py`).
      Red today: `AssertionError: 'no floors' is not None : no floors`.
      Its breaks: `recorded.verdict` lowered to 10 → `worst verdict 10, the floor is 11`;
      `recorded.named` lowered to 5 → `worst named 5, the floor is 6`; the floor of verdicts lowered
      to 3 → 3 is not at least 11; the floor of faults lowered to 0 → 0 is not at least 6. No find
      holds today's number, or the next recorded count would stop it applying (cf6c3815).
      broken: recorded.verdict lowered to 10 → AssertionError: 'worst verdict 10, the floor is 11' is not None : worst verdict 10, the floor is 11
      broken: recorded.named lowered to 5 → AssertionError: 'worst named 5, the floor is 6' is not None : worst named 5, the floor is 6
      broken: the floor of verdicts lowered to 3 → AssertionError: 3 not greater than or equal to 11
      broken: the floor of faults lowered to 0 → AssertionError: 0 not greater than or equal to 6
      Plan: none — the floors are the maintainer's choice of 2026-12-24; plan.md names none.
- [x] S-checks-that-refuse.2 **new** — In a repository with this project's `dashboard/config.json` and
      two tests in each of `driver/tests`, `dashboard/tests/dashboard_page` and `tooling/tests/gates`,
      a branch that deletes one test, from any of the three, makes `invariants.py` exit 1 with
      `test count dropped: 6 where the branch left the base, 5 at head`. The test checks the exit code
      before the line, and takes `driver/tests` last, in a plain loop and not `subTest`: `break.py`
      records the last failure printed.
      Test: `LostTestsTest.test_a_deleted_test_is_refused` (`driver/tests/test_lost_tests.py`).
      Red today: it exits 0, `OK: no frozen file was modified, deleted or renamed with an edit`.
      Its break: the rule's `files` narrowed to `driver/tests/` → a test deleted from
      `dashboard/tests/dashboard_page`, the first folder, exits 0.
      broken: the counted files narrowed to driver/tests, a test deleted → AssertionError: 0 != 1 : OK: no frozen file was modified, deleted or renamed with an edit (0 frozen files added or moved unchanged, 2 tests before and 2 after).
      Plan: none — a gate on this repository's own pull requests; plan.md names no count of tests.
- [x] S-checks-that-refuse.3 **hold** — In the same repository, a branch that moves a test file from
      `driver/tests` to `tooling/tests/gates` under another `test_` name and edits the body of a test
      in the third folder exits 0.
      Test: `LostTestsTest.test_a_moved_or_edited_test_passes` (`driver/tests/test_lost_tests.py`).
      Its break: the rule's `files` narrowed to `driver/tests/` → it exits 1,
      `test count dropped: 2 where the branch left the base, 0 at head`.
      broken: the counted files narrowed to driver/tests, a test moved → AssertionError: 1 != 0 : test count dropped: 2 where the branch left the base, 0 at head
      Plan: none — a gate on this repository's own pull requests; plan.md names no count of tests.

## Verify
```bash
python -m unittest driver.tests.test_reviewer_bar driver.tests.test_lost_tests
python tooling/tests/gates/test_invariants.py
python tooling/tests/gates/test_case_count.py
```

## Notes
- **This pull request is the spec alone**, at the maintainer's request (2026-12-24), on a `specs/`
  branch, as #431 was: a departure from "Spec and code land together" (`specs/README.md`, "Short
  specs"). The code follows on `change/checks-that-refuse`.
- **Two behaviours in one short spec, and neither is the product's:** a departure from the rung's "one
  product behaviour", also at the maintainer's request. The code alone would fit an area branch; the
  floors change what a merged criterion was understood to say, and a spec records that.
- **C16.18 is not replaced.** A short spec may hold no `Replaces:` line (`behaviour-index.py` refuses
  it). None is needed for "does not ratchet": those words are in Day 16's Notes and in the test's
  docstring, not in the criterion. The criterion asks for at least 2 verdicts, which 11 meets, and says
  "`recorded.named` carries no bar", which stays true of its own test and is no longer true of the
  record. Day 16's spec is a closed day's and is not edited, so the behaviour index will show both.
- **What the floors leave.** One verdict and one fault below today's record. In that record 15 of the 16
  cases gave the same verdict on all three runs.
- **The floors are of 16 cases, 12 of them with a fault.** Q1 adds cases, and 11 of a longer list asks
  less. The pull request that adds them, or the first count over them, sets the floors again.
- **What the test count does not see.** It is a net count: a pull request that deletes one test and adds
  another passes. Over the 420 pull requests merged to `main` up to `7f19cacb`, 38 lost at least one
  test name (a rename counts as a loss here), and in 5 of them the count fell. A weakened test is not seen at all.
- **It would have refused five merged pull requests:** #97, #268, #269, #327 and #428. Each removed
  tests together with the code they tested, on purpose. None was a test lost by mistake.
- **The way through, for tests removed on purpose.** "Frozen files stay unedited" is a required check
  and branch protection binds administrators too, so such a pull request cannot be merged past it. The
  rule is read as the base has it, so it takes two: the first takes `test_count` out of
  `dashboard/config.json` and puts `@unittest.skip("<reason>")` on
  `LostTestsTest.test_a_deleted_test_is_refused`, which reads that file and would fail the required
  "Tests" check; the skipped test is still counted. The second, opened once the first has merged,
  removes the tests, puts the rule back and takes the skip off. Between the two merges no pull request
  has its tests counted. Both are the maintainer's to agree first, as a lost test means stop and ask.
- **Time.** The count reads every test file twice with `git show`: 12 s a side on the maintainer's
  Windows machine, so about 24 s more in `pre-push.py`.
- The pull request that adds the rule is not counted by it.
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · the way through failed the
  required "Tests" check: S-checks-that-refuse.2's own test reads the rule the first pull request takes
  out (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · S-checks-that-refuse.2's break
  changes the line for `driver/tests` too, so the first failure could be the wording and not the exit
  code (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · no break of
  S-checks-that-refuse.1 reached the floor of faults (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · nothing said
  the finds of S-checks-that-refuse.1's breaks must hold no recorded number (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: self · the time between the two
  pull requests of the way through, in which no test is counted, was unsaid (fixed in the spec's PR).
- **Defect** — found: auditor · cause: spec · made: none · catchable: auditor · "takes `driver/tests`
  last" under `subTest` makes the wording the recorded failure, not the exit code (fixed in the spec's PR).
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · no committed test failed when either comparison of `floor_shortfall` was wrong, since the live record is above both floors; `ShortfallTest.test_each_floor_shortfall` does.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the pull request's draft copied the spec's 24 s for the count, and a run took about 32 s for both sides.
