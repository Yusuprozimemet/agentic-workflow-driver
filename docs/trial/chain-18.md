Verdict: consistent, with 2 findings, neither of which blocks Phase 16. Phase 15 delivered what `plan.md` asked of it, and Day 24's spec still matches today's code. A hand-off from Day 14 was dropped, and since then the token counts the notebook reports have been wrong.

Findings
1. [fix before Day 24's close] `specs/day-14-description-length.md:150`, `CLAUDE.md:40-41`, `specs/day-23-os-errors.md:213-214`, `docs/lab-notebook.md:1042-1043` (Days 16–22 say the same)
   Claims: Day 14 handed a change to the maintainer: in the driver's container, `scripts/token-usage.py` needs `--transcripts <dir>`, and the day's rows must be checked before committing. Every close from Day 16 to Day 23 says the refreshed `token-usage.json` "tags no row with Day NN": 87 rows, 2026-10-28 to 2026-11-21, $361.85.
   True: the hand-off was never applied. CLAUDE.md step 3 still says only "Run `python scripts/token-usage.py`". The default path doesn't exist here, while the transcripts do. So every close since Day 15 counted nothing and committed a stale file. The Tokens panel and the notebook's token claims rest on it.
   Evidence: `ls -d ~/.claude/projects /claude/projects` printed "cannot access '/home/node/.claude/projects'" and `/claude/projects` (57 transcripts under `-work`). `git log -1 -- docs/dashboard/token-usage.json` printed `e2e0121 Sat Nov 21 2026`. `python scripts/token-usage.py --transcripts /claude/projects --out /tmp/aud/tu.json` (on a scratch copy) printed "117 rows, 2026-10-28 to 2026-12-08, … $390.24". Of those, 32 rows differ from the committed file, by day: 15:2, 16:2, 17:2, 18:3, 19:3, 20:2, 21:3, 22:4, 23:2, untagged:9.
   Fix: none to `plan.md` or Day 24's spec. The maintainer applies the Day 14 hand-off to CLAUDE.md step 3, or Day 24's close runs `--transcripts /claude/projects` and corrects the "tags no row" lines for Days 16–23.
2. [note] `specs/day-23-os-errors.md:183-187` (D23.4), `specs/day-24-config-not-utf8.md:139-141`
   Claims: CLAUDE.md step 1 requires a plan-auditor run on a phase's first day and a spec-auditor run on every day.
   True: Phase 15 started with neither (D23.4), and its stale base (D23.1) was the kind of thing that run catches. Day 24's only spec-auditor record is still the shared run in #121, against `main` at `8a17f82`, before Days 15–23 merged. This report covers Phase 16's plan audit. The day-level spec-auditor run is still owed before Track A. My checks below found every Day 24 premise true today.
   Fix: none, just know it.

Hand-offs:

| Hand-off | Outcome |
|---|---|
| Day 14 → maintainer, CLAUDE.md: `token-usage.py --transcripts <dir>` | dropped (finding 1) |
| Day 23: "This day leaves no new hand-off" (spec:215, notebook:1041) | done: nothing to carry |
| Days 19–22: "no new hand-off" each | done: nothing to carry |
| H01.1–H11.1 (lab notebook, Days 1–12), H03.1 and H04.2 (closed by Day 13) | done by earlier closes; not re-verified one by one here |
| Day 14 "e.g. " ending a sentence; Day 15 a commit that swaps two names stays untested | known limits no day owns, stated as such; no phase schedules them |
| `test_*` comments: `grep -rnoE "for Day [0-9]+|Day [0-9]+ must|until Phase|expires on Day|TODO day-"` over `tests/` and `bearing/` | none found |

Checked and consistent:
- **Phase 15 coverage:** each line of `plan.md`'s Phase 15 is delivered. The `--out` line is C23.1, the `--data` line C23.2, SQLite's text C23.3, and the unedited pinning tests C23.4.
- **Phase 15 code:**
  - `bearing/cli.py:156` and `:274-277` hold the split `except` with `exc.strerror or exc`.
  - `unittest` on `test_os_errors`, `test_broken_store` and `test_page_cli` passed.
  - `git diff --exit-code 714412f -- tests/test_broken_store.py tests/test_page_cli.py` exited 0.
- **Phase 16 coverage:** each outcome `plan.md` names has a criterion. The `ff fe` line for `direction` is C24.1, for `page` (no `--out` written) C24.2, and the `ConfigError` from `_read` for both readers C24.3. The byte order mark keeping its line is C24.4, and the missing/not-TOML lines staying is C24.5.
- **Phase 16 premises:**
  - `_read` catches only `tomllib.TOMLDecodeError` (`bearing/direction/config.py:19-27`).
  - Both commands read the config before looking for the store (`bearing/cli.py:101-110`, `:129-138`).
  - Day 20's reason "not UTF-8" exists at `cli.py:254-255`.
- **Day 24's "Red today" lines, run on today's `main`:**
  - `direction` and `page` with the `ff fe` config: exit 1, empty stdout, a traceback ending "UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte", and no `--out` file.
  - `load_config` and `load_rules` each raise `UnicodeDecodeError`.
  - The byte-order-mark config prints exactly "bearing: cannot read config <bom>: Invalid statement (at line 1, column 1)".
  - The traceback is 19 lines here (Linux, Python 3.13), not the 22 in the Notes (Windows, 3.12). That number is in no criterion.
- **Day 24's holds:**
  - C24.5's `git diff 714412f`, C24.6's and C24.7's `git diff 5e4df8b` (with `tests.yml` excluded) each exited 0.
  - The only change under those paths since `5e4df8b` is `tests.yml`, from #171 (`09872aa`).
  - `tests.yml:27` runs `python -m pytest -q -rf`.
- **Test count:** the `unittest` loader collects 149 tests on `main`, which matches Day 24's starting count. The chain 149 → 153 → 156 → 159 holds across Days 24–26.
- **`Replaces:` lines:** the behaviour index shows 190 criteria in force (run with a stub numpy). No test pins a config's encoding (`grep` for `UnicodeDecodeError`, `\xff` and "Invalid statement" under `tests/` found only the `--prs` tests), so Day 24 needs no `Replaces:` line.
- **Phase 16 against Phase 17:** Day 25 builds on Day 24's prefix and on `tests/test_config_bytes.py`, in the order item 2 of the 2026-12-08 course correction sets. No contradiction.
- **`plan.md`:** nothing in the code shows a count, order or dependency in it to be wrong.

Not checked, and why:
- **`pytest -q` and `ruff`:** neither pytest nor ruff is installed in this environment. I ran tests with `unittest`, which doesn't count subtests.
- **`test_direction_cli`:** it failed with "No module named bearing" because `bearing` isn't installed editable here. That's the environment, not the code.
- **`spec-drift.py`:** it needs numpy, which isn't installed, so I couldn't rebuild the dashboard. The behaviour index did run, with a stub numpy in `/tmp`.
- **Break replays in `specs/breaks/day-23.json`:** not re-run. The close records replaying all 8.
- **Windows reasons:** I ran on Linux only, so the Windows lines were not checked.

Nothing in the repository was changed. My scratch files are in `/tmp/aud`.

verdict: no plan change
