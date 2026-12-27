# The counts branch moving is not a session's change

## What changes
The driver compares the project's refs before and after a reviewer's or a plan-auditor's session and
parks when one moved. `refs/remotes/origin/dashboard-data` is now left out of that comparison: the
kit's own session hooks push the counts to that branch while the session reads. Every other ref still
parks the run.

## Why
In the run on `woordjes` (2026-12-27) the driver parked #55 with "the plan-auditor changed the refs".
The session ran from 13:11:37 to 13:15:55 UTC, and the reflog of `origin/dashboard-data` has a push at
13:11:56, which the project's `SessionStart` hook makes. The run then waited for the maintainer.

## Acceptance criteria
- [ ] S-counts-branch-not-a-change.1 **new** — `review.changed`, with `before` and `after` taken by
      `review.snapshot`, gives `None` when `refs/remotes/origin/dashboard-data` is made between them,
      and `None` when it moves to another commit.
      Test: `ReviewSnapshotTest.test_counts_branch_left_out`.
      Red today: `Lists differ: ['the refs', 'the refs'] != [None, None]`.
      Plan: none — the maintainer's decision of 2026-12-27, after the run on `woordjes`
- [ ] S-counts-branch-not-a-change.2 **hold** — The same two moves of a local branch or a tag named
      `dashboard-data`, of `refs/remotes/origin/dashboard-data-2` or of `refs/remotes/origin/main`
      still give "the refs".
      Test: `ReviewSnapshotTest.test_other_refs_named`.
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
  read-only hook refuses it a push and a fetch, and the branch holds counts, no code.
- Known limit: the remote's name and the branch's are the kit's (`dashboard/build/publish-counts.py`),
  written in the driver, not read from the project.
