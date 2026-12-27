# The counts branch moving is not a session's change

## What changes
The driver compares the project's refs before and after a reviewer's or a plan-auditor's session and
parks when one moved. `refs/remotes/origin/dashboard-data` is now left out of that comparison: the
kit's own session hooks push the counts to that branch while the session reads: another session's, or
the plan-auditor's own (a boxed reviewer works in a clone with no project hook). Every other ref still
parks the run.

## Why
In the run on `woordjes` (2026-12-27) the driver parked #55 with "the plan-auditor changed the refs".
The session ran from 13:11:37 to 13:15:55 UTC, and the reflog of `origin/dashboard-data` has a push at
13:11:56, the only ref that moved in that time; the project's `SessionStart` hook makes such a push. The run then waited for the maintainer.

## Acceptance criteria
- [x] S-counts-branch-not-a-change.1 **new** — `review.changed`, with `before` and `after` taken by
      `review.snapshot`, gives `None` when `refs/remotes/origin/dashboard-data` is made between them,
      and `None` when it moves to another commit.
      Test: `ReviewSnapshotTest.test_counts_branch_left_out`.
      Red today: `Lists differ: ['the refs', 'the refs'] != [None, None]`.
      seen red: python -m unittest driver.tests.test_review_snapshot.ReviewSnapshotTest.test_counts_branch_left_out on main → AssertionError: Lists differ: ['the refs', 'the refs'] != [None, None]
      broken: the counts branch compared again → AssertionError: Lists differ: ['the refs', 'the refs'] != [None, None]
      Plan: none — the maintainer's decision of 2026-12-27, after the run on `woordjes`
- [x] S-counts-branch-not-a-change.2 **hold** — The same two moves of a local branch or a tag named
      `dashboard-data`, of `refs/remotes/origin/dashboard-data-2` or of `refs/remotes/origin/main`
      still give "the refs".
      Test: `ReviewSnapshotTest.test_other_refs_named`.
      broken: a longer name left out too → AssertionError: Lists differ: [None, None] != ['the refs', 'the refs']
      broken: a local branch of the name left out too → AssertionError: Lists differ: [None, None] != ['the refs', 'the refs']
      Plan: P63 "the driver compares HEAD, the refs, the stash and `git status` before and after it
      and parks on a difference"

## Verify
```bash
python -m unittest driver.tests.test_review_snapshot
```

## Notes
- No `Replaces:`: C12.6 names a new branch, a stash and the rest, and each still parks.
- Departure from `plan.md`, "The reviewer", which says the refs with no exception: this leaves out one.
- Known limit: a reviewer or plan-auditor that itself moved `origin/dashboard-data` is not seen. The
  read-only hook refuses it a direct `git push` or `git fetch`, but passes the project's own publish
  script. The branch holds counts, no code.
- Known limit: the remote's name and the branch's are the kit's (`dashboard/build/publish-counts.py`),
  written in the driver, not read from the project.
- `tooling/guards/auditor-guard.py` has the same false alarm: it refused the track-reviewer's report on
  this very change, when a counts push moved the ref. Not fixed here, it is not the driver's.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the spec, a code
  comment and the PR's draft said the hook runs in the reviewer's session too, and that the read-only
  hook refuses every push; a boxed reviewer runs no project hook, and the publish script passes. Fixed
  in this PR.
