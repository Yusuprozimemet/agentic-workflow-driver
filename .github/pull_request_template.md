## User story

<!-- In plain words someone non-technical can follow: who needs this, what they
     want, and why it matters. No code names, file paths or jargon. Say the goal,
     not how it was built. -->


As a [type of user],
I want [goal or capability],
so that [benefit or outcome].

Ability: [one of rehearse, stop, loop, park, recover, see, record]

## What I built

<!-- One or two sentences. What does this change do? Then the rung of the size-of-change
     ladder (specs/README.md): area branch (say "light" when it is), short spec or day spec,
     and on a day spec which PR it is: spec change, plan change, track or close. An area PR opened while a Day is open says
     which of that Day's steps it unblocks. Over 400 changed lines: an `Oversized: <why>` line. -->

Size of change:

## Why this approach

<!-- The diff already shows what changed. Explain why you did it this way, and
     what you considered instead. "An AI wrote it" is not an answer here, and it
     will not be an answer in review either. Each break on purpose is one line of
     its own, `broken: <what> → <what it reported>`, or `broken: none → <why>`, with
     the `manifest: {...}` line tooling/breaks/break.py printed above it. On a day-NN/ branch,
     run the break with `break.py --record`, commit specs/breaks/day-NN.json, and paste
     what `python tooling/breaks/break-lines.py` prints. A new test: paste the `seen red:`
     line seen-red.py printed. A brief with cases changed: paste the lines
     `python tooling/agents/agent-cases.py <agent>` printed. -->

## Where to look

<!-- The maintainer's merge is a go-ahead, not a line-by-line review: say what CI and
     the auditors did not check, and where a reader should look. Then one line per
     defect found, in the form and with the closed `found:` list of specs/README.md
     ("Record every defect"), the same line the Day's Notes take; and every departure: a criterion not met as written, a premise that looked wrong,
     a mistake of your own. Write "None" for each list that is empty. -->

## Contract impact

<!-- A contract here is what the driver reads from a project made from the kit: the
     sentences `next_step()` returns and the `--out` JSON's fields (`plan.md`, "What the
     driver needs from the kit"). The maintainer reviews a change to it. A change that
     seems to need an edit to ContractTest is a stop-and-ask, not a patch. -->

None

## How to run

<!-- The exact commands a reviewer runs to see this working. -->

```bash

```

## Self-check

- [ ] `python tooling/gates/pre-push.py` passed on the committed branch (a light area PR:
      the related tests, then `--skip-tests`; the full suite is CI's)
- [ ] No secrets, tokens, or connection strings in the diff
- [ ] This pull request does one thing
- [ ] Track PRs only: each new test was seen red on the code before the change with
      `seen-red.py`, for the reason the spec gives
- [ ] Every number in this description was counted from the diff or a run, not copied
- [ ] Spec changes only: every acceptance criterion is tagged `new` or `hold`, carries a
      `Plan:` line, and each check has been seen to fail (see `specs/README.md`)
- [ ] Spec changes only: every spec-auditor finding is listed, one line each, with one ending:
      fixed, known limit (why), maintainer action, or rejected (why), and the fixes were
      sent back to the spec-auditor with "recheck"
