# The driver's reviewer can run the tests

## What changes
The driver's reviewer could not unpack the pull request's head to run anything on it: the
read-only hook refused `git archive`, as it refuses `git worktree add`. The hook now passes
`git archive` when it only prints the archive, and the reviewer's rules give the command, with a
folder of its own to run in. The rules also asked for the pull request's base with a field the
image's `gh` does not have; they now ask GitHub's API.

## Why
In the run on `woordjes` (2026-12-27, 41 pull requests, 49 reviews) the hook refused 47 commands in
38 reviews, 26 with `git worktree add` and 17 with `git archive`, and 2 of the 49
reviews ran the project's tests. `gh pr view --json baseRefOid` failed 50 times, at least once in
every review: the image holds gh 2.46.0, which answers `Unknown JSON field: "baseRefOid"`.

## Acceptance criteria
Tick each box in this PR once its evidence is in the PR body; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").
- [x] S-reviewer-runs-tests.1 **new** — The read-only hook exits 0 and prints nothing for
      `git archive` piped to `tar`, with `-c core.autocrlf=false`, `--format`, `--prefix` or a path
      too, and logs no refusal. Test: `ReadonlyHookTest.test_archive_reads`.
      Red today: `AssertionError: 2 != 0`.
      seen red: python -m unittest driver.tests.test_readonly_hook.ReadonlyHookTest.test_archive_reads on main → AssertionError: 4 != 0
      broken: git archive refused again → AssertionError: 4 != 0
      Plan: none — the maintainer's decision of 2026-12-27, after the run on `woordjes`
- [x] S-reviewer-runs-tests.2 **hold** — The hook refuses `git archive` with `-o`, `--output`,
      `--remote` or `--exec`, shortened (`--out`, `--rem`, `--ex`), glued (`-ox.tar`) or in a
      cluster (`-vo`), on a continued line or after `2>&1` too, with `-c tar.<format>.command`,
      which names a program, and refuses `git worktree add`; each refusal is logged.
      Test: `ReadonlyHookTest.test_archive_writes`.
      broken: git archive may write a file on a continued line → AssertionError: 11 != 13
      broken: git archive may run a tar program → AssertionError: 12 != 13
      broken: git archive may write a file → AssertionError: 11 != 13
      Plan: P63 "refuse it a git command that changes a repository"
- [x] S-reviewer-runs-tests.3 **new** — `driver/rules/reviewer.md` gives the command that unpacks
      the head in a temporary folder with the line endings the commit has, and the hook passes it.
      Test: `ReviewAgentsTest.test_brief_unpacks_the_head`. Red today: `the brief lacks`.
      seen red: python -m unittest driver.tests.test_review_agents.ReviewAgentsTest.test_brief_unpacks_the_head on main → AssertionError: False is not true : the brief lacks 'D=$(mktemp -d); git -c core.autocrlf=false archive <commit> | tar -x -C "$D"'
      broken: the head unpacked with the line endings of the checkout → AssertionError: False is not true : the brief lacks 'D=$(mktemp -d); git -c core.autocrlf=false archive <commit> | tar -x -C "$D"'
      Plan: none — the maintainer's decision of 2026-12-27, after the run on `woordjes`
- [x] S-reviewer-runs-tests.4 **new** — `driver/rules/reviewer.md` asks for the pull request's base
      with `gh api "repos/{owner}/{repo}/pulls/<n>" --jq .base.sha`, which the hook passes, and
      names `baseRefOid` nowhere. Test: `ReviewAgentsTest.test_brief_asks_for_the_base`.
      Red today: `the brief lacks`.
      seen red: python -m unittest driver.tests.test_review_agents.ReviewAgentsTest.test_brief_asks_for_the_base on main → AssertionError: False is not true : the brief lacks 'gh api "repos/{owner}/{repo}/pulls/<n>" --jq .base.sha'
      broken: the base asked for as baseRefOid again → AssertionError: False is not true : the brief lacks 'gh api "repos/{owner}/{repo}/pulls/<n>" --jq .base.sha'
      Plan: none — the maintainer's decision of 2026-12-27, after the run on `woordjes`

## Verify
```bash
python -m unittest driver.tests.test_readonly_hook driver.tests.test_review_agents
```

## Notes
- No `Replaces:`: C12.4's list of refused calls does not name `git archive`, and C12.5's passes stay.
  Day 12's In scope listed the subcommands the hook passes, without `archive`; this adds it.
- The image's git has `core.autocrlf true` for the Windows checkout, and `git archive` obeys it: in
  the image it unpacked `x\n` as `x\r\n`, and as committed with `-c core.autocrlf=false`.
- Known limit: the unpacked folder has no `.git` and no installed packages, so a test that needs
  either fails there. The rules say that is no finding.
- Known limit, unchanged: the hook reads the command, not what a program does, and a test the
  reviewer runs is a program. Outside a container it runs on the maintainer's machine, as
  `python -m unittest` already could.
- Known limit: an option the shell makes itself (`git archive $O HEAD`, `{-o,x.tar}`) or one after a
  quoted `;`, `&` or `|` is not seen. A session that wants a file can write one with `>` anyway: the
  hook keeps git's own calls to reads, it is no sandbox.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: track-reviewer ·
  the hook passed `git archive` with `-o` on a continued line or after `2>&1`, and with
  `-c tar.<format>.command`; git wrote the file and ran the program in a scratch repository. All
  three are refused in this PR.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · "Why" said
  `baseRefOid` failed 9 times and 3 reviews ran tests, copied from a note; recounted from the 49
  transcripts, 50 and 2. Fixed in this PR.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: track-reviewer ·
  the new rule said to unpack the commit without the case where it is not in the checkout; fixed
  in this PR.
- The plan-auditor the driver starts has the same hook, so it may run `git archive` too.
