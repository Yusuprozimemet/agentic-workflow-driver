# The reviewer finds the pull request's head in the checkout

## What changes
Before a review, the driver looks for the pull request's head in the project's checkout and, when it
is not there, runs `git fetch origin pull/<n>/head`. The reviewer's prompt then says
whether the commit is in the checkout, and that `git fetch` is refused. A fetch that fails does not
park the run, nor does one stopped at the bound (120 s): the reviewer still reads the pull request with `gh`. Before, the driver fetched
nothing and the reviewer tried the fetch itself, which the read-only hook refuses.

## Why
#399 item 7, H24.8: on Day 24's trial each of the five reviews had a refused call
(`denials: 1`): #399 says a `git fetch` of `pull/<n>/head` in all five, H24.8 that or a `sed`.

The same pull request edits the reviewer's brief beyond this: the rules of the improve loop's draft
(#374, I11), corrected. That edit has no criterion here. It is measured by the count
`agent-cases.py reviewer` prints, which C16.18's test holds to a bar.

## Acceptance criteria
Tick each box in this PR once its evidence is in the PR body; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").
- [x] S-review-head-fetched.1 **new** — When the head is only on the remote, under
      `refs/pull/<n>/head`, and the project keeps a ref for each pull request, the project's checkout holds the commit once the run has reviewed it, the
      reviewer's prompt says "The commit is in this checkout" with
      `git show <head>:<path>`, and the run exits 0, the moved ref not taken for the reviewer's change.
      Test: `ReviewHeadTest.test_head_is_fetched_before_the_review`.
      Red today: the prompt says nothing of the checkout, "Lists differ: ['The commit is in this checkout'] != []".
      broken: the driver never fetches the head → AssertionError: Lists differ: ['The commit is in this checkout'] != ['The commit is not in this checkout']
      broken: the head is fetched after the first snapshot → AssertionError: Tuples differ: (0, True) != (1, True)
      Plan: P63 "driver's settings refuse it a git command that changes a repository and a `gh` command that is not a read"
- [x] S-review-head-fetched.2 **new** — When the head is in neither the checkout nor the remote,
      the review still runs, its prompt says "The commit is not in this checkout", and the run
      exits 0.
      Test: `ReviewHeadTest.test_head_not_found_is_told_and_the_review_runs`.
      Red today: the prompt says nothing of the checkout, "Lists differ: ['The commit is not in this checkout'] != []".
      broken: a missing head is told as there → AssertionError: Lists differ: ['The commit is not in this checkout'] != ['The commit is in this checkout']
      Plan: P63 "driver's settings refuse it a git command that changes a repository and a `gh` command that is not a read"

- [x] S-review-head-fetched.3 **new** — A fetch that hangs is stopped at the bound, and the commit is
      reported as not in the checkout.
      Test: `ReviewHeadTest.test_a_fetch_that_hangs_is_stopped`.
      Red today: `driver.review` has no `fetched`, an AttributeError.
      broken: the host's fetch has no bound → AssertionError: Tuples differ: (False, True) != (False, False)
      Plan: P63 "driver's settings refuse it a git command that changes a repository and a `gh` command that is not a read"

## Verify
```bash
python -m unittest driver.tests.test_review_head
```

## Notes
- The fetch runs before the first snapshot of the project, so a ref it moves is not taken for a
  change the reviewer made.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: track-reviewer · the brief's new rules called seven
  kinds of correct line a blocker: a run time in a report, a fixed commit in a command, the `broken:`
  line under a `manifest: none`, one break under two criteria, brackets the check printed, `no
  output`, and `./mvnw`; each is now allowed.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: track-reviewer · the brief read the raw body with
  `--json body`, which escapes every backslash once more; it now adds `--jq .body`.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: track-reviewer · the fetch had no time limit on the
  host's git, since `boxgit.run` bounds only a boxed one; it now stops at 120 s (criterion 3).
  `driver/tree.py`'s `git fetch origin` has the same gap and is left as it is: a hand-off.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: track-reviewer · no test saw the fetch run before the
  first snapshot; criterion 1's project now keeps pull refs, so a later fetch parks the run.
- **Defect** — found: break on purpose · cause: implementation · made: none · catchable: track-reviewer ·
  the fetch carried `--no-tags` and the test a check of it, but the break without it stayed green: git
  follows no tag there. Both are removed.
- The plan-auditor's session gets no fetch: it audits `main`, not a pull request.
- **Defect** — found: self · cause: spec · made: none · catchable: self · the improve loop's draft of
  the brief called every `manifest:` line that is not JSON a blocker, but the kit allows
  `manifest: none → <why>` and `broken: none → <why>`; the brief now excepts both.
- **Defect** — found: CI · cause: implementation · made: Day 16 · catchable: self · C16.18's break named the
  recorded count's number, so any new count of the reviewer stopped it applying; it now finds the
  field without the number.
