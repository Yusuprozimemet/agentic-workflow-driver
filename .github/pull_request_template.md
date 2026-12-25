## User story

<!-- In plain words someone non-technical can follow: who needs this, what they
     want, and why it matters. No code names, file paths or jargon. Say the goal,
     not how it was built. A change nobody outside the repository sees says so
     ("As the maintainer, ..."): never invent a user for it. Only the story and its
     Ability: line go here; the dashboard shows this section's words as the story. -->


As a [type of user],
I want [goal or capability],
so that [benefit or outcome].

Ability: [one of rehearse, stop, loop, park, recover, see, record]

## After this merges

<!-- In the same plain words: what the maintainer can see or do, on the dashboard or
     with the driver, that they could not before. Or "Nothing you can see changes yet:
     this prepares <what>, which <Day NN or PR> shows." -->

## What I built

<!-- One or two sentences. What does this change do? Then the rung of the size-of-change
     ladder (specs/README.md): area branch (say "light" when it is), short spec or day spec,
     and on a day spec which PR it is: spec change, plan change, track or close. An area PR
     opened while a Day is open says which of that Day's steps it unblocks. Over 400 changed
     lines: an `Oversized: <why>` line. Spec: the spec this serves and the criterion IDs it
     covers, or "None". Base: for a track, the `main` commit its branch started from. -->

Size of change:

Spec: · Criteria: · Base:

## Why this approach

<!-- The diff already shows what changed. Explain why you did it this way, and
     what you considered instead. "An AI wrote it" is not an answer here, and it
     will not be an answer in review either. The evidence goes under "Evidence". -->

## Evidence

<!-- One line each, pasted from what the script printed, never written from memory.
     - A new test: the `seen red:` line seen-red.py printed.
     - Each break on purpose: the `manifest: {...}` line tooling/breaks/break.py printed,
       then its `broken: <what> → <what it reported>`; or `broken: none → <why>`. On a
       day-NN/ branch, run the break with `break.py --record`, commit
       specs/breaks/day-NN.json, and paste what `python tooling/breaks/break-lines.py` prints.
     - A brief with cases changed: the lines `python tooling/agents/agent-cases.py <agent>`
       printed.
     - A spec change: each spec-auditor finding, one line, with one ending: fixed, known
       limit (why), maintainer action, or rejected (why). -->

## Where to look

<!-- The maintainer's merge is a go-ahead, not a line-by-line review: say what CI and
     the auditors did not check, and where a reader should look. Then every departure:
     a criterion not met as written, a premise that looked wrong. Write "None" when
     there is none. -->

## Defects

<!-- Every mistake found while making this PR, your own included, one line each, in the
     form and with the closed lists of specs/README.md ("Record every defect"). The Day's
     Notes are the one record: a Defect line goes there when it is found, and this section
     shows the same line. The track-reviewer's findings you took are here,
     `found: track-reviewer`. A close: replace this whole section, heading included, with
     the "## Defects" block `close-views.py` printed, unchanged. -->

None found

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

<!-- Delete each group that does not apply to this PR; never tick a box that does not
     apply. A ticked box is a claim the maintainer may check. -->

Every PR:

- [ ] "User story" and "After this merges" name no file and no code word
- [ ] The related tests ran locally, then `python tooling/gates/pre-push.py --skip-tests` passed
      on the committed branch; the full suite is CI's
- [ ] No secrets, tokens, or connection strings in the diff
- [ ] This pull request does one thing, under 400 changed lines or with an `Oversized:` line
- [ ] Every number in this description was counted from the diff or a run, not copied
- [ ] Every defect found is under "Defects", and every departure under "Where to look"

Light area PRs only:

- [ ] The track-reviewer read the diff before the breaks

Tracks only:

- [ ] `brief-check.py` passed on the brief, and the track-reviewer read the brief and the
      diff; each finding is settled
- [ ] Each new test was seen red on the code before the change with `seen-red.py`, for the
      reason the spec gives, and its `seen red:` line is under "Evidence"

Spec changes only:

- [ ] Every acceptance criterion is tagged `new` or `hold`, carries a `Plan:` line, and
      each check has been seen to fail (see `specs/README.md`)
- [ ] Every spec-auditor finding is under "Evidence", and the fixes were sent back to the
      spec-auditor with "recheck"

Closes only:

- [ ] Each criterion is ticked with its evidence, and every Defect line of every PR opened
      this Day is in the spec's Notes
- [ ] The break manifest is committed, and `pre-push.py`'s "Break lines read as text" passed
      (`close-evidence.py --rehearse` with `--text-only`); CI rehearses the replay
