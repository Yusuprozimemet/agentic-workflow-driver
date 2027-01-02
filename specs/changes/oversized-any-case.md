# An oversized line in any case parks

## What changes
The driver reads an `Oversized:` line in a pull request's body as CI's size check does: in any
case and after spaces. `oversized: 500 lines` now parks as `Oversized: 500 lines` does, with the
same line, "park: #n carries Oversized:", and `merge_oversized` in `driver.json` lifts that park
too. Before, the driver saw only a line that starts with `Oversized:`, so at levels 2 and 3 a pull
request over the limit whose line read `oversized: ...` passed CI and was merged with no park and
no setting.

## Why
Hand-off H26.1 of Day 26. The park is there so that no agent waives its own size limit ("Who does
what" in `plan.md`), and a lower-case letter went round it. The maintainer chose on 2027-01-02 to
have the driver accept what CI accepts.

## Acceptance criteria
Tick each box in this PR once its evidence is in the PR body; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").
- [x] S-oversized-any-case.1 **new** — `gated` gives "park: #12 carries Oversized:" for a body
      whose line is `oversized: yes`, `OVERSIZED: yes`, `oversized: yes` between carriage returns,
      `Oversized: yes` after two spaces, or `OverSized: yes` after a tab.
      Test: `OversizedLineTest.test_any_case_parks`.
      Red today: all five are let through.
      broken: S-oversized-any-case.1 the case of the line counts again → AssertionError: Lists differ: [False, False, False, True, False] != [True, True, True, True, True]
      Plan: none — the maintainer's decision of 2027-01-02 on H26.1
- [x] S-oversized-any-case.2 **new** — At level 2, with neither merge setting on, a green and
      reviewed #12 whose body holds `  oversized: 500 lines` ends the wait on "park: #12 carries
      Oversized:", exit 1, and no merge is asked.
      Test: `OversizedMergeTest.test_lower_case_parks_at_level_2`.
      Red today: the driver merges it, with no park line.
      broken: S-oversized-any-case.2 the body read as it is written → AssertionError: differs: 0, 1, 2
      Plan: none — the maintainer's decision of 2027-01-02 on H26.1
- [x] S-oversized-any-case.3 **new** — The same pull request with `merge_oversized` true is merged
      once by the driver, and its `merged` line names `{"merge_oversized": true}`.
      Test: `OversizedMergeTest.test_setting_lifts_lower_case`.
      Red today: it is merged, and the `merged` line names no setting.
      broken: S-oversized-any-case.3 the setting sees one spelling only → AssertionError: differs: 0, 1, 2
      Plan: none — the maintainer's decision of 2027-01-02 on H26.1
- [x] S-oversized-any-case.4 **hold** — No park for a body whose line holds `oversized:` after
      other text (`this is not oversized: at all`, `- oversized: in a list`, `not-oversized: yes`),
      for `oversized, yes`, or for an empty body.
      Test: `OversizedLineTest.test_other_lines_pass`.
      broken: S-oversized-any-case.4 oversized: after other text parks → AssertionError: Lists differ: [True, True, True, False, False] != [False, False, False, False, False]
      Plan: none — the maintainer's decision of 2027-01-02 on H26.1

## Verify
```bash
python -m unittest driver.tests.test_oversized_line
```

## Notes
- The line that decides the park in `driver/loop.py` is unchanged: recorded breaks of Days 6 and
  26 find it, and the Evidence replay would fail on them. The body is brought to one spelling
  just before it.
- Still stricter than CI on one point, as before: a bare `Oversized:` with no reason parks, while
  CI's check wants a reason after it. A park is the safe side.
- No `Replaces:`: C06.6 and Day 26's criteria park a body that carries an `Oversized:` line and pass
  one that only quotes the word in the middle of a line; both are still true, and their tests are
  unedited.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the spec's note on `Replaces:` named C06.10 for C06.6, and quoted wording the criterion does not have. Fixed in this PR.
