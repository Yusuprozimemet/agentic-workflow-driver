# The dashboard

`dashboard/` holds the page this repository publishes and the code that builds it. `build/` holds
`spec-drift.py`, which reads git, GitHub and the specs, and the 28 modules it runs, in
`build/pipeline/`, a folder for each of the first three concerns below (`sources/`, `counts/`,
`build/`), keeping the names they had beside it. `page/` is the page itself: `index.html`, its
script in `js/` and its style in `css/`, and the tables it reads (`file-stations.json`,
`fix-stations.json`, `plain-promises.json`, `user-stories.json`). `config.json` is the project
file: what git cannot tell about this repository, read by `spec-drift.py` and by the tooling
(`tooling/gates/invariants.py`, `tooling/gates/pr-names.py`, `tooling/breaks/seen-red.py`). The tests are in `tests/`:
`python -m unittest discover -s dashboard/tests -t .` runs them all, and `test_dashboard_page.py`
runs the page's tests in `tests/dashboard_page/`, one `test_page_<part>.py` per part of the page
with the harnesses they share in `page_harness.py`.

The data on the `dashboard-data` branch keeps its old names (`docs/dashboard/sessions.json` and the
rest): they are storage keys on that branch, not paths of this one.

## The dashboard's data: sources

| File | What it does |
|---|---|
| `pipeline/sources/spec_drift_common.py` | What every part of spec-drift.py reads: the patterns, the project file's values, and where the page and its data live. |
| `pipeline/sources/spec_drift_git.py` | spec-drift.py's reading of git and GitHub: commands, merges, branches, PRs, runs and parked issues. |
| `pipeline/sources/spec_drift_specs.py` | spec-drift.py's reading of plan.md and the day specs: steps, tracks, criteria, evidence and removals. |
| `pipeline/sources/spec_drift_handoffs.py` | spec-drift.py's reading of hand-offs: what one day defers to a later one, and what lies ahead. |
| `pipeline/sources/spec_drift_data.py` | spec-drift.py's reading of what git and GitHub cannot give: the dashboard-data branch and the evidence report. |
| `pipeline/sources/spec_drift_files.py` | The dashboard's file map: every tracked file as one dot, hung under the station of the workflow it serves. |
| `pipeline/sources/spec_drift_plan.py` | spec-drift.py's plan graph: what `plan.md` commits to, and which criteria say they serve each commitment. |

## The dashboard's data: counts

| File | What it does |
|---|---|
| `pipeline/counts/spec_drift_metrics.py` | spec-drift.py's measures: the clock, the chance bands, the names in code, boundaries and yardsticks. |
| `pipeline/counts/spec_drift_never_found.py` | spec-drift.py's estimate of the defects nobody found: each agent's catches at the rate in force when they were made (`never_found`). |
| `pipeline/counts/spec_drift_score.py` | spec-drift.py's quality score: one number out of 100 for the whole project, each Day and each ability. |
| `pipeline/counts/spec_drift_views.py` | spec-drift.py's newer views, by one name: it imports each from its own module below, which writes its own key of spec-drift.json. |
| `pipeline/counts/spec_drift_view_actogram.py` | Graph 10: the clock as an actogram, a lane per actor (`actogram`). |
| `pipeline/counts/spec_drift_view_budget.py` | Graph 8: the dollars as an energy budget (`budget`). |
| `pipeline/counts/spec_drift_view_cell.py` | The cell: each checking agent's challenge test, and the check each fix is drawn beside (`cell`). |
| `pipeline/counts/spec_drift_view_common.py` | Helpers more than one view uses: the replay's groups, a Day's state, rounding, plain words, times. |
| `pipeline/counts/spec_drift_view_criterion_states.py` | Each criterion's state, worked out once for every view and the page (`criteria_index[].state`). |
| `pipeline/counts/spec_drift_view_gel.py` | Graph 2: the yardsticks drawn as a gel (`gel`). |
| `pipeline/counts/spec_drift_view_gene.py` | The gene: each commitment of plan.md by the state of the criteria that serve it (`gene`). |
| `pipeline/counts/spec_drift_view_learning.py` | Does it learn? Read by the cell and graph 1's row of old problems back: repeats per Day and each fix's before and after (`learning`). |
| `pipeline/counts/spec_drift_view_merge_graph.py` | Graph 6: the merges against the spec, a stripe per criterion (`merge_graph`). |
| `pipeline/counts/spec_drift_view_needs_attention.py` | What needs attention: the header's panel, by one rule (`needs_attention`). |
| `pipeline/counts/spec_drift_view_one_day.py` | Graph 7's One Day ring: one Day step by step, each defect at the step it was caught (`one_day`). |
| `pipeline/counts/spec_drift_view_proofreading.py` | Graph 7: the checking as error correction, gate by gate (`proofreading`). |
| `pipeline/counts/spec_drift_view_protein.py` | Graphs 3 to 5: the abilities as proteins, each promise a cell on its chain (`protein`). |
| `pipeline/counts/spec_drift_view_reading.py` | Graph 1: the plan being read, merge by merge (`reading`). |
| `pipeline/counts/spec_drift_view_pr_times.py` | Under graph 10: every merged pull request step by step, with medians and red flags (`pr_times`). |
| `pipeline/counts/spec_drift_view_reflex.py` | Graph 11: the driver's steps, one row each in a table (`reflex`). |
| `pipeline/counts/spec_drift_view_rewrites.py` | Graph 6's rewrites frame: replaced promises joined to what replaced them (`rewrites`). |
| `pipeline/counts/spec_drift_view_rings.py` | Graph 9: the files as growth rings (`rings`). |
| `pipeline/counts/spec_drift_view_where_ring.py` | Where we are: the plan as one turn of the cell cycle, a checkpoint at each stop (`where_ring`). |

## The dashboard's data: build

| File | What it does |
|---|---|
| `spec-drift.py` | Measure how the spec and the code move against each other, merge by merge. |
| `pipeline/build/spec_drift_page.py` | spec-drift.py's page: the data the dashboard draws, and the one-file page it builds. |
| `demo-data.py` | Made-up data in the shape spec-drift.py writes for the dashboard, for a project called sample-shop. |
| `demo_pr_times.py` | The example data's pull request times, for `demo-data.py`. |
| `dashboard-reconcile.py` | Hold each new section of the dashboard to the graph it is drawn beside, one line per section. |

`pipeline/contract.json` is the data contract: for each key of spec-drift.json, what it holds, the function that
makes it, the modules of `counts/` and `build/` that read it, the functions of the page's script (`page/js/`) that
draw it, and where it shows on the page. `dashboard/tests/test_data_contract.py` reads the first four from the code,
so a key added, read or drawn without the contract saying so fails it. `phase-table.py` and
`dashboard-reconcile.py` read the file too, and are not in it.

## Counts from outside git

| File | What it does |
|---|---|
| `publish-counts.py` | Publishes this machine's count of the sessions without a pull request. |
