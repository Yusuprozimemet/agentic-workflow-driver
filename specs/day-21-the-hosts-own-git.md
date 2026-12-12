# Day 21 — The host's own git

**Phase:** 4 · **Depends on:** Day 20 · **Expected PRs:** 4 (the spec change, Track A, Track B, the close)

## Goal
With the sessions in the container, the host starts no program in the project's checkout: every
git command the driver runs on it, and the project's `scripts/spec-drift.py`, run in a container
of the session's image, and `gh` runs from the driver's own folder, so no hook and no key of the
checkout's `.git/config` runs a program on the host (N53; H20.1; `plan.md`, "What to build",
item 2, and "Course correction", 2026-12-12).

## Why
A session in the container can write the project's `.git`. Day 20 turned the checkout's hooks and
`core.fsmonitor` off for the host's git, and its spec then saw a `clean` filter named in
`.git/config` run on the host's `git status --porcelain` with both off (H20.1;
`specs/day-20-the-hosts-git-and-the-path-check.md`, "Assumed"). The host still runs git there at
every step, and two more programs that run git there:

- `gh`, started in the checkout (`driver/github.py:43-45`, `driver/issues.py:80-82`), runs
  `git remote -v` and `git config --get-regexp '^remote\..*\.gh-resolved$'` in it before every
  call; run from a folder that is not a checkout with `GH_REPO` set, it runs no git at all
  (Assumed, in Notes). Its `pr merge`, at level 2, is one of those calls (`driver/github.py:350`).
- the project's own `scripts/spec-drift.py`, run by the host's Python in the checkout
  (`driver/preflight.py:43-52`), runs git and `gh` there in turn, and is a file of the tree a
  session writes. The maintainer chose to close it on this Day (2026-12-12, asked at this spec's
  start), where `plan.md` had left it open.

The maintainer chose, at the same time, git run in a container of the session's image over a
second clone the host keeps: a program a planted key starts then runs where the session could run
it anyway, with the session's own mounts or fewer, and the code already takes the git command as
an argument in `driver/tree.py:11` and `driver/review.py:70`.

## In scope
- **`driver/boxgit.py`, new (Track A).** Where the driver's commands on the checkout run.
  - `held(docker, image, secrets)`: a context manager; while it is in force the driver is boxed.
    Outside it, everything below is as today: `prefix(project)` is `("git",)`, and nothing runs
    in a container.
  - `prefix(project)`: boxed, the tuple `(docker, "run", "--rm", "--env-file", secrets, "-e",
    "GIT_TERMINAL_PROMPT=0", "--mount", "type=bind,source=<real project>,target=/work", "-w",
    "/work", image, "git")`, `<real project>` being `os.path.realpath(project)`, as
    `box.command` resolves it (`driver/box.py:18-19`). One mount, the project: none of the
    driver's folders, its state or its hooks (C21.2).
  - `read(project, *args)`: the output of `[*prefix(project), *args]` run with `cwd=project`, or
    None when it cannot be started or exits non-zero, as `home.git` reads (`driver/home.py:34-42`).
- **Boxed, every git command on the checkout goes through `boxgit` (Track A).** The six reads of
  `read_facts` (`run-steps.py:40-47`, through `driver/preflight.py:36-40`); `github_line`'s read
  of the origin (`driver/preflight.py:86-99`, through the same `git`); `tree.to_main`'s fetch,
  switch and merge (`driver/tree.py:11-33`); `review.snapshot`'s reads (`driver/review.py:52-84`),
  for the reviewer (`driver/loop.py:184`, `:191`) and the phase-end audit (`driver/audit.py:148`,
  `:160`); a park's reads (`driver/issues.py:274-276`, `:306-308`, today through `home.git`); and
  `own_repository`'s read of the project's origin (`driver/once.py:416-423`, through
  `remote_url`, `:398-413`), whose read of the driver's own origin stays the host's. The
  `git=("git",)` defaults of `tree.to_main`, `review.snapshot` and `loop.wait_merge`
  (`driver/loop.py:334`) become `git=None`, read as `boxgit.prefix(project)`.
- **Where the driver is boxed (Track A).** `once.run` holds `boxgit.held` from the moment it has
  read a config with `container_image`, before `own_repository` (`driver/once.py:440-460`), until
  it returns; `on` runs through it (`driver/loop.py:507`). `run-steps.py --dry-run` and
  `run-steps.py preflight`, which read no config today (`run-steps.py:181-209`), read `--config`'s
  file: when it is there and names `container_image`, they hold `boxgit.held` with its keys and
  `--docker`; when it is missing, unreadable or names none, they run as today.
- **`spec-drift.py` in the box (Track B).** Boxed, `run_drift` (`driver/preflight.py:43-63`) runs
  `docker run --rm --env-file <secrets> --mount <project at /work> --mount
  type=bind,source=<the temporary folder>,target=/out -w /work <image> python
  scripts/spec-drift.py --out /out/spec-drift.json --cache /out/cache.json`, and reads the JSON
  from the temporary folder as it reads it today; its lines for a non-zero exit and for no JSON
  are today's. Not boxed, it runs as today (C21.4).
- **The container checks come first (Track B).** Boxed, `once.preflight`
  (`driver/once.py:375-391`) runs `box_line` and the image's CLI check before `kit_lines`, and
  when one fails it refuses with that line alone and runs no `spec-drift.py`. Today `kit_lines`
  runs first; boxed and with Docker down, it would add a line of its own to the one
  `BoxPreflightTest.test_docker_down` expects (`driver/tests/test_box_preflight.py:81-95`).
- **`gh` off the checkout (Track B).** Boxed, `github._gh` and `issues._write` start `gh` with
  `cwd` the driver's own folder (the `home` `once.run` is given) and `GH_REPO` in its
  environment, in place of `cwd=project`. `GH_REPO` is `boxgit.repo(url)` of the project's origin
  URL as `git ls-remote --get-url origin` prints it in the box, read once when `held` starts:
  the URL with a trailing `/` and then a trailing `.git` taken off, split at every `/` and `:`,
  its last two non-empty parts joined by `/` (C21.6). A URL with fewer than two parts, or none,
  gives None, and then no `gh` runs: `_gh` and `_write` return 127, as for a `gh` that cannot be
  started, with the reason "the project's origin names no repository" (C21.6). Not boxed, `gh`
  runs as today.
- **The shared fake `docker` runs what the box would run (Track A).** `driver/tests/fake_docker.py`
  answers a `run` that no `tail` it was given matches, and whose command after the image starts
  with `git` or `python`, by running that command itself: `git` as the host's `git`, `python` as
  `sys.executable`; in the `source` of the mount whose target is `/work`; each argument that
  starts with a mount's target taking that mount's source in its place; with its own
  environment less every `GIT_CONFIG_` key (a real container is given none of the host's),
  plus `DRIVER_IN_BOX=1` and each `-e` pair. It writes these runs to `box.jsonl`, not to
  `calls.jsonl`, so `docker_calls` (`fake_docker.py`, its last functions) and the frozen tests
  that read it see the calls they see today. The image is the first argument after `run` that
  is no option and no option's value (`--rm`, `-i` take none; `--env-file`, `-e`, `--mount`,
  `-w`, `--name` take one).
- **The tests.** New files: `driver/tests/test_box_git.py` (Track A) and
  `driver/tests/test_box_drift.py` (Track B). The planted checkout is `test_tree.behind()`'s
  (`driver/tests/test_tree.py:62-70`), with seven programs planted, each appending its name and
  then `box` when `DRIVER_IN_BOX` is set, `host` when not, to one file outside the project: the
  hooks `post-checkout`, `post-merge` and `reference-transaction`; `core.fsmonitor`; a `clean`
  filter, `filter.x.clean` in `.git/config` with `* filter=x` in `.git/info/attributes`, so the
  tree stays clean; a `textconv`, `diff.x.textconv` with `* diff=x`; and `core.sshCommand`. The
  last two run on no command the driver makes today, `git diff` and a fetch over ssh; they are
  planted so that a git command added later that runs one is seen.
- **The freeze moves.** C20.8 freezes four of the files this Day edits: `driver/issues.py`,
  `driver/preflight.py`, `driver/review.py` and `driver/tree.py`. C21.7 replaces it: everything
  it freezes but those four, since `7cf5924` as before. It is proved and ticked in this
  spec-change PR, so the freeze on the rest holds while the tracks run.

**What else this makes true (said here, not hidden).**
- Boxed, each git command on the checkout is one `docker run`: `read_facts` is six, a step reads
  them at least twice, and the merge wait once more after a merge (`driver/loop.py:387-390`).
  How long one takes on the maintainer's PC is a Track 0 count (Notes).
- Boxed, `--dry-run` and `preflight` need Docker running.
- Boxed, the container's git sees the checkout with the image's system settings
  (`core.autocrlf true`, `core.filemode false`, `safe.directory /work`,
  `driver/docker/Dockerfile`), the session's, where the host's git used the host's. A clean
  tree to the session is clean to the driver; that the two agree on bearing is a Track 0 check.
- The driver's reads of its own repository (`driver/home.py:10-13`), its live check
  (`driver/livecheck.py:47-49`) and Day 20's two settings are unchanged: they run on the host,
  on folders no session mounts.
- `GH_REPO` comes from the project's origin, which a session can rewrite, as `gh` read it from
  the same `.git/config` before; it names a repository no more firmly than today (Notes).

## Out of scope
- The driver without the container keys: a session then runs on the host and can start any
  program there, so its git stays the host's, as today. Level 2 already refuses to start without
  them (`driver/loop.py:528-530`).
- A second clone kept by the host, fetched from GitHub: the maintainer chose the box.
- Reading the repository's name from somewhere a session cannot write (a key of `driver.json`):
  not asked for; a hand-off if the close finds it wanted.
- Telegram: Days 22 and 23. N52's stop on driver runs ends with this Day's close (`plan.md`,
  "Levels").
- Batching a step's git commands into one container: a Track 0 count may ask for it later.

## Tracks

| Track | Owner | Work |
|---|---|---|
| 0 | main session | the live check on the maintainer's PC, Docker running: Notes, "Track 0" |
| A | implementer | `driver/boxgit.py`; the git of `run-steps.py`, `preflight.py`, `tree.py`, `review.py`, `issues.py`, `once.py`, `loop.py`; the fake `docker`; `driver/tests/test_box_git.py`: C21.1–C21.3 |
| B | implementer | `run_drift` in the box, the check order in `once.preflight`, `gh` off the checkout, `boxgit.repo`; `driver/tests/test_box_drift.py`: C21.4–C21.6, C21.8 |

Track 0 is not a pull request: it runs before Track A and its results go in Track A's pull
request and the close. C21.7 holds today's code and is proved and ticked in this spec-change PR,
its breaks recorded in `specs/breaks/day-21.json` with `break.py --record` (D15.33). Every `new`
criterion names its break, and its track records it with `break.py --record`. The new tests
compare through one `assertEqual` on a tuple of fixed values: a path in a value is replaced by
`<project>`, `<secrets>` or `<home>` before it compares, since it is one path on the machine that
records a break and another in CI's replay. Track B runs after Track A: it uses `boxgit` and the
fake `docker`.

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [ ] C21.1 **new** — Boxed, no git command of a step runs a program of the checkout on the
      host. The planted checkout (In scope, "The tests"), with the container keys in
      `driver.json` and the fake `docker`, as `BoxSessionTest.box` sets them up
      (`driver/tests/test_box_session.py:55-72`); the fake `claude` and `gh` of
      `TreeTest.test_brought_to_main` (`driver/tests/test_tree.py:110-116`).
      (a) `run-steps.py --once`: exit 0, stdout's last line is the pull request's `OPENED` line,
      the project is on `main` and its `main` is `origin/main`, no program wrote `host`, and
      `post-checkout`, `post-merge`, `clean` and `fsmonitor` each wrote `box`.
      (b) `run-steps.py --dry-run --project <a second such checkout> --config <that driver.json>`:
      stdout's last line is "park: the project is on day-05/close-the-day, not on main", exit 1,
      no program wrote `host`, and `clean` and `fsmonitor` wrote `box`.
      Red today: `python -m unittest driver.tests.test_box_git.BoxGitTest.test_planted_keys_run_in_the_box`
      fails, `AssertionError`: in (a) and (b) the names written are `clean host` (the host's
      `git status`), and none wrote `box`.
      Test: `BoxGitTest.test_planted_keys_run_in_the_box`.
      Its break, in Track A: `boxgit.prefix` returns `("git",)` when boxed → (a) and (b) as Red
      today.
      Plan: N53 "the host runs no git command against a `.git` a session can write, so no hook and no key of the checkout's `.git/config` runs a program on the host"

- [ ] C21.2 **new** — `boxgit.prefix` names the session's image and mounts the project alone.
      `boxgit.prefix(project)` with `held("docker", "img:1", <secrets>)` is
      `("docker", "run", "--rm", "--env-file", "<secrets>", "-e", "GIT_TERMINAL_PROMPT=0",
      "--mount", "type=bind,source=<project>,target=/work", "-w", "/work", "img:1", "git")`,
      and `("git",)` once `held` has returned, and when it raised.
      Red today: `python -m unittest driver.tests.test_box_git.BoxGitTest.test_prefix` errors,
      `ModuleNotFoundError: No module named 'driver.boxgit'`.
      Test: `BoxGitTest.test_prefix`.
      Its break, in Track A: `held` leaves the box set when it returns → the tuple after it
      differs.
      Plan: N53 "the host runs no git command against a `.git` a session can write"

- [ ] C21.3 **new** — Boxed, a park's issue and the reviewer's snapshot read the checkout in the
      box. On the planted checkout made dirty (one untracked file `x.txt`), boxed:
      `issues.park_body(project, "park: x", "s", None)` holds the branch, the head and
      `?? x.txt` as today's body does, and `review.snapshot(project)` reads the same `head`,
      `refs`, `stash_top` and `status` as `review.snapshot(project, ("git",))`; no program wrote
      `host`, and `clean` wrote `box`.
      Red today: `python -m unittest driver.tests.test_box_git.BoxGitTest.test_park_and_snapshot_in_the_box`
      errors, `ModuleNotFoundError: No module named 'driver.boxgit'`.
      Test: `BoxGitTest.test_park_and_snapshot_in_the_box`.
      Its break, in Track A: `issues.py`'s reads go back to `home.git` → `clean host` is
      written.
      Plan: N53 "no hook and no key of the checkout's `.git/config` runs a program on the host"

- [ ] C21.4 **new** — Boxed, the project's `spec-drift.py` runs in the box. The planted
      checkout's `scripts/spec-drift.py` also appends `spec-drift box` or `spec-drift host`.
      Boxed, `preflight.run_drift(project)` returns the drift it writes and no reason; the fake
      `docker`'s `box.jsonl` holds one run whose command after the image is `python
      scripts/spec-drift.py --out /out/spec-drift.json --cache /out/cache.json`, with the project
      mounted at `/work` and one more mount at `/out`; `spec-drift box` is written and no
      `host`. A `spec-drift.py` that exits 3 in the box gives "cannot read the project:
      scripts/spec-drift.py exited 3", and one that writes no JSON gives "cannot read the
      project: scripts/spec-drift.py wrote no JSON", today's lines.
      Red today: `python -m unittest driver.tests.test_box_drift.BoxDriftTest.test_spec_drift_in_the_box`
      fails, `AssertionError`: `spec-drift host` and `clean host` are written and `box.jsonl`
      holds no run.
      Test: `BoxDriftTest.test_spec_drift_in_the_box`.
      Its break, in Track B: `run_drift` runs the host's Python again when boxed → `spec-drift
      host` is written.
      Plan: N53 "no hook and no key of the checkout's `.git/config` runs a program on the host"

- [ ] C21.5 **new** — Boxed, `gh` runs from the driver's own folder with `GH_REPO`, never in the
      checkout. In C21.1 (a)'s run, with a fake `gh` that also records its `cwd` and `GH_REPO`:
      every `gh` call's `cwd` is `<home>`, each `GH_REPO` is the last two parts of the planted
      checkout's origin path, and the run's lines are C21.1 (a)'s.
      Red today: `python -m unittest driver.tests.test_box_drift.BoxDriftTest.test_gh_runs_from_home`
      fails, `AssertionError`: every call's `cwd` is `<project>` and no call has `GH_REPO`.
      Test: `BoxDriftTest.test_gh_runs_from_home`.
      Its break, in Track B: `_gh` keeps `cwd=project` when boxed → the `cwd`s are `<project>`.
      Plan: N53 "the host runs no git command against a `.git` a session can write"

- [ ] C21.6 **new** — `boxgit.repo` reads a repository's name from an origin URL, and no name
      runs no `gh`. `repo` gives `O/R` for `https://github.com/O/R.git`,
      `https://github.com/O/R/`, `git@github.com:O/R.git` and `ssh://git@github.com/O/R`;
      `x/remote` for `C:/tmp/x/remote.git`; None for `""`, `origin` and `R.git`. Boxed with an
      origin it gives None for, `github.pr_state(project, gh, 7)` returns a reason holding "the
      project's origin names no repository" and the fake `gh` records no call.
      Red today: `python -m unittest driver.tests.test_box_drift.BoxDriftTest.test_repo_from_origin`
      (at Track B's start, Track A merged) errors,
      `AttributeError: module 'driver.boxgit' has no attribute 'repo'`.
      Test: `BoxDriftTest.test_repo_from_origin`.
      Its break, in Track B: `repo` keeps a trailing `.git` → `O/R.git` in place of `O/R`.
      Plan: N53 "the host runs no git command against a `.git` a session can write"

- [ ] C21.7 **hold** — These files stay unchanged since `7cf5924`: `driver/__init__.py`,
      `driver/box.py`, `driver/decide.py`, `driver/home.py`, `driver/livecheck.py`,
      `driver/lock.py`, `driver/settings.py`, `driver/stream.py`, `driver/hooks`,
      `driver/docker`, `driver/tests/test_once.py`, `driver/tests/test_box_session.py`,
      `driver/tests/test_status.py`, `driver/tests/test_status_trial.py`,
      `driver/tests/test_trial_record.py`, `driver/tests/test_trial_ten.py`,
      `docs/trial/day-08.md`, `docs/trial/day-10.md` and `docs/trial/run.jsonl`.
      `tooling/test_token_usage.py` keeps the lines it has at `7cf5924`, all but its `HERE = `
      line, wherever it lives, `tooling/` or `tooling/tests/`. So do the thirty-nine files C20.8
      names in Verify's fourth line, and `driver/tests/test_level_2_merge.py` since `59eb96d`.
      Test: Verify's first, third and fourth lines, each a `git diff`, and its second line.
      Replaces: C20.8 — was: the same files, and `driver/issues.py`, `driver/preflight.py`, `driver/review.py` and `driver/tree.py`, unchanged since `7cf5924`.
      Its breaks, in this spec-change PR: in `driver/__init__.py`, find `decides its next step`
      and replace it with `decides its step` → the first diff prints the changed line; in
      `driver/tests/test_decide.py`, find `    unittest.main()`, its last line, and replace it
      with the same text, two spaces and `#` → the fourth line's diff prints the changed line.
      Plan: none — a freeze keeps other Days' criteria in force; it serves no commitment of its own

- [ ] C21.8 **new** — Boxed, the container's checks come before `spec-drift.py`. On the planted
      checkout of C21.4, with the container keys and a fake `docker` whose `version` fails as
      `BoxPreflightTest.test_docker_down`'s does, `--once` gives `(stderr's lines, exit code,
      spec-drift's lines written, python runs in box.jsonl)` =
      `(["cannot start: Docker does not run: Cannot connect to the Docker daemon"], 2, "", 0)`:
      `spec-drift.py` is not run at all.
      Red today (at Track B's start, Track A merged): `python -m unittest driver.tests.test_box_drift.BoxDriftTest.test_box_checked_first`
      fails, `AssertionError`: spec-drift's lines are `spec-drift host`, since `kit_lines` runs
      first and `run_drift` is the host's.
      Test: `BoxDriftTest.test_box_checked_first`.
      Its break, in Track B: `once.preflight` runs `kit_lines` first again, `run_drift` boxed →
      spec-drift's lines are `spec-drift box` and `box.jsonl` holds one `python` run.
      Plan: N53 "the host runs no git command against a `.git` a session can write"

## Verify
```bash
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/__init__.py driver/box.py driver/decide.py driver/home.py driver/livecheck.py driver/lock.py driver/settings.py driver/stream.py driver/hooks driver/docker driver/tests/test_once.py driver/tests/test_box_session.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_trial_record.py driver/tests/test_trial_ten.py docs/trial/day-08.md docs/trial/day-10.md docs/trial/run.jsonl
python -c "import subprocess,sys,os; p=[f for f in ('tooling/test_token_usage.py','tooling/tests/test_token_usage.py') if os.path.exists(f)]; k=lambda s:[l.rstrip('\r') for l in s.splitlines() if not l.startswith('HERE = ')]; old=subprocess.check_output(['git','show','7cf5924:tooling/test_token_usage.py'],text=True,encoding='utf-8'); sys.exit(0 if len(p)==1 and k(old)==k(open(p[0],encoding='utf-8').read()) else 1)"
git -c core.safecrlf=false diff --exit-code 59eb96d -- driver/tests/test_level_2_merge.py
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/tests/test_once_outcome.py driver/tests/test_once_run.py driver/tests/test_runlog.py driver/tests/test_runlog_end.py driver/tests/test_once_halt.py driver/tests/test_halt_race.py driver/tests/test_once_stop.py driver/tests/test_session_bound.py driver/tests/test_box_command.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_level_2_sentence.py driver/tests/test_on.py driver/tests/test_contract.py driver/tests/test_decide.py driver/tests/test_dry_run.py driver/tests/test_tree.py driver/tests/test_config.py driver/tests/test_halt.py driver/tests/test_halt_report.py driver/tests/test_home.py driver/tests/test_hooks.py driver/tests/test_off.py driver/tests/test_once_park_issues.py driver/tests/test_once_parks.py driver/tests/test_preflight.py driver/tests/test_recovery_table.py driver/tests/test_lock_takeover.py driver/decide.py driver/home.py driver/tests/test_failures.py driver/tests/test_runlog_fix.py driver/tests/test_wait.py driver/tests/test_kit_copy.py driver/tests/test_lock.py driver/tests/test_live_cli.py driver/tests/test_live_once.py driver/tests/test_usage_limit.py driver/tests/test_issues.py
python -m unittest driver.tests.test_box_git driver.tests.test_box_drift driver.tests.test_host_git driver.tests.test_box_preflight driver.tests.test_box_session driver.tests.test_tree driver.tests.test_dry_run
```

## Notes
- The design is the main session's where the maintainer's two choices left it open: one module
  holds where the driver runs git, set once per run as Day 20's `hostgit` is, so a git call
  added later is boxed without being told; the repository's name for `gh` comes from the same
  origin `gh` read before, in the box; the fake `docker` runs the boxed commands for real, so
  the frozen container tests read real facts and their `docker_calls` do not change.
- **Track 0** — before Track A, on the maintainer's PC with Docker running (it was not running
  when this spec was written: `docker version` → "failed to connect to the docker API"), the
  main session runs, on bearing's checkout, clean and on `main`: each of `read_facts`'s six git
  commands through `boxgit.prefix`'s tuple, written out by hand, against the host's `git`, the
  outputs to agree; `python scripts/spec-drift.py --out /out/spec-drift.json` in the image with
  the secrets file, its parsed JSON to equal the host's but for its time fields; and the time of
  ten boxed `git status --porcelain` runs. The results go in Track A's pull request as Assumed
  lines; a disagreement stops the Day for the maintainer.
- **Assumed** — `gh` started in a checkout runs git there, and with `GH_REPO` from a folder that
  is no checkout it runs none: `GIT_TRACE=<file> gh pr view 364 --json number` in this
  repository → `git remote -v` and `git config --get-regexp '^remote\..*\.gh-resolved$'`; the
  same from an empty folder with `GH_REPO=Yusuprozimemet/agentic-workflow-driver` → no trace
  line (gh 2.93.0, git 2.54.0.windows.1, 2026-12-12).
- **Assumed** — `gh` reads `GH_REPO` for `api`'s `{owner}/{repo}` and for `pr`: from an empty
  folder, `GH_REPO=Yusuprozimemet/bearing gh api 'repos/{owner}/{repo}' --jq .full_name` →
  `Yusuprozimemet/bearing`; `GH_REPO=Yusuprozimemet/bearing gh pr list --limit 1 --json number`
  → `[]` (gh 2.93.0, 2026-12-12).
- **Assumed** — the session's image has `git`, `gh` and `python`, `safe.directory /work` and
  `gh` as git's credential helper: `driver/docker/Dockerfile` (read, not run; Track 0 runs it).
  Whether the kit's `spec-drift.py` needs a package the image lacks is not known: Track 0.
- **Assumed** — `docker run` passes the container no variable of the host's environment but
  those `--env-file` and `-e` name: not run here (Docker down); Track 0.
- `GH_REPO` from the origin: a session that rewrites the checkout's `origin` points the driver's
  `gh` at another repository, as it pointed `gh`'s own reading of `.git/config` before this Day.
  Not made worse, not closed: Out of scope.
- `plan.md`, "What to build", item 2, still says "The hooks and `spec-drift.py` run from the tree
  the sessions edit". With the container keys that is true of the tree, not of the host, after
  Track B; the sentence is the maintainer's to change at the next plan change.
