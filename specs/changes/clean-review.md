# The review runs on a clean clone, apart from the session it judges

## What changes
Before, with the sessions in the container, the reviewer ran on the checkout the step session had
just written, with that session's Claude Code folder, its hooks' log, the project's own hooks and
settings, and the step's token, which can push. After, each boxed review gets a folder of its own,
`<state>/reviews/<session>`: a fresh clone from the project's origin at the reviewed commit, an
empty Claude Code folder and a hooks' log of its own. It reads no settings, hooks or `CLAUDE.md`
from the clone, and takes its secrets from a file of its own, `container_review_secrets` in
`driver.json`, which holds a read-only token.

## Why this change
The reviewer judges a pull request the step session wrote. A file that session left in the
checkout, in `.git` or in the shared Claude Code folder could steer its own judge, and a judge
that can push is more than a reader (#374, R1; `plan.md`, "What this does not stop").

## Acceptance criteria
- [x] S-clean-review.1 **new** — In the container, the reviewer's `docker run` mounts
      `<state>/reviews/<session>/work` at `/work` and the project nowhere. When it starts, that
      folder is a clone of the project's origin with `HEAD` at the reviewed commit and a clean
      `git status`; an untracked file and a `.git/hooks` file planted in the project are not in
      it. After the review the clone is gone.
      Test: `CleanReviewTest.test_the_review_reads_a_clean_clone`.
      Red today: the project is mounted at `/work`.
      broken: the reviewer mounted on the project (S-clean-review.1) → AssertionError: '<state>/reviews/<uuid>/work' != '<project>'
      broken: the clone left at its default branch (S-clean-review.1) → AssertionError: differs: 2
      broken: the clone kept after the review (S-clean-review.1) → AssertionError: differs: 3
      Plan: P22 "never the step's session"
- [x] S-clean-review.2 **new** — Its `/claude` is `<state>/reviews/<session>/claude`, empty when it
      starts, its `/state/refusals` is `<state>/reviews/<session>/refusals`, and an empty tmpfs
      covers `/state/claude`, the step's folder.
      Test: `CleanReviewTest.test_the_review_shares_no_folder`.
      Red today: both are the step's.
      broken: the step's Claude folder left in sight (S-clean-review.2) → AssertionError: differs: 1
      broken: the reviewer given the step's folders (S-clean-review.2) → AssertionError: Tuples differ: ('<state>/reviews/<uuid>/refusals', '<state>/reviews/<uuid>/claude') != ('<state>/refusals', '<state>/claude')
      Plan: P22 "never the step's session"
- [x] S-clean-review.3 **new** — Its command holds `--setting-sources user`, so no settings, hook or
      `CLAUDE.md` of the clone is loaded.
      Test: `CleanReviewTest.test_the_review_loads_no_project_settings`.
      Red today: the flag is absent.
      broken: the clone's own settings loaded (S-clean-review.3) → AssertionError: 'user' != 'user,project'
      Plan: P22 "never the step's session"
- [x] S-clean-review.4 **new** — With `container_review_secrets`, the clone's git and the reviewer
      run with that `--env-file` and never the step's. Without it they run with the step's, and
      `on` prints "review: #12 holds the step's token: driver.json has no container_review_secrets".
      Test: `CleanReviewTest.test_the_review_has_its_own_secrets`.
      Red today: the step's file is used and nothing is said.
      broken: the clone made with the step's secrets (S-clean-review.4) → AssertionError: differs: 1
      Plan: P22 "never the step's session"
- [x] S-clean-review.5 **new** — `driver.json` is refused when `container_review_secrets` comes
      without `container_image`, is no absolute path, or names the same file as
      `container_secrets`. With `review` true, a start is refused when the file does not exist or
      GitHub refuses its token, in the words used for the step's.
      Test: `CleanReviewTest.test_the_secrets_key_is_checked`,
      `CleanReviewTest.test_a_start_tries_the_reviews_token`.
      Red today: the key is not read.
      broken: the reviewer's file asked for with the review off (S-clean-review.5) → AssertionError: differs: 2
      broken: the step's file allowed as the reviewer's (S-clean-review.5) → AssertionError: Lists differ: [1, 1, 1, 1, 0] != [1, 1, 1, 0, 0]
      Plan: P22 "never the step's session"
- [x] S-clean-review.6 **new** — When the clone fails, no reviewer starts: `on` prints "park: no
      clean clone for the review of #12" and exits 1. A halt file set during the clone starts none
      either: "halt: the halt file was set before the review of #12".
      Test: `CleanReviewTest.test_no_clone_parks`,
      `CleanReviewTest.test_a_halt_during_the_clone_starts_no_review`.
      Red today: the reviewer runs.
      broken: a failed clone taken for a missing head (S-clean-review.6) → AssertionError: 0 != 48 : the reviewer runs
      broken: the halt file not read after the clone (S-clean-review.6) → AssertionError: 0 != 48 : the reviewer runs
      Plan: P22 "never the step's session"
- [x] S-clean-review.7 **new** — A refusal in a stopped reviewer's own hooks' log is counted by
      `runlog.late_refusals`, as one in the shared log is. A log or a `refusals` folder that is a
      link, or a log that is no file, is not read.
      Test: `CleanReviewTest.test_a_stopped_reviews_refusals_are_counted`,
      `CleanReviewTest.test_a_link_a_reviewer_left_is_not_followed`.
      Red today: only the shared log is read.
      broken: a linked log followed (S-clean-review.7) → AssertionError: Lists differ: ['plain'] != ['log-link', 'plain']
      broken: a reviewer's own log not read (S-clean-review.7) → AssertionError: Lists differ: ['<step>', '<uuid>'] != ['<step>']
      Plan: none — it keeps a count the driver had.
- [x] S-clean-review.8 **hold** — A review on the PC, with no container, runs as before: in the
      project, with no `--setting-sources`, and no `<state>/reviews`.
      Test: `CleanReviewTest.test_a_review_on_the_pc_is_unchanged`.
      broken: the PC's review given a folder of its own (S-clean-review.8) → AssertionError: differs: 4

      Plan: P22 "never the step's session"
- [x] S-clean-review.9 **hold** — When the head is in neither the clone nor the pull request's ref,
      the boxed review still runs and its prompt says "The commit is not in this checkout", as
      S-review-head-fetched.2 has it.
      Test: `CleanReviewTest.test_a_head_found_nowhere_is_told`.
      broken: a missing head told as there (S-clean-review.9) → AssertionError: differs: 1
      Plan: none — it keeps another short spec in force.

## Out of scope
- A review outside the container (level 1 on the PC): C12.16 holds it to the project's checkout.
- The plan-auditor's session at a phase end, which still runs as the steps do.
- The one account behind both tokens: #410.
- `plan.md`'s lines on the shared folder: a plan change.

## Verify
```bash
python -m unittest driver.tests.test_review_clean driver.tests.test_review_loop driver.tests.test_review_head driver.tests.test_review_folders driver.tests.test_box_command driver.tests.test_box_config driver.tests.test_box_git driver.tests.test_recovery_holds
```

## Notes
- The maintainer chose on 2026-12-25: a second fine-grained token for the trial's repository,
  read-only; and, until it is there, a review that runs with the step's token and says so. A
  refusal to start would have replaced C12.19, and made this a Day.
- The driver cannot tell a read-only token from another: it checks that the file is a different
  one and that GitHub takes the token. Its permissions are the maintainer's to set.
- The reviewer's transcript stays in `<state>/reviews/<session>/claude`, so
  `tooling/token-usage.py --container` no longer counts it; its cost is still in the run log.
- Tried on 2026-12-25 on Claude Code 2.1.322: with `--setting-sources user` a project's
  `SessionStart` hook did not run and its `CLAUDE.md` was not followed; without it, both were. In
  the session image, a clone of the trial's repository took 24 s.
- The driver's own read-only hook still refused a `git commit` with that flag (tried the same day).
- The clone's URL is the project's `origin`, which a step session can rewrite. The driver reads it
  once a run, the one its own `gh` is given. The reviewed commit is checked out by its hash, so a
  clone that has it has the right files; from an `origin` without it, the reviewer gets that
  origin's default branch and is told the commit is not there. Other branches are as good as `origin`.
- A `STOP` issue or a phone's `/stop` is not read while the clone runs, 300 s at most; the
  reviewer's session reads both as before.
- `specs/agent-cases/reviewer.json` was counted with the project's `CLAUDE.md` loaded; the
  reviewer's brief is not edited here.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief looked for the reviewed commit with a check whose `^` the fake docker drops on Windows, so the clone's test could never have passed there (fixed in the brief).
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief's edits would have lost the find of a recorded break of Day 12 and broken C10.6's test on `docs/container.md` (fixed in the brief).
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the brief planted the untracked file before the run, where the driver parks on a dirty tree and starts nothing (fixed in the brief).
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · a halt set while the clone ran would not have stopped the reviewer's start (fixed in this PR).
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the driver would have followed a link a reviewer left in place of its hooks' log (fixed in this PR).
- **Defect** — found: self · cause: spec · made: none · catchable: self · the brief did not count the code-size limits: `driver/runlog.py` and `review.run` were at theirs, so the implementer moved code into helpers the brief does not name (fixed in this PR).
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · three branches had no test: a head found nowhere in a boxed review, a link in place of a reviewer's log, and the key checked with the review off or spelled another way (fixed in this PR).
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the spec said the commit is fetched by its hash; it is fetched by the pull request's ref and checked out by its hash, and a missing one leaves the default branch (fixed in this PR).
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · `docs/container.md` said the review shares nothing with the step, while both read the state folder (fixed in this PR).
- **Defect** — found: self · cause: process · made: none · catchable: self · the breaks' `broken:` lines stood in the pull request's body and not under their criteria, so the local evidence replay failed seven of them (fixed in this PR).
- **Defect** — found: CI · cause: implementation · made: none · catchable: self · the clone went to the reviewed commit with a git command C07.1 refuses in the driver's code; it uses `git switch` now, as `driver/tree.py` does (fixed in this PR).
