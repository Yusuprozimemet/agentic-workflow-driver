# A restart resumes the session that made the open pull request

## What changes
`driver.json` takes an optional `resume_after_restart`, true or false; absent is false. When it is
true and `on` finds one pull request open at its start, the driver looks in its run log for the
session that opened it or last fixed it: the one an "opened: #N" end line or a `fix` line names, or
else the step's newest session, when it was running as the pull request was created. A red check or a reviewer's blocker then resumes that
session, as it does in the run that opened the pull request, and the two fixes are counted over
both runs. The first prompt after the restart says to go back to the pull request's branch, since
the project may have been switched meanwhile, and to keep commits that are not pushed. Before, such a pull request always parked.

It still parks, in today's words, when the key is absent or false, when the run log names no session
for the pull request or cannot be read, and when, at the first fix, the project's tree is not clean
or its HEAD is detached.

## Why
The maintainer asked for it on 2027-01-02. In the run logs of woordjes and trading-workflow a
pull request found open at a start parked ten times on a reviewer's blocker, several for one line
of the description out of date. On those logs this change finds the session for six of the ten;
the other four are three pull requests no session opened (#16, #86 and #155 of woordjes).

That a session can be resumed after a restart was tested first, live, on Claude Code 2.1.322: a
session that had ended and one killed in the middle of a command each answered, in a new process,
with a word only the first had been given; an unknown id exits 1. In the two projects' state
folders all 170 step sessions, each run in a container that is gone, still have their transcript.

## Acceptance criteria
Tick each box in this PR once its evidence is in the PR body; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").
- [x] S-resume-after-restart.1 **new** — `config.problems` gives the one line `cannot start:
      driver.json's resume_after_restart must be true or false` for the values 1, "true", null and
      [], and no line for true, for false and for an absent key.
      Test: `ResumeConfigTest.test_true_or_false`.
      Red today: the key is not read, so the four bad values give no line.
      broken: the config takes any value for resume_after_restart → AssertionError: differs: "true", 1, [], null
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [x] S-resume-after-restart.2 **new** — With the key true and a run log in which a session's end
      line is "opened: #12 from ...", `on` finds #12 open and the reviewer answers a blocker: that
      session is resumed once, with `--resume <its id>`, a `fix` line with `n` 1 is written, the
      prompt's first line says to switch to the branch of #12 and its second is "The reviewer found
      a blocker on #12:"; the next review has no blocker and #12 is merged, with no park.
      Test: `ResumeAfterRestartTest.test_blocker_resumes_the_session`.
      Red today: "park: the reviewer has a blocker on #12: no test", and no session is resumed.
      broken: the end line that names the pull request is not read → AssertionError: differs: fixes, merged, parks, prompts, resumed
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [x] S-resume-after-restart.3 **new** — The same with a red check, then a green one: the second
      line of the prompt is "The required checks failed on #12: tests." Red twice, the second
      prompt starts with that line: the branch is named only once.
      Test: `ResumeAfterRestartTest.test_red_check_resumes_the_session` and
      `ResumeAfterRestartTest.test_second_fix_is_not_told_again`.
      Red today: "park: the checks on #12 are red: tests".
      broken: every fix is told to go back to the branch → AssertionError: differs: 1
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [x] S-resume-after-restart.4 **new** — The fixes before the restart count: with two `fix` lines
      of that session in the run log a blocker gives "park: the reviewer still has a blocker on #12
      after two fixes" and resumes nothing; with one, whose session then parked, the same session
      is resumed and the line written has `n` 2, though another session opened #9 since.
      Test: `ResumeAfterRestartTest.test_fixes_before_the_restart_count` and
      `ResumeAfterRestartTest.test_a_parked_fix_is_resumed`.
      Red today: "park: the reviewer has a blocker on #12: no test" in both.
      broken: a fix line does not name the session → AssertionError: differs: 0, 1
      broken: the fixes before the restart are not counted → AssertionError: differs: fixes, merged, parks, prompts, resumed
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [x] S-resume-after-restart.5 **new** — With no line that names #12, the session that was running
      when #12 was created, on a branch of its step, is resumed on a blocker: one whose end line is
      a park after that time, and one that was killed and has no end line. A review's start line is
      not taken for it.
      Test: `ResumeAfterRestartTest.test_a_session_that_opened_it_and_parked` and
      `ResumeAfterRestartTest.test_a_session_killed_after_it_opened_it`.
      Red today: "park: the reviewer has a blocker on #12: no test" in both.
      broken: a session that parked is not looked for → AssertionError: differs: 0, 1
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [x] S-resume-after-restart.6 **new** — With the container keys the resumed command is a `docker
      run` named `driver-<its id>` with the container's settings; the run's record takes the
      session's id, step and start, and `run.json` its id and step. The container's probe does not
      run at the start; one that fails at the first fix gives its line and exit 2, with no `fix`
      line and no session.
      Test: `ResumeInTheContainerTest.test_the_command` and
      `ResumeInTheContainerTest.test_a_container_that_fails_the_probe`.
      Red today: `driver/restarted.py` does not exist.
      broken: run.json keeps no session → AssertionError: differs: run.json
      broken: a failed probe does not stop the fix → FAILED (errors=1)
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [x] S-resume-after-restart.7 **hold** — With the key absent, and with it false, the same run
      parks "park: the reviewer has a blocker on #12: no test", resumes nothing and writes no `fix`
      line.
      Test: `ResumeAfterRestartTest.test_absent_parks` and `ResumeAfterRestartTest.test_false_parks`.
      broken: the session is resumed without the key → AssertionError: differs: fixes, merged, parks, prompts, resumed
      broken: false read as true → AssertionError: differs: fixes, merged, parks, prompts, resumed
      Plan: none — C06.4 and C12.15 stay in force as written
- [x] S-resume-after-restart.8 **hold** — With the key true it parks the same way when the run log's
      only session opened #120, when #12 was created after the step's newest session ended
      (an older one that was killed is not taken) or before its session started, when its branch is
      not the step's, and when the project holds an untracked file.
      Test: `ResumeAfterRestartTest.test_no_session_in_the_log_parks`,
      `ResumeAfterRestartTest.test_opened_by_hand_after_the_session_parks`,
      `ResumeAfterRestartTest.test_an_older_killed_session_is_not_taken`,
      `ResumeAfterRestartTest.test_a_session_started_after_it_parks`,
      `ResumeAfterRestartTest.test_another_branch_parks` and `ResumeAfterRestartTest.test_dirty_tree_parks`.
      broken: the number is not read whole → AssertionError: differs: fixes, merged, parks, prompts, resumed
      broken: a session that ended before the pull request is taken → AssertionError: differs: fixes, merged, parks, prompts, resumed
      broken: an older killed session is taken → AssertionError: differs: fixes, merged, parks, prompts, resumed
      broken: a session started after the pull request is taken → AssertionError: differs: fixes, merged, parks, prompts, resumed
      broken: any branch is the step's → AssertionError: differs: fixes, parks, prompts, resumed
      broken: the blocker's fix does not read the tree → AssertionError: differs: fixes, merged, parks, prompts, resumed
      Plan: P18 "No command that can lose work"
- [x] S-resume-after-restart.9 **hold** — The tree is read at the fix, not at the start: on a
      project clean at the start, a file written while the checks run, or a HEAD detached then,
      gives "park: the checks on #12 are red: tests"; left alone, the session is resumed.
      Test: `TreeAtTheFixTest.test_a_file_changed_during_the_wait_parks`,
      `TreeAtTheFixTest.test_a_detached_head_parks` and
      `TreeAtTheFixTest.test_a_clean_tree_is_resumed`.
      broken: a changed tree is not seen → AssertionError: differs: 0
      broken: a detached HEAD is not seen → AssertionError: differs: 0
      Plan: P18 "No command that can lose work"

## Verify
```bash
python -m unittest driver.tests.test_resume_after_restart
```

## Notes
- No `Replaces:`: C06.4 and C12.15 park a pull request found at a start on a config without the key,
  and do so still. Making the key the default would replace both, which takes a day spec.
- The key is not set in any project by this change: the maintainer adds
  `"resume_after_restart": true` to the `driver.json` of each.
- A killed session has no end line, so a pull request opened by hand on its branch later is taken
  for its own. It is still the step's one session ("Recovery", rule 4).
- **Defect** — found: self · cause: spec · made: none · catchable: self · the first draft read only
  the log lines that name the pull request, and missed a session that opened it and then parked:
  replayed on the two projects' logs it found five of the ten parks' sessions. Fixed in this PR.
- A transcript that is gone makes the resumed session exit 1, which parks as "the session ended
  without a result" and uses one fix.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · an older session that was killed was taken for a pull request opened after the step's newest session had ended. Fixed in this PR.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · the tree was read at the start and not at the fix, so work begun during the wait was not seen, and a detached HEAD never was. Fixed in this PR.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · the first prompt said to bring the branch up to its remote, which a session could do with a reset that drops commits not pushed. Fixed in this PR.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · a container probe that failed ended a run whose pull request needed no fix. Fixed in this PR.
- **Defect** — found: track-reviewer · cause: implementation · made: none · catchable: self · no test read `run.json`, the probe's line on its way out, or a session started after the pull request. Fixed in this PR.
- **Defect** — found: track-reviewer · cause: spec · made: none · catchable: self · the reason for the first prompt was wrong (the driver leaves the tree alone while a pull request is open), and the 181 sessions counted 11 phase audits as steps. Fixed in this PR.
- **Defect** — found: CI · cause: process · made: none · catchable: self · two lines of `driver/loop.py` that recorded breaks of C06.4 and C12.15 find by their text were rewritten, so neither break applied. Fixed in this PR: the lines are back, and the tree is read before them.
- A closing pull request found at a start now sends "done: Day N closed" when merged, with the key
  true: the run's record holds the real step.
