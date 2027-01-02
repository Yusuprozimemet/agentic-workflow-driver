# A restart resumes the session that made the open pull request

## What changes
`driver.json` takes an optional `resume_after_restart`, true or false; absent is false. When it is
true and `on` finds one pull request open at its start, the driver looks in its run log for the
session that opened it or last fixed it: the one an "opened: #N" end line or a `fix` line names, or
else the step's session that was running when the pull request was created. A red check or a reviewer's blocker then resumes that
session, as it does in the run that opened the pull request, and the two fixes are counted over
both runs. The first prompt after the restart says to go back to the pull request's branch, since
the start may have moved the project to `main`. Before, such a pull request always parked.

It still parks, in today's words, when the key is absent or false, when the run log names no session
for the pull request or cannot be read, and when the project's tree is not clean.

## Why
The maintainer asked for it on 2027-01-02. In the run logs of woordjes and trading-workflow a
pull request found open at a start parked ten times on a reviewer's blocker, several for one line
of the description out of date. On those logs this change finds the session for six of the ten;
the other four are three pull requests no session opened (#16, #86 and #155 of woordjes).

That a session can be resumed after a restart was tested first, live, on Claude Code 2.1.322: a
session that had ended and one killed in the middle of a command each answered, in a new process,
with a word only the first had been given; an unknown id exits 1. In the two projects' state
folders all 181 step sessions, each run in a container that is gone, still have their transcript.

## Acceptance criteria
Tick each box in this PR once its evidence is in the PR body; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").
- [ ] S-resume-after-restart.1 **new** — `config.problems` gives the one line `cannot start:
      driver.json's resume_after_restart must be true or false` for the values 1, "true", null and
      [], and no line for true, for false and for an absent key.
      Test: `ResumeConfigTest.test_true_or_false`.
      Red today: the key is not read, so the four bad values give no line.
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [ ] S-resume-after-restart.2 **new** — With the key true and a run log in which a session's end
      line is "opened: #12 from ...", `on` finds #12 open and the reviewer answers a blocker: that
      session is resumed once, with `--resume <its id>`, a `fix` line with `n` 1 is written, the
      prompt's first line says to switch to the branch of #12 and its second is "The reviewer found
      a blocker on #12:"; the next review has no blocker and #12 is merged, with no park.
      Test: `ResumeAfterRestartTest.test_blocker_resumes_the_session`.
      Red today: "park: the reviewer has a blocker on #12: no test", and no session is resumed.
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [ ] S-resume-after-restart.3 **new** — The same with a red check, then a green one: the second
      line of the prompt is "The required checks failed on #12: tests." Red twice, the second
      prompt starts with that line: the branch is named only once.
      Test: `ResumeAfterRestartTest.test_red_check_resumes_the_session` and
      `ResumeAfterRestartTest.test_second_fix_is_not_told_again`.
      Red today: "park: the checks on #12 are red: tests".
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [ ] S-resume-after-restart.4 **new** — The fixes before the restart count: with two `fix` lines
      of that session in the run log a blocker gives "park: the reviewer still has a blocker on #12
      after two fixes" and resumes nothing; with one, whose session then parked, the same session
      is resumed and the line written has `n` 2, though another session opened #9 since.
      Test: `ResumeAfterRestartTest.test_fixes_before_the_restart_count` and
      `ResumeAfterRestartTest.test_a_parked_fix_is_resumed`.
      Red today: "park: the reviewer has a blocker on #12: no test" in both.
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [ ] S-resume-after-restart.5 **new** — With no line that names #12, the session that was running
      when #12 was created, on a branch of its step, is resumed on a blocker: one whose end line is
      a park after that time, and one that was killed and has no end line. A review's start line is
      not taken for it.
      Test: `ResumeAfterRestartTest.test_a_session_that_opened_it_and_parked` and
      `ResumeAfterRestartTest.test_a_session_killed_after_it_opened_it`.
      Red today: "park: the reviewer has a blocker on #12: no test" in both.
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [ ] S-resume-after-restart.6 **new** — With the container keys the resumed command is a `docker
      run` named `driver-<its id>` with the container's settings, and the run's record takes the
      session's id, step and start. A probe of the container that fails gives its line and no
      command.
      Test: `ResumeInTheContainerTest.test_the_command` and
      `ResumeInTheContainerTest.test_a_container_that_fails_the_probe`.
      Red today: `driver/restarted.py` does not exist.
      Plan: none — the maintainer's request of 2027-01-02; "Recovery", rule 4, says so in this PR
- [ ] S-resume-after-restart.7 **hold** — With the key absent, and with it false, the same run
      parks "park: the reviewer has a blocker on #12: no test", resumes nothing and writes no `fix`
      line.
      Test: `ResumeAfterRestartTest.test_absent_parks` and `ResumeAfterRestartTest.test_false_parks`.
      Plan: none — C06.4 and C12.15 stay in force as written
- [ ] S-resume-after-restart.8 **hold** — With the key true it parks the same way when the run log's
      only session opened #120, when #12 was created after the step's session ended, when its
      branch is not the step's, and when the project holds an untracked file.
      Test: `ResumeAfterRestartTest.test_no_session_in_the_log_parks`,
      `ResumeAfterRestartTest.test_opened_by_hand_after_the_session_parks`,
      `ResumeAfterRestartTest.test_another_branch_parks` and `ResumeAfterRestartTest.test_dirty_tree_parks`.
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
