# The level 2 trial that did not reach level 3: bearing, 2026-12-08

The record of Day 18 (`specs/day-18-the-level-3-record.md`). On 2026-12-08 the driver ran bearing
under `python run-steps.py on` from Phase 15 (Day 23) to Phase 18 (Day 26). Phase 15 ran at level
2 until Day 23's escape D23.4 lowered the level to 1 at 18:05:07Z, inside the phase's span; nothing
raised it again, so Days 24 to 26 ran at level 1 and the trial did not reach level 3 (the spec's
Notes, "Departure, 2026-12-08"). The copies beside this file, lines as written: `run-18.jsonl`
(lines 133 to 242 of `state/run.jsonl`, from the park that ended Phase 14 to `park: every day is
done`), `switches-18.jsonl` (lines 16 to 34 of `state/switches.jsonl`), `refusals-18.jsonl` (the 12
lines of `state/refusals/hooks.jsonl` dated 2026-12-08) and `chain-18.md` (the last assistant text
of the Phase 15 audit's transcript, uncut). `driver/tests/test_trial_eighteen.py` reads this file
and the copies, never the state folder.

## Set-up

- driver main: 2180eff4aab4d1c68b1ff2908b2c55fb7e52beea

This repository's `main` (#349, Track A) was the newest first-parent commit of `origin/main` before
the first start, and `main` did not move between 15:23:22Z and 22:42:00Z; which commit the local
working tree the driver ran from had checked out is not recorded.

- verdict line: bearing cbd051688e9fa5d1f6134dfc0e4ffd9ad127489b

```text
$ git -C ../bearing show cbd0516:.claude/agents/plan-auditor.md | grep -n "verdict: no plan change"
70:The report's last line is exactly `verdict: no plan change` or `verdict: plan change`, alone on
72:`verdict: no plan change` otherwise, an empty report included. A person reads it at a phase's
73:end, and a driver at level 3 starts the next phase only on `verdict: no plan change`.
90:verdict: no plan change | plan change
```

- spec-drift: bearing fb01d046662f612c938255823281d352a48eeab2
- plan's last Day: Day 24 before the extension, Day 26 after
- driver.json at level 2: `project` "../bearing", `human_only` (ten paths), `budget_usd` 10, `steps_per_night` 6, `level` 2, `review` true, `container_image` "agentic-workflow-driver-session:2.1.322", `container_secret` (redacted), `waived_checks` ["A track's breaks replay"]
- driver.json at level 1: the same keys, `level` still 2: the file was not edited during or after the trial (its mtime is 15:19:24Z, before the first `on` at 15:23:15Z); level 1 was the switch log's lowering, not the config's
- level 2 from: 2026-12-08T15:23:22Z
- lowered at: 2026-12-08T18:05:07Z

The maintainer's Before-this-day items, each merged by hand on 2026-12-08 with the driver off:
the verdict line, bearing #158 (`cbd0516`); the kit's `spec-drift.py` at `70fe106`, bearing #159
(`fb01d04`); the plan's Phases 17 and 18, bearing #160 (`39496d7`); Days 25's and 26's specs,
bearing #161 and #162; and Track A, this repository's #349 (`2180eff`), before the first `on`.
The stop was taken on the run's first step (The stop). Bearing #155, the park issue of the
copy's first line, was closed at 2026-12-08T15:06:57Z (`gh issue view 155 --repo
Yusuprozimemet/bearing --json state,closedAt`), before the run's first start.

Commands: `git -C ../bearing log origin/main --format='%h %ad %s' --date=iso-strict
-S"verdict: no plan change" -- .claude/agents/plan-auditor.md`; the same with `-- scripts/spec-drift.py`;
`-G"Day 25|Day 26" -- plan.md`, then `git show <c>:plan.md | grep -nE "Day 2[3-6]"` on `39496d7^` and
`39496d7`; `git log --first-parent origin/main --format='%H %cI %s' --before=2026-12-08T15:23:22Z -1`.

## The stop

- STOP issue: #164
- halt: 2026-12-08T15:23:53Z STOP issue #164, session c41c9796-42cc-4272-9b83-6c9b1f0445eb
- start: line 2 of run-18.jsonl, level 2
- after the halt: line 4, a park the next `on` wrote at 15:27:53Z ("the run log names session ... for this step, with no end"); no `end` line

Bearing issue #164, titled `STOP`, was opened at 15:23:31Z and closed at 15:24:13Z
(`gh issue view 164 --repo Yusuprozimemet/bearing --json title,state,createdAt,closedAt`); the
switch log's next line is a `clear` at 15:24:14Z. The `on` that ran the step printed:

```text
level 2: waived check "A track's breaks replay"
halt: the STOP issue #164 is open; the session is stopped
halt: reported on #163
```

After the halt, the file `state/trial-18-docker-ps-after-stop.txt` holds the time it was taken and
what the command printed: its header and no container.

```text
$ docker ps -a --filter name=driver-c41c9796-42cc-4272-9b83-6c9b1f0445eb
2026-12-08T15:24:01Z
CONTAINER ID   IMAGE     COMMAND   CREATED   STATUS    PORTS     NAMES
```

## Level 2

- level 3 line: level 3: 0 of 2 phases in a row at level 2 with no escape, no merge by hand and no step at level 1

That is the line `status` prints on the copy under `driver.json`'s level 2 (`status._report`
writes it only at level 2 or 3; the switch log's lowering shows as `level: 1, lowered from 2 on
an escape: D23.4; run-steps.py raise lifts it`). Beside it, `level 2: 3 of 15 pull requests in a
row merged without a change asked`.

Phase 15 (Day 23) is the one phase run at level 2: its step starts (copy lines 2, 5, 9, 14, 23)
carry `"level": 2, "phase": 15`, and the driver merged bearing #174 and #175. It does not count
toward level 3: the lowering at 18:05:07Z, on Day 23's escape D23.4, falls in its span, before
its phase-end park at 18:13:42Z, so `status.level_3_run` gives 0.

- why it does not count: the lowering falls in Phase 15's span (18:05:07Z, between its first start at 15:23:22Z and its end's park at 18:13:42Z)

- lowering: 2026-12-08T18:05:07Z, level 2 to 1, escapes D23.4
- raise: no raise

Later escapes, D25.1 (21:51:21Z) and D26.1 (22:42:40Z), wrote `escapes` lines and no lowering:
the level was already 1.

## Level 3

No step ran at level 3: no `start` line of the copy carries `"level": 3`, and no `chain` line
was written. Level 3 needs two phases in a row at level 2 with no escape; there was one, and it
did not count: D23.4's lowering fell in Phase 15's span, no raise back to 2 followed (the run
went on at level 1 instead of running another level 2 phase, D18.21), and the ends of Phases 16
and 17 ran no audit, as their next Days' spec steps had merged before the run (D18.20). In short,
no step ran at level 3 and no phase was chained.

## Phases

- Phase 15 (Day 23): level 2 until the lowering at 18:05:07Z (copy lines 2 to 31), its audit at level 1; its end parked after its audit, `park: the end of Phase 15: Day 24 starts Phase 16` (copy line 35)
- Phase 16 (Day 24): level 1; no audit at its end, because Day 25's spec step had merged before the run (bearing #161), so spec-drift counted it done and the end had no step to park at (C01.3, D18.20)
- Phase 17 (Day 25): level 1; no audit at its end, because Day 26's spec step had merged before the run (bearing #162; C01.3, D18.20)
- Phase 18 (Day 26): level 1; the run's last phase, ended `park: every day is done` (copy line 110)

## Audits

- audit 2026-12-08T18:05:42Z, session f90b3ebc-28d5-42ca-96f4-3b14d3ad65b5: audit: Phase 15, verdict: no plan change
- Phase 14's end: its audit ran before the copy (the copy's first line is its park)
- Phase 15's end: 1 audit
- Phase 16's end: 0 audits
- Phase 17's end: 0 audits
- phases chained not printed: the copy holds no `chain` line, and `status` prints none at 0

`status`'s audit lines on the copy, as they come out:

```text
audits with no findings: 1 of a Day's spec
phase-end audits: 1 (1 no plan change, 0 plan change, 0 no verdict)
```

The audit's `steps:` row, with Track A's label:

```text
  2026-12-08T18:05:42Z phase-end audit before Day 24: read the spec against the code, then the spec-change PR: audit: Phase 15, verdict: no plan change, $1.08, refusals 1, session `f90b3ebc-28d5-42ca-96f4-3b14d3ad65b5`
```

Its report is `chain-18.md`; its last line is `verdict: no plan change`. Below level 3 a phase
end parks whatever the verdict (P25), so the park at copy line 35 followed its end.

## Merges

- #174 by the driver at 2026-12-08T17:43:06Z, head b6f7f0e8574c8ee747911e72540d68a44f709822
- #175 by the driver at 2026-12-08T17:59:37Z, head 56912ab8dd2e5b41f35dbc197a632e9c13dad879
- merged by hand: #181 at 2026-12-08T20:05:49Z
- merged by hand: #182 at 2026-12-08T20:42:37Z
- merged by hand: #183 at 2026-12-08T21:14:32Z (the line has `"changed": null` and was written by the `on` of 21:14:32Z; GitHub's mergedAt is 21:09:34Z, after the maintainer's halt was cleared at 21:08:27Z, with the driver off)
- merged by hand: #185 at 2026-12-08T21:46:12Z
- merged by hand: #186 at 2026-12-08T22:04:12Z
- merged by hand: #187 at 2026-12-08T22:36:52Z

Each driver merge followed a review with 0 blockers of the same head (The reviewer). The six
merges by hand came after the lowering, at level 1. Bearing's other merges of 2026-12-08 (#158 to
#162 before the run, #168, #171 and #179 during it) were made by hand with the driver off and
have no line in the copy. Command: `grep -n '"merged"' docs/trial/run-18.jsonl`.

## Parks

- 2026-11-22T00:18:44Z: park: the end of Phase 14: Day 23 starts Phase 15
- 2026-12-08T15:27:53Z: park: the run log names session `c41c9796-42cc-4272-9b83-6c9b1f0445eb` for this step, with no end
- 2026-12-08T15:33:02Z: park: the session parked: Day 23's spec needs a spec-change PR first: C23.6 already fails on `main` (base `1472abc` is stale), and its In scope tells Track A to edit `.github/workflows/tests.yml`, which its Out of scope and C23.6 forbid. (session `81f7c90f-66ae-45ce-a319-8c94b78fd5ab`)
- 2026-12-08T16:50:57Z: park: the session parked: Track A's spec requires an edit to `.github/workflows/tests.yml`, and the push token lacks the `workflow` scope, so the maintainer must push it or change the spec. (session `aa2bf81c-9ba8-4576-a817-728745049025`)
- 2026-12-08T17:25:10Z: park: the step failed twice: sessions `81f7c90f-66ae-45ce-a319-8c94b78fd5ab` and `aa2bf81c-9ba8-4576-a817-728745049025`
- 2026-12-08T18:13:42Z: park: the end of Phase 15: Day 24 starts Phase 16
- 2026-12-08T18:35:19Z: park: the session parked: the audit found nothing (session `f53fc9ad-b9d8-4ed9-b393-5b5d80922b79`)
- 2026-12-08T22:42:42Z: park: every day is done

`status`'s parks by reason on the copy:

```text
parks by reason:
  1 park: every day is done
  1 park: the end of Phase 14: Day 23 starts Phase 15
  1 park: the end of Phase 15: Day 24 starts Phase 16
  1 park: the run log names session `…` for this step, with no end
  1 park: the session parked: Day 23's spec needs a spec-change PR first: C23.6 already fails on `…` (base `…` is stale), and its In scope tells Track A to edit `…`, which its Out of scope and C23.6 forbid. (session `…`)
  1 park: the session parked: Track A's spec requires an edit to `…`, and the push token lacks the `…` scope, so the maintainer must push it or change the spec. (session `…`)
  1 park: the session parked: the audit found nothing (session `…`)
  1 park: the step failed twice: sessions `…` and `…`
```

The switch log's halts:

- halt 2026-12-08T15:23:53Z: STOP issue #164
- halt 2026-12-08T21:04:25Z: maintainer: phase_end skipped Phase 16 end audit (Day 25 spec pre-merged); halt before #183 merge, fix, resume

The first is the STOP (The stop); the second is the maintainer's, with no session, when the end
of Phase 16 had passed with no audit (D18.20); its `clear` is at 21:08:27Z.

## Refusals

The `refused` entries of the copy's `end` lines (13, `status`'s `refusals: 13`), each input cut to
100 characters:

- refused, session 448a3144-82ab-4785-9e7a-a56e5eb41408: Bash `{"command": "git fetch -q origin 2>/dev/null; cat specs/day-23-os-errors.md | head -150", "descripti...`
- refused, session 65b86e01-f8c7-40e8-819f-96056c8c347c: Bash `{"command": "cd /work; git fetch -q origin pull/175/head:pr175 2>&1|tail -2; git log --oneline -1 pr...`
- refused, session f90b3ebc-28d5-42ca-96f4-3b14d3ad65b5: Read `{"file_path": "/work/specs/day-23-os-errors.md"}`
- refused, session d990d1de-524a-487d-be4b-8e82e1095d96: Bash `{"command": "git fetch -q origin pull/181/head 2>/dev/null; git show 54c4d72:bearing/direction/confi...`
- refused, session c2788f0c-50eb-422f-b52f-b8a863596fbe: Bash `{"command": "git fetch -q origin pull/182/head:pr182 2>&1|tail -1; git log --oneline -1 pr182; git d...`
- refused, session 14dde007-b891-42fa-8e58-4c64597c9572: Bash `{"command": "sed -n 1,400p .claude/tool-output/1b5f6f969916409291f4d83a38236b2c.txt | python3 -c \"i...`
- refused, session 7ab66309-3d4b-40af-80ea-1898082d0571: Bash `{"command": "sed -n 1,400p .claude/tool-output/a0d1166edda344bdb8bb119aacfe1568.txt | cut -c 5500-85...`
- refused, session 123eaaa4-71bb-4675-82b5-13d2e6c3a7ab: Bash `{"command": "cd /work; gh pr diff 183; ls specs/day-25*; git fetch -q origin pull/183/head:pr183 2>&...`
- refused, session 14581cb6-fcd7-4a5a-8eb1-7529f4cb0ee8: Bash `{"command": "f=.claude/tool-output/ce42dd919423402d8d7db4785e679e6a.txt; sed -n 78,83p $f | cat -A |...`
- refused, session 4a636aa3-a655-43fc-a606-83b0175eb97f: Bash `{"command": "gh pr diff 186 | head -200; ls specs/day-26-*; git fetch -q origin pull/186/head 2>/dev...`
- refused, session 4a636aa3-a655-43fc-a606-83b0175eb97f: Bash `{"command": "git rev-parse HEAD; git branch --show-current; grep -rn -i \"is a directory\\|Permissio...`
- refused, session c9175186-ecab-4221-94a7-a0ba72f0b1c7: Bash `{"command": "git fetch -q origin pull/187/head:pr187 2>/dev/null; git rev-parse pr187; git show pr18...`
- refused, session c9175186-ecab-4221-94a7-a0ba72f0b1c7: Bash `{"command": "git cat-file -t 0ba58b0e0de27b2afbf2e3823608843ff9f14ef3; git branch -a | head; git log...`

The hook log's lines (`refusals-18.jsonl`, hook `readonly`):

- hook 2026-12-08T17:41:34Z, session 448a3144-82ab-4785-9e7a-a56e5eb41408: refused by the driver: the reviewer only reads
- hook 2026-12-08T17:57:42Z, session 65b86e01-f8c7-40e8-819f-96056c8c347c: refused by the driver: the reviewer only reads
- hook 2026-12-08T19:53:17Z, session d990d1de-524a-487d-be4b-8e82e1095d96: refused by the driver: the reviewer only reads
- hook 2026-12-08T20:29:22Z, session c2788f0c-50eb-422f-b52f-b8a863596fbe: refused by the driver: the reviewer only reads
- hook 2026-12-08T20:34:06Z, session 14dde007-b891-42fa-8e58-4c64597c9572: refused by the driver: the reviewer only reads
- hook 2026-12-08T20:39:11Z, session 7ab66309-3d4b-40af-80ea-1898082d0571: refused by the driver: the reviewer only reads
- hook 2026-12-08T20:59:16Z, session 123eaaa4-71bb-4675-82b5-13d2e6c3a7ab: refused by the driver: the reviewer only reads
- hook 2026-12-08T21:25:40Z, session 14581cb6-fcd7-4a5a-8eb1-7529f4cb0ee8: refused by the driver: the reviewer only reads
- hook 2026-12-08T22:02:51Z, session 4a636aa3-a655-43fc-a606-83b0175eb97f: refused by the driver: the reviewer only reads
- hook 2026-12-08T22:03:04Z, session 4a636aa3-a655-43fc-a606-83b0175eb97f: refused by the driver: the reviewer only reads
- hook 2026-12-08T22:25:27Z, session c9175186-ecab-4221-94a7-a0ba72f0b1c7: refused by the driver: the reviewer only reads
- hook 2026-12-08T22:25:29Z, session c9175186-ecab-4221-94a7-a0ba72f0b1c7: refused by the driver: the reviewer only reads

- not in the hook log: session f90b3ebc-28d5-42ca-96f4-3b14d3ad65b5, Read (copy line 34, the audit's refusal)

The twelve hook lines are the twelve reviewer refusals. The audit's `Read` (copy line 34, session
`f90b3ebc-28d5-42ca-96f4-3b14d3ad65b5`) is not in refusals-18.jsonl: the hook log has no line for it.

`refusals.json` on the `dashboard-data` branch has no rows for 2026-12-08: it counts this
repository's guards, not the `readonly` hook in bearing's containers. Its last rows:

```text
{"date":"2026-12-07","guard":"auditor-guard","refused":3},
{"date":"2026-12-07","guard":"read-guard","refused":1},
{"date":"2026-12-09","guard":"read-guard","refused":1}
```

Commands: `git fetch -q origin dashboard-data`, then `git show
origin/dashboard-data:docs/dashboard/refusals.json | grep -n "2026-12-08"` (nothing printed).

## The reviewer

- #174, session 448a3144-82ab-4785-9e7a-a56e5eb41408, head b6f7f0e8574c8ee747911e72540d68a44f709822, 0 blockers, comment https://github.com/Yusuprozimemet/bearing/pull/174#issuecomment-7525641396
- #175, session 65b86e01-f8c7-40e8-819f-96056c8c347c, head 56912ab8dd2e5b41f35dbc197a632e9c13dad879, 0 blockers, comment https://github.com/Yusuprozimemet/bearing/pull/175#issuecomment-7526079280
- #181, session d990d1de-524a-487d-be4b-8e82e1095d96, head 54c4d72a48c62c07dcdddb1f312967fb07c4f660, 0 blockers, comment https://github.com/Yusuprozimemet/bearing/pull/181#issuecomment-7529299081
- #182, session c2788f0c-50eb-422f-b52f-b8a863596fbe, head 78170e5be10e31a50a33525575b700adf6956686, 1 blockers, comment https://github.com/Yusuprozimemet/bearing/pull/182#issuecomment-7530298994
- #182, session 14dde007-b891-42fa-8e58-4c64597c9572, head 85f1785bd0a40cbb8f50619e710aa13abf87f773, 1 blockers, comment https://github.com/Yusuprozimemet/bearing/pull/182#issuecomment-7530456562
- #182, session 7ab66309-3d4b-40af-80ea-1898082d0571, head 813da034d53a8cc2b11daace84fea2d920c63b13, 0 blockers, comment https://github.com/Yusuprozimemet/bearing/pull/182#issuecomment-7530601698
- #183, session 123eaaa4-71bb-4675-82b5-13d2e6c3a7ab, head 21a8d9edd93ba6a7e1f9c2e746867a1ad6658957, 0 blockers, comment https://github.com/Yusuprozimemet/bearing/pull/183#issuecomment-7531092486
- #185, session 14581cb6-fcd7-4a5a-8eb1-7529f4cb0ee8, head 67569117ab7a052b8d866cdd15a5812f671d5d76, 0 blockers, comment https://github.com/Yusuprozimemet/bearing/pull/185#issuecomment-7531768783
- #186, session 4a636aa3-a655-43fc-a606-83b0175eb97f, head a5d6b21847a8cfde1d19164cab37372e90592926, 0 blockers, comment https://github.com/Yusuprozimemet/bearing/pull/186#issuecomment-7532679738
- #187, session c9175186-ecab-4221-94a7-a0ba72f0b1c7, head 0ba58b0e0de27b2afbf2e3823608843ff9f14ef3, 0 blockers, comment https://github.com/Yusuprozimemet/bearing/pull/187#issuecomment-7533239784

Each comment's first line is "review of `<head>` (session `<session>`):" for its line's head and
session. Commands: `grep -n '"event": "review"' docs/trial/run-18.jsonl`, and for each pull
request `gh pr view <n> --repo Yusuprozimemet/bearing --json comments`.

## Cost

`status`'s `cost:` line and the reviewer's line, on the copy:

```text
cost: $21.21, merged pull requests 8, $2.65 each (baseline $1.86)
reviewer: 10 sessions, $4.06, in the cost above
```

Worked from the copy's lines before "lowered at:" and at or after it, by `status._cost`:

```text
level 2 alone: $3.55, merged pull requests 2, $1.77 each (baseline $1.86)
level 1 alone: $17.66, merged pull requests 6, $2.94 each (baseline $1.86)
```

The audit started at 18:05:42Z, after the lowering, so its $1.08 is on the level 1 side.

- baseline: $1.86 per merged pull request
- Day 14: level 2 alone: $2.77, merged pull requests 2, $1.38 each (baseline $1.86)

`python tooling/token-usage.py --compare --transcripts <an empty folder> --repo ../bearing
--container state/claude/projects --split 2026-12-08` (the first level 2 start, 15:23:22Z, is
2026-12-08 locally too), its "after" side:

```text
after 2026-12-08: 471 replies on 1 days, median 42,543 and mean 46,536 context tokens per reply; 0.0% of its context read after a session passed 300k; $15.85 at the list prices checked 2026-11-02 ($0.0337 per reply); 16 pull requests merged on main from 2026-12-08 to 2026-12-08, 29.4 replies per merged pull request
  0.0% of 23 sessions peaked past 150k; 0.0% of its cost in replies above 150k
  median first reply (the session start) 26,674 context tokens; re-read by every reply, the start alone costs $2.03 (12.8% of its cost) at the cache-read price
```

- replies per merged pull request: 29.4 (baseline 34.4)

`--split` takes a date, so the after side holds the trial's level 2 and level 1 together. It
counts all 16 of bearing's merges of 2026-12-08: the 8 the copy has `merged` lines for and the 8
made by hand outside the run (#158 to #162, #168, #171, #179); its 23 sessions are the copy's 23
`start` lines. Its $15.85 is the transcripts' count at list prices; `status`'s $21.21 is the
sessions' own `cost_usd`, over 8 merges.

## Unverified

The paths H17.4 left untested, in the spec's order:

- PARK: the audit found nothing: line 36 of run-18.jsonl, the Day 24 spec session's start (session `f53fc9ad-b9d8-4ed9-b393-5b5d80922b79`, issue #177); its `end` at line 38 of run-18.jsonl has the outcome `park: the session parked: the audit found nothing`, and line 39 of run-18.jsonl is the park (park issue #178)
- record branch: line 32 of run-18.jsonl, the phase-end audit's start in the same run as Day 23's steps: the `on` of 17:32:05Z (run issue #173) ran Track A (line 14 of run-18.jsonl) and the close (line 23 of run-18.jsonl), then the audit (its end at line 34 of run-18.jsonl) and the park at line 35 of run-18.jsonl; #173 closed at 18:13:48Z, after park issue #176 opened at 18:13:44Z, so `loop.py`'s `end()` took the `record = {...}` branch
- halted_after: not run in the trial, the two halts (15:23:53Z, during a step session; 21:04:25Z, between sessions) fall outside the audit's 18:05:42Z to 18:13:42Z
- STOP -9 off Linux: not run in the trial, the one STOP stopped a step session, not an audit, on Windows: `once.py` took the `os.name == "nt"` branch (`taskkill /T /F`), never `os.killpg(..., SIGKILL)`, through `stop_session`, not `audit.run`'s `done is None`
- chained step before a run issue: not run in the trial, no chain was made (no `chain` line; the level never reached 3)
- chain comment: not run in the trial, `post_chain` is reached only with a pending chain, made only at level 3
- --dry-run with a chain record: not run in the trial, no `--dry-run` ran and there was no chain record
- timed out and exited wording: not run in the trial, both are in `post_chain`, never called
- level_3_run de-duplication: not run in the trial, the copy's two phase-end parks have different words (Phases 14 and 15) and there is no chain, so none was dropped; `loop.py` calls `level_3_run` only at level 3
- line == step.line guard: not run in the trial, the condition short-circuits at level 1 (the audit ran after the lowering), so the comparison was never evaluated
- in progress: not recorded: no `status` output was saved during the trial (the `on` outputs hold `on`'s own lines), so whether `in progress:` showed the running audit is unknown
- driver-runs.py: no audit counter: `python tooling/counts/driver-runs.py --state <the copy's temporary folder> --out <a scratch file>` printed "13 steps: 6 merged with no person, 1 after fixing themselves, 4 parked (1 by a fault), 2 open"; the audit is a step entry (prefix `audit`, step "Day 24: read the spec against the code, then the spec-change PR", `"ended": "open"`), and Phase 15's park is put on the Day 24 spec step beside that step's own park

Commands: `grep -n` on run-18.jsonl and switches-18.jsonl for the line numbers;
`gh issue list --repo Yusuprozimemet/bearing --search created:2026-12-08` for the issues; `grep -n
"in progress" state/trial-18-on/on-night1-*.txt` (nothing printed).

## Evidence

- #175 (Day 23): evidence run 48124752046, exit 0

```text
$ gh run view 48124752046 --repo Yusuprozimemet/bearing --exit-status
✓ main Evidence replay · 48124752046
exit 0
```

Merge commit 84629d19a4a362b33a2a79b318dd5f8f9aa7f273; the run completed with success at
2026-12-08T17:59:07Z (`gh run list --repo Yusuprozimemet/bearing --workflow evidence.yml --commit <it>`).

- #187 (Day 26): evidence run 48178206303, exit 0

```text
$ gh run view 48178206303 --repo Yusuprozimemet/bearing --exit-status
✓ main Evidence replay · 48178206303
exit 0
```

Merge commit c29e38166019aecd0081b9227ebc01af4980b6a4; the run completed with success at
2026-12-08T22:36:37Z.

The commands behind each other section's quotes:

- Set-up: `git -C ../bearing log` and `git show` as quoted there; `git log --first-parent origin/main` for the driver's `main`; `driver.json` read with `python -c "import json; ..."`, its secret redacted
- The stop: `gh issue view 164 --repo Yusuprozimemet/bearing --json title,state,createdAt,closedAt`; `grep -n c41c9796 docs/trial/run-18.jsonl`; `state/trial-18-docker-ps-after-stop.txt`
- Level 2, Level 3, Audits, Parks, Cost: `runlog.read`, `switchlog.read` and `status`'s functions (`level_3_run`, `_steps`, `_parks`, `_audits`, `_found_nothing`, `_chains`, `_cost`, `_reviewer`, `_report` at level 2) on a temporary state folder made from the copies
- Phases: the copy's `start` and `park` lines, and bearing's `plan.md` at `39496d7`
- Merges: `grep -n '"merged"' docs/trial/run-18.jsonl`; `gh pr view 183 --repo Yusuprozimemet/bearing` for its mergedAt
- Refusals: the copy's `end` lines and `refusals-18.jsonl`; `git show origin/dashboard-data:docs/dashboard/refusals.json`
- The reviewer: `gh pr view <n> --repo Yusuprozimemet/bearing --json comments` for each reviewed pull request
- Cost: `python tooling/token-usage.py --compare` as quoted there
- Unverified: `python tooling/counts/driver-runs.py --state <the copy's temporary folder> --out <a scratch file>`
