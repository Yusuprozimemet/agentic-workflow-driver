# The reviewer finds the pull request's head in the checkout

## What changes
Before a review, the driver looks for the pull request's head in the project's checkout and, when it
is not there, runs `git fetch --no-tags origin pull/<n>/head`. The reviewer's prompt then says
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
- [ ] S-review-head-fetched.1 **new** — When the head is only on the remote, under
      `refs/pull/<n>/head`, and the project keeps a ref for each pull request, the project's checkout holds the commit once the run has reviewed it, no
      tag came with it, the reviewer's prompt says "The commit is in this checkout" with
      `git show <head>:<path>`, and the run exits 0, the moved ref not taken for the reviewer's change.
      Test: `ReviewHeadTest.test_head_is_fetched_before_the_review`.
      Red today: the prompt says nothing of the checkout, "Lists differ: ['The commit is in this checkout'] != []".
      Plan: P63 "driver's settings refuse it a git command that changes a repository and a `gh` command that is not a read"
- [ ] S-review-head-fetched.2 **new** — When the head is in neither the checkout nor the remote,
      the review still runs, its prompt says "The commit is not in this checkout", and the run
      exits 0.
      Test: `ReviewHeadTest.test_head_not_found_is_told_and_the_review_runs`.
      Red today: the prompt says nothing of the checkout, "Lists differ: ['The commit is not in this checkout'] != []".
      Plan: P63 "driver's settings refuse it a git command that changes a repository and a `gh` command that is not a read"

- [ ] S-review-head-fetched.3 **new** — A fetch that hangs is stopped at the bound, and the commit is
      reported as not in the checkout.
      Test: `ReviewHeadTest.test_a_fetch_that_hangs_is_stopped`.
      Red today: `driver.review` has no `fetched`, an AttributeError.
      Plan: P63 "driver's settings refuse it a git command that changes a repository and a `gh` command that is not a read"

## Verify
```bash
python -m unittest driver.tests.test_review_head
```

## Notes
- The fetch runs before the first snapshot of the project, so a ref it moves is not taken for a
  change the reviewer made.
- The plan-auditor's session gets no fetch: it audits `main`, not a pull request.
- **Defect** — found: self · cause: spec · made: none · catchable: self · the improve loop's draft of
  the brief called every `manifest:` line that is not JSON a blocker, but the kit allows
  `manifest: none → <why>` and `broken: none → <why>`; the brief now excepts both.
