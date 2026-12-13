# Day 21 — The host's own git

**Phase:** 4 · **Depends on:** Day 20 · **Expected PRs:** 6 (the spec change, a second for Track 0's results, Track A1, Track A2, Track B, the close)

## Goal
With the sessions in the container, the host starts no program the project's checkout can name: every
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
  (Assumed, in Notes), but for `pr merge`, at level 2 (`driver/github.py:350`), which runs
  `git rev-parse --verify refs/heads/<head>` in its folder, a read that runs no hook and no
  program a key names (Track 0, item 5).
- the project's own `scripts/spec-drift.py`, run by the host's Python in the checkout
  (`driver/preflight.py:43-52`), runs git and `gh` there in turn, and is a file of the tree a
  session writes. The maintainer chose to close it on this Day (2026-12-12, asked at this spec's
  start), where `plan.md` had left it open.

The maintainer chose, at the same time, git run in a container of the session's image over a
second clone the host keeps: a program a planted key starts then runs where the session could run
it anyway, with the session's own mounts or fewer, and the code already takes the git command as
an argument in `driver/tree.py:11` and `driver/review.py:70`.

## In scope
- **`driver/boxgit.py`, new (Track A1).** Where the driver's commands on the checkout run.
  - `held(docker, image, secrets, project, home)`: a context manager; while it is in force the
    driver is boxed. It starts no program itself. `home` is the driver's own folder, where `gh`
    runs (Track B). Outside it, everything below is as today: `prefix(project)` is `("git",)`,
    and nothing runs in a container.
  - `prefix(project)`: boxed, the tuple `(docker, "run", "--rm", "--env-file", secrets, "-e",
    "GIT_TERMINAL_PROMPT=0", "--mount", "type=bind,source=<real project>,target=/work", "-w",
    "/work", image, "git")`, `<real project>` being `os.path.realpath(project)`, as
    `box.command` resolves it (`driver/box.py:26`). One mount, the project: none of the
    driver's folders, its state or its hooks (C21.2).
  - `read(project, *args)`: the output of `[*prefix(project), *args]` run with `cwd=project`, or
    None when it cannot be started or exits non-zero, as `home.git` reads (`driver/home.py:34-42`).
- **Boxed, every git command on the checkout goes through `boxgit` (Track A2).** The six reads of
  `read_facts` (`run-steps.py:40-47`, through `driver/preflight.py:36-40`); `github_line`'s read
  of the origin (`driver/preflight.py:86-99`) and `remote_line`'s two reads
  (`driver/preflight.py:101-110`), through the same `git`; `tree.to_main`'s fetch, switch and
  merge (`driver/tree.py:11-33`); `review.snapshot`'s reads (`driver/review.py:52-84`), for the
  reviewer (`driver/loop.py:184`, `:191`) and the phase-end audit (`driver/audit.py:148`,
  `:160`); a park's reads (`driver/issues.py:274-276`) and a halt's report's (`:306-308`), both
  today through `home.git`; and `own_repository`'s read of the project's origin
  (`driver/once.py:416-423`, through `remote_url`, `:398-413`), whose read of the driver's own
  origin stays the host's. The `git=("git",)` defaults of `tree.to_main`, `review.snapshot` and
  `loop.wait_merge` (`driver/loop.py:334`) become `git=None`, read as `boxgit.prefix(project)`.
  Boxed, `preflight.git` answers a `docker` that cannot be started as an exit 127 with no
  output, as `_gh` answers a `gh` that cannot be, where today it raises.
- **Where the driver is boxed (Track A2).** `once.run` holds `boxgit.held` from the moment it has
  read a config with `container_image`, before `own_repository` (`driver/once.py:440-460`), until
  it returns; `on` runs through it (`driver/loop.py:507`). `--dry-run`, `preflight`, `status`
  and `off` read the config today only when `--project` is not given (`run-steps.py:160-166`);
  they hold `boxgit.held`, with the config's keys, `--docker` and the driver's folder as `home`,
  when the config they read names `container_image`, and also when `--config` is given on the
  command line beside `--project`, its file then read for the two container keys alone
  (missing, unreadable or naming none: as today). With `--project` and no `--config` given they
  run as today, whatever the default `driver.json` holds: on the maintainer's PC that file is
  untracked and names `container_image`, and the frozen tests that run these commands with
  `--project` (`test_dry_run`, `test_preflight`, `test_config.py:57`, `:67`,
  `test_encoding.py:53`, `:66`, `:82`) must not be boxed by it. `halt` reads no config
  (`run-steps.py:142-145`): boxed, `once.open_record` (`driver/once.py:655-675`) writes the
  config's `container_image` and `container_secrets` into `run.json` beside today's keys, and
  the halt's report (`driver/switches.py:133-154`) holds `boxgit.held` with them, its `--docker`
  and the driver's folder around `issues.report` and `issues.close`; a `run.json` without them
  is reported as today (C21.9).
- **The container checks come first (Track A2).** Boxed, `once.preflight`
  (`driver/once.py:375-391`) runs `box_line` and the image's CLI check before `kit_lines`, and
  when one fails it refuses with that line alone and runs no `spec-drift.py`. Boxed,
  `--dry-run` and `preflight` run `box_line` first too, and when it fails print its line alone
  and exit 2: a boxed dry run with Docker down prints "cannot start: Docker does not run:
  <docker's last error line>". Today `kit_lines` runs first; boxed, its `remote_line` would run
  the `docker` that `box_line` has not yet checked, and `BoxPreflightTest.test_docker_down` and
  `test_docker_not_found` (`driver/tests/test_box_preflight.py:81-110`) expect `box_line`'s line
  alone and, for a `--docker` that names no program, no call at all (C21.8).
- **`spec-drift.py` in the box (Track B).** Boxed, `run_drift` (`driver/preflight.py:43-63`) runs
  `docker run --rm --env-file <secrets> --mount <project at /work> --mount
  type=bind,source=<the temporary folder>,target=/out -w /work <image> python
  scripts/spec-drift.py --out /out/spec-drift.json --cache /out/cache.json`, the temporary
  folder given by its `os.path.realpath` (an 8.3 short name on Windows otherwise), and reads the
  JSON from the temporary folder as it reads it today; its lines for a non-zero exit and for no
  JSON are today's. Not boxed, it runs as today (C21.4).
- **`numpy` in the session's image (Track B).** The kit's `scripts/spec-drift.py` imports
  `numpy` (bearing's `scripts/spec-drift.py:53`), and the image has none: in Track 0 the boxed
  run exited 1 in about a second, `ModuleNotFoundError: No module named 'numpy'`, and wrote no
  file. `driver/docker/Dockerfile` installs it into `/opt/venv` with `RUN pip install
  --no-cache-dir numpy` after `USER node`, its last line today, so the venv stays `node`'s and a
  session's own `pip install` can still replace it, as on Track 0's scratch image (built `FROM`
  the session's image, whose user is `node`). `docs/container.md` says, in one sentence, that
  the image holds it for the kit's `spec-drift.py`: a sentence with no `-v `, no `--volume`, no
  `source=`, no link, and neither of the two finds `specs/breaks/day-10.json` makes in the page,
  so C10.5's and C10.6's tests (`test_dockerfile_and_doc`, `test_doc_mounts_the_six`) stay green
  and unedited. The version is not pinned, as Claude Code's is the only pin the
  image has. The maintainer rebuilds the image under the same tag before the close (C21.10;
  Notes, "Track 0").
- **`gh` off the checkout (Track B).** Boxed, `github._gh` and `issues._write` start `gh` with
  `cwd` the `home` `held` was given and `GH_REPO` in its environment, in place of
  `cwd=project`: for a step, a dry run, `status`, `off` and a halt's report alike. `GH_REPO` is
  `boxgit.repo(url)` of the project's origin URL as `git ls-remote --get-url origin` prints it
  in the box, read at the first `gh` call while `held` is in force and kept until it returns: the
  URL with a trailing `/` and then a trailing `.git` taken off, split at every `/`, `\` and `:`,
  its last two non-empty parts joined by `/` (C21.6). A URL with fewer than two parts, or none,
  gives None, and then no `gh` runs: `_gh` and `_write` return 127, as for a `gh` that cannot be
  started, and their callers report it as they report that (`gh pr view exited 127`,
  `driver/github.py:203-204`): `_gh` returns a code and the parsed output, no reason (C21.6).
  Not boxed, `gh` runs as today.
- **The shared fake `docker` runs what the box would run (Track A1).** `driver/tests/fake_docker.py`
  answers a `run` that no `tail` it was given matches, and whose command after the image is
  `git ...` or `python scripts/spec-drift.py ...`, by running that command itself: `git` as the
  host's `git`, `python` as `sys.executable`; any other command (the probe, `box.PROBE`, a
  session) is answered by its tails as today; in the `source` of the mount whose target is `/work`; each argument that
  starts with a mount's target taking that mount's source in its place; with its own
  environment less every `GIT_CONFIG_` key (a real container is given none of the host's),
  plus `DRIVER_IN_BOX=1` and each `-e` pair. It writes these runs to `box.jsonl`, not to
  `calls.jsonl`, so `docker_calls` (`fake_docker.py`, its last functions) and the frozen tests
  that read it see the calls they see today. The image is the first argument after `run` that
  is no option and no option's value (`--rm`, `-i` take none; `--env-file`, `-e`, `--mount`,
  `-w`, `--name` take one). On Windows the fake starts through a `docker.cmd`, which drops `^`
  and cuts an argument at `&`, `|`, `<` or `>`: no boxed command holds one today (`read_facts`,
  `driver/tree.py`, `driver/review.py`, `driver/issues.py`), and a later one that does is not
  run as given by the fake.
- **The tests.** New files: `driver/tests/test_box_git.py` (Tracks A1 and A2) and
  `driver/tests/test_box_drift.py` (Track B). A test that runs `run-steps.py` runs it in-process,
  as `BoxPreflightTest.run_steps` does (`driver/tests/test_box_preflight.py:52-63`), with
  `uuid.uuid4` patched so that the fake `docker` answers the session's run by its tail
  `["--session-id", U]` (`driver/tests/test_box_session.py:136-137`). The planted checkout is
  `test_tree.behind()`'s (`driver/tests/test_tree.py:62-70`), its origin
  `<the case's temporary folder>/remote.git` (`driver/tests/test_dry_run.py:63`, `:78`); its
  `scripts/spec-drift.py` runs no git and writes no line of its own, but in C21.4 and C21.8,
  where it also appends `spec-drift box` or `spec-drift host`. Git runs a `clean` filter only on
  a file whose stat no longer matches the index or that is racily clean: without help the
  filter ran on 1 boxed run in 20, 3 host runs in 20 and 1 dry run in 5 (spec-auditor,
  2026-12-12). So before each run of the driver and each direct call, the test writes one
  tracked file back with its own bytes and sets its mtime (`os.utime`) one second later than
  `.git/index`'s. The checkout has seven programs planted, each appending its name and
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
  How long one takes on the maintainer's PC is a Track 0 count: about 1.4 s (Notes), so a
  boxed `read_facts` is about 8 s. Boxed, `spec-drift.py` on bearing took 309 s where the host
  took 62 s (Track 0, item 2), once per step's preflight.
- Boxed, `--dry-run`, `preflight`, `status` and `off` need Docker running. With Docker down, a
  halt's report reads no branch, commit or path (`detached HEAD`, `none`, as for a git that
  fails today) and still closes the run's issue.
- `own_repository` compares the project's origin, read in the box, with the driver's, read on
  the host: a host `url.<base>.insteadOf` would rewrite only the second, and two clones of one
  repository would then read as two. Track 0 checks the PC has none (Notes).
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
  them (`driver/loop.py:528-530`). N53 names no such exception: this is a departure from its
  wording, accepted by the maintainer (2026-12-12) and recorded in Notes and the pull request;
  the plan's sentence gets "with the sessions in the container" at the next plan change.
- `spec-drift.py` in the box on Linux: there the temporary folder is `0700` and the image's
  user may not write it; the driver runs boxed on the maintainer's PC, Windows, where Track 0
  checks the write (Notes). CI runs the fake `docker` only.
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
| A1 | implementer | `driver/boxgit.py` (`held`, `prefix`, `read`); the fake `docker`; `driver/tests/test_box_git.py`: C21.2 |
| A2 | implementer | the git of `run-steps.py`, `preflight.py`, `tree.py`, `review.py`, `issues.py`, `once.py`, `loop.py`, `switches.py`; where the driver is boxed; the check order; `driver/tests/test_box_git.py`: C21.1, C21.3, C21.8–C21.9 |
| B | implementer | `run_drift` in the box, `gh` off the checkout, `boxgit.repo`, `numpy` in the image; `driver/tests/test_box_drift.py`: C21.4–C21.6; `driver/tests/test_image_files.py`: C21.10 |

Track 0 is not a pull request: it runs before Track A1 and its results go in Track A1's pull
request and the close. Track A is split in two to keep each pull request under 400 changed
lines; A2 runs after A1 merged, B after A2. C21.7 holds today's code and is proved and ticked in this spec-change PR,
its breaks recorded in `specs/breaks/day-21.json` with `break.py --record` (D15.33). Every `new`
criterion names its break, and its track records it with `break.py --record`. The new tests
compare through one `assertEqual` on a tuple of fixed values: a path in a value is replaced by
`<project>`, `<secrets>` or `<home>` before it compares, since it is one path on the machine that
records a break and another in CI's replay.

## Acceptance criteria
Tick each box in the closing PR once its evidence is in it; under a box left unticked, write
`Not proven: <why>` (`specs/README.md`, "Evidence at the close").

- [x] C21.1 **new** — Boxed, no git command of a step runs a program of the checkout on the
      host. The planted checkout (In scope, "The tests"), with the container keys in
      `driver.json` and the fake `docker`, as `BoxSessionTest.box` sets them up
      (`driver/tests/test_box_session.py:55-72`), the session's run answered by its tail; the
      fake `claude` and `gh` of `TreeTest.test_brought_to_main`
      (`driver/tests/test_tree.py:110-116`); run in-process (In scope, "The tests").
      (a) `run-steps.py --once`: exit 0, stdout's last line is the pull request's `OPENED` line,
      the project is on `main` and its `main` is `origin/main`, no program wrote `host`, and
      `post-checkout`, `post-merge`, `clean` and `fsmonitor` each wrote `box`.
      (b) `run-steps.py --dry-run --project <a second such checkout> --config <that driver.json>
      --docker <the fake>`: stdout's last line is "park: the project is on day-05/close-the-day,
      not on main", exit 1, no program wrote `host`, and `clean` and `fsmonitor` wrote `box`.
      Red today (at Track A2's start, A1 merged): `python -m unittest driver.tests.test_box_git.BoxGitTest.test_planted_keys_run_in_the_box`
      fails, `AssertionError`: in (a) and (b) the names written are `clean host` (the host's
      `git status`), and none wrote `box`.
      Test: `BoxGitTest.test_planted_keys_run_in_the_box`.
      Its break, in Track A2: `boxgit.prefix` returns `("git",)` when boxed → (a) and (b) as Red
      today.
      Plan: N53 "the host runs no git command against a `.git` a session can write, so no hook and no key of the checkout's `.git/config` runs a program on the host"
      Evidence: `BoxGitTest.test_planted_keys_run_in_the_box` passes on `main` at `9781188` (#369); seen red at Track A2's start with the spec's reason.
      broken: boxgit.prefix returns ("git",) when boxed (C21.1) → AssertionError: Tuples differ: (0, True, True, ['clean host'], 0, 1, True, ['clean host'], 0) != (0, True, True, [], 4, 1, True, [], 2)

- [x] C21.2 **new** — `boxgit.prefix` names the session's image and mounts the project alone.
      `boxgit.prefix(project)` inside `held(<the fake docker>, "img:1", <secrets>, <project>,
      <home>)` is `("<docker>", "run", "--rm", "--env-file", "<secrets>", "-e",
      "GIT_TERMINAL_PROMPT=0", "--mount", "type=bind,source=<project>,target=/work", "-w",
      "/work", "img:1", "git")`, and `("git",)` once `held` has returned, and when it raised;
      `held` itself starts no program (the fake `docker` records no call and no run).
      Red today: `python -m unittest driver.tests.test_box_git.BoxGitTest.test_prefix` errors,
      `ModuleNotFoundError: No module named 'driver.boxgit'`. Each test of the file imports
      `driver.boxgit` inside itself, with `importlib.import_module("driver.boxgit")` (a
      `from driver import boxgit` raises `ImportError`, D20.13), so that on the base the module
      loads and the test is red, which `track-red.py` counts, not a module that did not load.
      Test: `BoxGitTest.test_prefix`.
      Its break, in Track A1: `held` leaves the box set when it returns → the tuple after it
      differs.
      Plan: N53 "the host runs no git command against a `.git` a session can write"
      Evidence: `BoxGitTest.test_prefix` passes on `main` at `9781188` (#368); seen red at Track A1's start with the spec's reason.
      broken: held leaves the box set when it returns (C21.2) → AssertionError: Tuples differ: (True, False, False, 0, 0) != (True, True, True, 0, 0)

- [x] C21.3 **new** — Boxed, a park's issue and the reviewer's snapshot read the checkout in the
      box. On the planted checkout made dirty (one untracked file `x.txt`), boxed:
      `issues.park_body(project, "park: x", "s", None)` holds the branch, the head and
      `?? x.txt` as today's body does, and `review.snapshot(project)` reads the same `head`,
      `refs`, `stash_top` and `status` as `review.snapshot(project, ("git",))` read on the same
      checkout, made dirty, before the seven programs were planted (taken after, it would run
      them on the host); no program wrote `host`, and `clean` wrote `box`.
      Red today (at Track A2's start, A1 merged): `python -m unittest driver.tests.test_box_git.BoxGitTest.test_park_and_snapshot_in_the_box`
      fails, `AssertionError`: `clean host` and `fsmonitor host` are written (the host's git,
      with no `hostgit` in force in the test's process) and none wrote `box`.
      Test: `BoxGitTest.test_park_and_snapshot_in_the_box`.
      Its break, in Track A2: `issues.py`'s reads go back to `home.git` → `clean host` is
      written.
      Plan: N53 "no hook and no key of the checkout's `.git/config` runs a program on the host"
      Evidence: `BoxGitTest.test_park_and_snapshot_in_the_box` passes on `main` at `9781188` (#369); seen red at Track A2's start with the spec's reason.
      broken: a park's reads back on the host's git (C21.3) → AssertionError: Tuples differ: (True, True, True, True, ['clean host', 'fsmonitor host'], True) != (True, True, True, True, [], True)

- [x] C21.4 **new** — Boxed, the project's `spec-drift.py` runs in the box. The planted
      checkout's `scripts/spec-drift.py` also appends `spec-drift box` or `spec-drift host`.
      Boxed, `preflight.run_drift(project)` returns the drift it writes and no reason; the fake
      `docker`'s `box.jsonl` holds one `python` run, whose command after the image is `python
      scripts/spec-drift.py --out /out/spec-drift.json --cache /out/cache.json`, with the project
      mounted at `/work` and one more mount at `/out`; `spec-drift box` is written and no
      `host`. A `spec-drift.py` that exits 3 in the box gives "cannot read the project:
      scripts/spec-drift.py exited 3", and one that writes no JSON gives "cannot read the
      project: scripts/spec-drift.py wrote no JSON", today's lines.
      Red today (at Track B's start, Track A2 merged): `python -m unittest driver.tests.test_box_drift.BoxDriftTest.test_spec_drift_in_the_box`
      fails, `AssertionError`: `spec-drift host` is written and `box.jsonl` holds no `python`
      run.
      Test: `BoxDriftTest.test_spec_drift_in_the_box`.
      Its break, in Track B: `run_drift` runs the host's Python again when boxed → `spec-drift
      host` is written.
      Plan: N53 "no hook and no key of the checkout's `.git/config` runs a program on the host"
      Evidence: `BoxDriftTest.test_spec_drift_in_the_box` passes on `main` at `9781188` (#370); seen red at Track B's start with the spec's reason.
      broken: run_drift runs the host's Python again when boxed (C21.4) → AssertionError: Tuples differ: (None, True, 0, False, [], False, ['spec-drift host'], True, True) != (None, True, 1, True, ['/work', '/out'], True, ['spec-drift box'], True, True)

- [x] C21.5 **new** — Boxed, `gh` runs from the driver's own folder with `GH_REPO`, never in the
      checkout. With a fake `gh` that also records its `cwd` and `GH_REPO`, in C21.1 (a)'s run,
      in `run-steps.py status --config <its driver.json>` and `off --config <its driver.json>`
      on the same checkout, and in C21.9's halt: every `gh` call's `cwd` is `<home>`, each
      `GH_REPO` is `<root>/remote`, `<root>` standing for the name of the case's temporary
      folder, the origin's parent (In scope, "The tests"), and the run's lines are C21.1 (a)'s.
      Red today (at Track B's start, Track A2 merged): `python -m unittest driver.tests.test_box_drift.BoxDriftTest.test_gh_runs_from_home`
      fails, `AssertionError`: every call's `cwd` is `<project>` and no call has `GH_REPO`.
      Test: `BoxDriftTest.test_gh_runs_from_home`.
      Its break, in Track B: `_gh` keeps `cwd=project` when boxed → the `cwd`s are `<project>`.
      Plan: N53 "the host runs no git command against a `.git` a session can write"
      Evidence: `BoxDriftTest.test_gh_runs_from_home` passes on `main` at `9781188` (#370); seen red at Track B's start with the spec's reason.
      broken: _gh keeps cwd=project when boxed (C21.5) → AssertionError: Tuples differ: (0, True, True, ['<home>', '<project>'], ['<root>/remote']) != (0, True, True, ['<home>'], ['<root>/remote'])

- [x] C21.6 **new** — `boxgit.repo` reads a repository's name from an origin URL, and no name
      runs no `gh`. `repo` gives `O/R` for `https://github.com/O/R.git`,
      `https://github.com/O/R/`, `git@github.com:O/R.git` and `ssh://git@github.com/O/R`;
      `x/remote` for `C:/tmp/x/remote.git` and for `C:\tmp\x\remote.git`; None for `""`,
      `origin` and `R.git`. Boxed with an origin it gives None for,
      `github.pr_state(project, gh, 7)` returns the reason "gh pr view exited 127" and the fake
      `gh` records no call.
      Red today: `python -m unittest driver.tests.test_box_drift.BoxDriftTest.test_repo_from_origin`
      (at Track B's start, Track A2 merged) errors,
      `AttributeError: module 'driver.boxgit' has no attribute 'repo'`.
      Test: `BoxDriftTest.test_repo_from_origin`.
      Its break, in Track B: `repo` keeps a trailing `.git` → `O/R.git` in place of `O/R`.
      Plan: N53 "the host runs no git command against a `.git` a session can write"
      Evidence: `BoxDriftTest.test_repo_from_origin` passes on `main` at `9781188` (#370); seen red at Track B's start with the spec's reason.
      broken: repo keeps a trailing .git (C21.6) → AssertionError: Tuples differ: (['0:O/R.git', '2:O/R.git', '4:x/remote.git', '5:x/remote.git'], True, False) != ([], True, False)

- [x] C21.7 **hold** — These files stay unchanged since `7cf5924`: `driver/__init__.py`,
      `driver/box.py`, `driver/decide.py`, `driver/home.py`, `driver/livecheck.py`,
      `driver/lock.py`, `driver/settings.py`, `driver/stream.py`, `driver/hooks`,
      `driver/tests/test_once.py`, `driver/tests/test_box_session.py`,
      `driver/tests/test_status.py`, `driver/tests/test_status_trial.py`,
      `driver/tests/test_trial_record.py`, `driver/tests/test_trial_ten.py`,
      `docs/trial/day-08.md`, `docs/trial/day-10.md` and `docs/trial/run.jsonl`.
      `tooling/test_token_usage.py` keeps the lines it has at `7cf5924`, all but its `HERE = `
      line, wherever it lives, `tooling/` or `tooling/tests/`. So do the thirty-nine files C20.8
      names in Verify's fourth line, and `driver/tests/test_level_2_merge.py` since `59eb96d`.
      Test: Verify's first, third and fourth lines, each a `git diff`, and its second line.
      Replaces: C20.8 — was: the same files, and `driver/docker`, `driver/issues.py`, `driver/preflight.py`, `driver/review.py` and `driver/tree.py`, unchanged since `7cf5924`.
      `driver/docker` left the list in the second spec-change PR, after Track 0: Track B adds
      `numpy` to its one file, the Dockerfile (C21.10).
      Its breaks, in the first spec-change PR (the first re-recorded in the second, for the
      narrowed list): in `driver/__init__.py`, find `decides its next step`
      and replace it with `decides its step` → the first diff prints the changed line; in
      `driver/tests/test_decide.py`, find `    unittest.main()`, its last line, and replace it
      with the same text, two spaces and `#` → the fourth line's diff prints the changed line.
      Plan: none — a freeze keeps other Days' criteria in force; it serves no commitment of its own
      Evidence: Verify's first, third and fourth lines, each a `git -c core.safecrlf=false diff --exit-code`, print nothing, and its second line exits 0, on `main` at `1d75c7a` (proved in this spec-change PR).
      broken: a driver file outside the edited ones (C21.7) → +"""The driver: reads a project's state and decides its step (plan.md)."""
      broken: a byte added to driver/tests/test_decide.py (C21.7) → +    unittest.main()  #

- [x] C21.8 **new** — Boxed, the container's checks come before `spec-drift.py`. On the planted
      checkout, its `spec-drift.py` as C21.4's, with the container keys and a fake `docker` whose
      `version` fails as `BoxPreflightTest.test_docker_down`'s does, `--once` gives
      `(stderr's lines, exit code, spec-drift's lines written, python runs in box.jsonl)` =
      `(["cannot start: Docker does not run: Cannot connect to the Docker daemon"], 2, "", 0)`:
      `spec-drift.py` is not run at all. `--dry-run --config <its driver.json> --docker <the
      fake>` on a fresh such checkout gives the same tuple.
      Red today (at Track A2's start, A1 merged): `python -m unittest driver.tests.test_box_git.BoxGitTest.test_box_checked_first`
      fails, `AssertionError`: spec-drift's lines are `spec-drift host`, since `kit_lines` runs
      first.
      Test: `BoxGitTest.test_box_checked_first`.
      Its break, in Track A2: `once.preflight` runs `kit_lines` first again → spec-drift's lines
      are `spec-drift host`. After Track B boxes `run_drift`, the same break makes the fake
      `docker` run `spec-drift.py` (its `version` fails, its `run` still runs): the report reads
      `spec-drift box` and one `python` run, so Track B re-records this break with
      `break.py --record`, and the close replays that record.
      Untested, said here: `preflight.git`'s exit 127 for a `docker` that cannot start, which
      `box_line` now refuses before any read reaches it, and a halt's report with Docker down
      (What else).
      Plan: none — the order keeps, boxed, C10.8's one line for a Docker that does not run; it serves no commitment of its own
      Evidence: `BoxGitTest.test_box_checked_first` passes on `main` at `9781188` (#369); seen red at Track A2's start with the spec's reason. Its break was re-recorded in #370, after `run_drift` was boxed: the report reads `spec-drift box` and one `python` run, as the criterion says.
      broken: once.preflight runs kit_lines first again (C21.8) → AssertionError: Tuples differ: ((True, 2, 'spec-drift box', 1), (True, 2, '', 0)) != ((True, 2, '', 0), (True, 2, '', 0))

- [x] C21.9 **new** — Boxed, a halt's report reads the checkout in the box. The planted checkout,
      a stand-in driver holding the lock as `HaltReportTest.halt` sets it up
      (`driver/tests/test_halt_report.py:67-100`), its `run.json` naming the planted checkout,
      the fake `gh`, issue 4, and the container keys `"container_image": "img:1"` and
      `"container_secrets": <secrets>`; `run-steps.py halt --state <state> --docker <the fake>`:
      stdout holds "halt: reported on #4", the comment closing #4 holds `branch:
      day-05/close-the-day`, no program wrote `host`, and `clean` wrote `box`. And boxed,
      `once.open_record` writes those two keys into `run.json`, read from `boxgit`'s held image
      and secrets (it is given no config), as the config names them.
      Red today (at Track A2's start, A1 merged): `python -m unittest driver.tests.test_box_git.BoxGitTest.test_halt_reports_from_the_box`
      fails, `AssertionError`: `clean host` is written, none wrote `box`, and `open_record`'s
      `run.json` has neither key.
      Test: `BoxGitTest.test_halt_reports_from_the_box`.
      Its break, in Track A2: the halt's report leaves out the container keys of `run.json` →
      `clean host` is written.
      Plan: N53 "no hook and no key of the checkout's `.git/config` runs a program on the host"
      Evidence: `BoxGitTest.test_halt_reports_from_the_box` passes on `main` at `9781188` (#369); seen red at Track A2's start with the spec's reason.
      broken: the halt's report leaves out run.json's container keys (C21.9) → AssertionError: Tuples differ: (True, True, ['clean host'], False, True) != (True, True, [], True, True)

- [x] C21.10 **new** — The session's image holds `numpy`, which the kit's `spec-drift.py`
      imports, so C21.4's boxed run can start it. A new test beside C10.5's and C10.6's, which
      stay unedited and green: `driver/docker/Dockerfile` holds `pip install --no-cache-dir
      numpy` (checked first); split into lines, it has a line `USER node` (`assertIn`, message
      `driver/docker/Dockerfile has no line 'USER node'`), and the indexes run: the line holding
      `python3 -m venv /opt/venv` < `USER node` < the `numpy` line (message `the numpy line is
      not after USER node`); and `docs/container.md` holds `numpy`.
      Red today (at Track B's start): `python -m unittest driver.tests.test_image_files.ImageFilesTest.test_numpy_for_spec_drift`
      fails, `AssertionError`: `driver/docker/Dockerfile does not hold 'pip install --no-cache-dir numpy'`.
      Test: `ImageFilesTest.test_numpy_for_spec_drift`.
      Its break, in Track B: in `driver/docker/Dockerfile`, find `--no-cache-dir numpy` and
      replace it with `--no-cache-dir nump` → the same `AssertionError`. A second, in Track B:
      in `driver/docker/Dockerfile`, find `USER node`, replace it with `USER root` →
      `AssertionError: ... driver/docker/Dockerfile has no line 'USER node'`. The order itself
      is not broken on purpose: a find across two lines is fragile on a CRLF tree.
      Live, at the close, on the image the maintainer rebuilt under the same tag: Track 0's
      item 2 again, the file written at `/out` and its JSON the host's but for
      `meta.provenance.numpy`, `meta.provenance.python` and `now.generated`.
      Plan: N53 "no hook and no key of the checkout's `.git/config` runs a program on the host"
      Evidence: `ImageFilesTest.test_numpy_for_spec_drift` passes on `main` at `9781188` (#370); seen red at Track B's start with the spec's reason. Live, at the close, on the image rebuilt under the same tag (Notes): `preflight.run_drift` on bearing inside `boxgit.held`, exit 0, no reason, its JSON written at `/out` the host's but for `meta.provenance.numpy` (2.5.5, host 2.5.0), `meta.provenance.python` (3.13.5, host 3.12.10) and `now.generated`; 412 s boxed, 195 s on the host.
      broken: the Dockerfile installs nump, not numpy (C21.10) → AssertionError: False is not true : driver/docker/Dockerfile does not hold 'pip install --no-cache-dir numpy'
      broken: the Dockerfile's USER node is USER root (C21.10) → AssertionError: False is not true : driver/docker/Dockerfile has no line 'USER node'

## Verify
```bash
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/__init__.py driver/box.py driver/decide.py driver/home.py driver/livecheck.py driver/lock.py driver/settings.py driver/stream.py driver/hooks driver/tests/test_once.py driver/tests/test_box_session.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_trial_record.py driver/tests/test_trial_ten.py docs/trial/day-08.md docs/trial/day-10.md docs/trial/run.jsonl
python -c "import subprocess,sys,os; p=[f for f in ('tooling/test_token_usage.py','tooling/tests/test_token_usage.py') if os.path.exists(f)]; k=lambda s:[l.rstrip('\r') for l in s.splitlines() if not l.startswith('HERE = ')]; old=subprocess.check_output(['git','show','7cf5924:tooling/test_token_usage.py'],text=True,encoding='utf-8'); sys.exit(0 if len(p)==1 and k(old)==k(open(p[0],encoding='utf-8').read()) else 1)"
git -c core.safecrlf=false diff --exit-code 59eb96d -- driver/tests/test_level_2_merge.py
git -c core.safecrlf=false diff --exit-code 7cf5924 -- driver/tests/test_once_outcome.py driver/tests/test_once_run.py driver/tests/test_runlog.py driver/tests/test_runlog_end.py driver/tests/test_once_halt.py driver/tests/test_halt_race.py driver/tests/test_once_stop.py driver/tests/test_session_bound.py driver/tests/test_box_command.py driver/tests/test_status.py driver/tests/test_status_trial.py driver/tests/test_level_2_sentence.py driver/tests/test_on.py driver/tests/test_contract.py driver/tests/test_decide.py driver/tests/test_dry_run.py driver/tests/test_tree.py driver/tests/test_config.py driver/tests/test_halt.py driver/tests/test_halt_report.py driver/tests/test_home.py driver/tests/test_hooks.py driver/tests/test_off.py driver/tests/test_once_park_issues.py driver/tests/test_once_parks.py driver/tests/test_preflight.py driver/tests/test_recovery_table.py driver/tests/test_lock_takeover.py driver/decide.py driver/home.py driver/tests/test_failures.py driver/tests/test_runlog_fix.py driver/tests/test_wait.py driver/tests/test_kit_copy.py driver/tests/test_lock.py driver/tests/test_live_cli.py driver/tests/test_live_once.py driver/tests/test_usage_limit.py driver/tests/test_issues.py
python -m unittest driver.tests.test_box_git driver.tests.test_box_drift driver.tests.test_host_git driver.tests.test_box_preflight driver.tests.test_box_session driver.tests.test_tree driver.tests.test_dry_run driver.tests.test_halt driver.tests.test_halt_report driver.tests.test_off driver.tests.test_status driver.tests.test_config driver.tests.test_preflight driver.tests.test_encoding driver.tests.test_image_files
```

## Notes
- The design is the main session's where the maintainer's two choices left it open: one module
  holds where the driver runs git, set once per run as Day 20's `hostgit` is, so a git call
  added later is boxed without being told; the repository's name for `gh` comes from the same
  origin `gh` read before, in the box; the fake `docker` runs the boxed commands for real, so
  the frozen container tests read real facts and their `docker_calls` do not change.
- **Track 0** — before Track A1, on the maintainer's PC with Docker running (it was not running
  when this spec was written: `docker version` → "failed to connect to the docker API"), the
  main session runs, on bearing's checkout, clean and on `main`:
  1. each of `read_facts`'s six git commands through `boxgit.prefix`'s tuple, written out by
     hand, against the host's `git`, the outputs to agree;
  2. `python scripts/spec-drift.py --out /out/spec-drift.json` in the image with the secrets
     file and a host temporary folder, realpath'd, mounted at `/out`: the file is written there
     by the image's user, and its parsed JSON equals the host's but for its time fields;
  3. the time of ten boxed `git status --porcelain` runs;
  4. the variables a container is given: with `DRIVER_PROBE=1` set on the host,
     `docker run --rm --env-file <secrets> -e GIT_TERMINAL_PROMPT=0 <image> sh -c "env | cut -d= -f1 | sort"`
     prints names only (no secret's value reaches the output), and `DRIVER_PROBE` is not among
     them;
  5. `gh pr merge` from a folder that is no checkout: from an empty folder,
     `GIT_TRACE=<file> GH_REPO=Yusuprozimemet/bearing gh pr merge <n> --merge
     --match-head-commit 0000000000000000000000000000000000000000`, on an open pull request
     of bearing if one is open (else a closed one, and the Assumed line says so): the merge is
     refused for the head, nothing merges, and `<file>` holds no git line;
  6. `git config --global --get-regexp "^url\."` prints nothing (What else, `own_repository`).

  The results go in Track A1's pull request as Assumed lines; a disagreement stops the Day for
  the maintainer.

  **Run 2026-12-12**, Docker 29.9.3, image `agentic-workflow-driver-session:2.1.322`, git
  2.54.0.windows.1, gh 2.93.0, bearing clean on `main`. Two items disagreed and stopped the Day;
  the maintainer said to fix both, and this second spec-change PR is that fix.
  1. Agree: the six commands give the host's exit code and output byte for byte (0, 1, 1, 1, 147
     and 146 lines); the image's `core.autocrlf` and `core.filemode` read the clean tree as clean.
  2. Disagreed: the image has no `numpy`, so `spec-drift.py` exited 1 and wrote nothing (In
     scope, "`numpy` in the session's image"; C21.10). On a scratch image, built `FROM` the
     session's image with `pip install --no-cache-dir numpy`, run as its user `node`, it exits 0: the file is written at `/out`, owned by
     `node` (uid 1000), and its parsed JSON is the host's but for `meta.provenance.numpy`,
     `meta.provenance.python` and `now.generated`. 309 s in the box, 62 s on the host.
  3. Ten boxed `git status --porcelain`: min 1.13 s, median 1.40 s, max 1.84 s, 13.7 s in all.
  4. Agree: the names are `CLAUDE_CODE_OAUTH_TOKEN`, `GH_TOKEN`, `GIT_TERMINAL_PROMPT`, `HOME`,
     `HOSTNAME`, `NODE_VERSION`, `PATH`, `PWD` and `YARN_VERSION`; `DRIVER_PROBE` is not among them.
  5. Disagreed with "holds no git line": `gh pr merge` runs one git command in its folder before
     it asks GitHub, `git rev-parse --verify refs/heads/<the pull request's head>`, its check for
     a local branch. Seen on merged #187 ("was already merged", exit 0) and on a throwaway open
     pull request, bearing #189, opened for this, refused "the base branch policy prohibits the
     merge" before the head was compared, closed unmerged and its branch deleted; nothing merged.
     A `rev-parse --verify` runs no hook and no program a key names. Boxed, Track B starts `gh`
     in the driver's own folder (C21.5), so that read is in the driver's checkout, which no
     session mounts, not in the project's: the item's expectation was wrong, not the design. The
     refusal of a wrong head was not reached: GitHub's policy refused first.
  6. Agree, run as `git config --show-scope --get-regexp "^url\."` (every scope, the global one
     included): nothing, exit 1. The item's own command is refused by the maintainer's guard,
     which refuses any command naming `git config --global`, a read too.
- **Departure** — the Out of scope's first item, the driver without the container keys keeping
  the host's git, is not in N53's wording, which names no exception. The maintainer accepted it
  on 2026-12-12 (spec-auditor's finding 15); the plan's sentence gets "with the sessions in
  the container" at the next plan change.
- **Hand-off** H20.3 (`tooling/counts/driver-runs.py`'s pattern for "park: #n has 3000 files or
  more: ", a light area PR) is not done: it waits for this Day's close, as an area PR while the
  Day is open may only unblock its next step.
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
  Track 0 found one, `numpy`, and no other (item 2).
- **Assumed** — `docker run` passes the container no variable of the host's environment but
  those `--env-file` and `-e` name: not run here (Docker down); Track 0, item 4, held it.
- **Assumed** — the image's user writes a host temporary folder mounted at `/out` on the
  maintainer's PC: not run here (Docker down); Track 0, item 2, before Track B, held it. On
  Linux it may not (Out of scope).
- **Assumed** — `gh` with `GH_REPO` runs no git from the driver's own checkout either, and
  `gh api`, `run list` and `issue list` with `GH_REPO=Yusuprozimemet/bearing` work from a folder
  that is no checkout with no git trace line; without `GH_REPO`, from such a folder, `gh` says
  "failed to run git" (spec-auditor, 2026-12-12). It also saw `post-checkout` run on a switch,
  `post-merge` on a fast-forward merge and `core.fsmonitor` on `git status`. These cover `api`,
  `run list`, `issue list` and `pr view`, not `pr merge`.
- **Assumed** — `gh pr merge` with `GH_REPO` runs one git command in its folder,
  `git rev-parse --verify refs/heads/<head>`, before it asks GitHub (Track 0, item 5; gh 2.93.0,
  git 2.54.0.windows.1, 2026-12-12). Boxed, that folder is `<home>` (C21.5), the driver's own
  checkout, which no session mounts; the read runs no hook and no program a key names. Not run:
  whether `gh` does more when the driver's checkout has a local branch of the head's name; the
  driver passes no `--delete-branch` (`driver/github.py:350`) and runs `gh` with no terminal.
- `GH_REPO` from the origin: a session that rewrites the checkout's `origin` points the driver's
  `gh` at another repository, as it pointed `gh`'s own reading of `.git/config` before this Day.
  Not made worse, not closed: Out of scope.
- `plan.md`, "What to build", item 2, still says "The hooks and `spec-drift.py` run from the tree
  the sessions edit". With the container keys that is true of the tree, not of the host, after
  Track B; the sentence is the maintainer's to change at the next plan change.
- **Defect** D21.1 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  the draft boxed only a step, a dry run and `preflight`; `halt`, `status` and `off` still ran
  git and `gh` in the checkout, the halt's report through `issues.report`. They are boxed, the
  halt from `run.json`'s container keys, and C21.9 holds it (fixed in this spec-change PR).
- **Defect** D21.2 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  the draft said `--dry-run` and `preflight` read no config; they read it without `--project`,
  and boxing them from the default `driver.json`, untracked on the PC and naming the image,
  would have broken frozen tests. They are boxed only where a config is read today or
  `--config` is given (fixed in this spec-change PR).
- **Defect** D21.3 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  C21.1 (b) gave the dry run no `--docker`, so it would have run the PC's Docker, not the fake
  (fixed in this spec-change PR).
- **Defect** D21.4 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  the planted `clean` filter runs only on a file git hashes again, which it missed on 1 boxed
  run in 20, 3 host runs in 20 and 1 dry run in 5; the tests now touch a tracked file past the
  index's mtime before each run (fixed in this spec-change PR).
- **Defect** D21.5 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  C21.3's reference, `review.snapshot` with the host's git on the planted checkout, would itself
  have run the planted programs on the host; it is taken before they are planted (fixed in
  this spec-change PR).
- **Defect** D21.6 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  Track A boxed `remote_line` while the container checks still came after it, in Track B, so
  `test_docker_not_found` would have raised `FileNotFoundError`; the order moves into Track
  A2, C21.8 with it (fixed in this spec-change PR).
- **Defect** D21.7 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  `boxgit.repo` split at `/` and `:` only, so a Windows origin path gave a name holding the
  drive and a temporary folder's name; it splits at `\` too, and C21.6 has the case (fixed in
  this spec-change PR).
- **Defect** D21.8 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  `held` took no project and no home, yet had to read the origin and give `gh` its folder; it
  takes both, and the origin is read at the first `gh` call (fixed in this spec-change PR).
- **Defect** D21.9 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  the reason "the project's origin names no repository" had no way to reach `pr_state`, which
  builds its own from the exit code; C21.6 expects "gh pr view exited 127" (fixed in this
  spec-change PR).
- **Defect** D21.10 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  C21.4 expected `clean host` from a `spec-drift.py` that runs no git, and "one run" in
  `box.jsonl`, which the boxed reads also fill; it expects one `python` run (fixed in this
  spec-change PR).
- **Defect** D21.11 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  C21.1 did not say how the fake `docker` answers the session's run, whose tail holds a uuid;
  the tests run in-process with `uuid.uuid4` patched (fixed in this spec-change PR).
- **Defect** D21.12 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  the `/out` mount's source was not resolved, an 8.3 short name on Windows, and whether the
  image's user can write it was unasked; it is realpath'd and Track 0 checks the write (fixed
  in this spec-change PR).
- **Defect** D21.13 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  Track 0 left out the check its own Assumed line on passed variables named, and `gh pr merge`
  from a folder that is no checkout, a level-2 write; both are items of its list (fixed in
  this spec-change PR).
- **Defect** D21.14 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  C21.8's `Plan:` line named N53, but the order it holds keeps C10.8's one line; it is
  `Plan: none` (fixed in this spec-change PR).
- **Defect** D21.15 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  (recheck) C21.2's test, importing `driver.boxgit` at the top of its file, would not load on
  the base, which `track-red.py` counts as no red; each test imports it inside itself, as
  Day 20's C20.2 does (fixed in this spec-change PR).
- **Defect** D21.16 — found: auditor · at: audit · cause: spec · made: Day 21 · catchable: self ·
  (recheck) C21.8's break, recorded in Track A2, reports otherwise once Track B boxes
  `run_drift`, so the close's replay would differ; Track B re-records it (fixed in this
  spec-change PR).
- **Defect** D21.17 — found: self · at: spec-change PR · cause: spec · made: Day 21 · catchable: auditor ·
  Track B would box `spec-drift.py` in an image without the `numpy` it imports, so every boxed
  preflight would have failed; the spec named the question "not known" where reading the kit's
  imports and the Dockerfile, no Docker needed, answered it (fixed in the second spec-change
  PR: C21.10, and `driver/docker` out of C21.7's freeze).
- **Defect** D21.18 — found: self · at: spec-change PR · cause: spec · made: Day 21 · catchable: self ·
  Track 0's item 5 expected `gh pr merge` from a folder that is no checkout to run no git; it
  runs `git rev-parse --verify refs/heads/<head>` there before it asks GitHub (fixed in the
  second spec-change PR: Notes, "Track 0", item 5).
- **Defect** D21.19 — found: self · at: spec-change PR · cause: process · made: Day 21 · catchable: auditor ·
  Track 0's item 6 named a command the maintainer's guard refuses, any text naming `git config
  --global`; it ran as `git config --show-scope --get-regexp`, every scope (Notes, "Track 0").
- **Defect** D21.20 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief's C21.2 test compared `after` and `raised` raw in one tuple, so with the break in its
  failure line held an absolute path and unittest's `[N chars]`, which `break.py` refuses as
  unstable (fixed in the brief: five short fixed values).
- **Defect** D21.21 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief said the break removes `current = outer` without naming its replacement; removed, it
  leaves `finally:` empty, an `IndentationError`, not the spec's "the tuple after it differs"
  (fixed in the brief: `pass`).
- **Defect** D21.22 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief's runs of the tests that use the fake `docker` named the seven `test_box_*` files and
  missed six more that run it through `test_box_session` or read `docker_calls` (fixed in the
  brief).
- **Defect** D21.23 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief passed the fake `docker`'s folder as a `str`, which `fake_docker` joins with `/` and
  so needs as a `Path` (fixed in the brief).
- **Defect** D21.24 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief's helper `plain(value, paths)` was called with one argument and `paths` was never
  defined (fixed in the brief).
- **Defect** D21.25 — found: track-reviewer · at: Track A1 brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief narrowed the fake's mount rule (a target, or a target and `/`) from the spec's
  "starts with a mount's target" without recording it (recorded: Departure below).
- **Defect** D21.26 — found: self · at: Track A1 diff · cause: process · made: Day 21 · catchable: self ·
  Track A1's break on purpose was run and recorded before the track-reviewer read the diff, where
  CLAUDE.md puts the read before the breaks; the read followed it, on the same commit.
- **Defect** D21.27 — found: track-reviewer · at: Track A1 diff · cause: process · made: Day 21 · catchable: self ·
  the PR body said 13 test files use the fake `docker`; 11 do, 13 were run (fixed in the body).
- **Defect** D21.28 — found: track-reviewer · at: Track A1 diff · cause: process · made: Day 21 · catchable: self ·
  the PR body did not say that no test of this PR calls `boxgit.read` (fixed in the body: first
  tested by C21.3, Track A2).
- **Defect** D21.29 — found: track-reviewer · at: Track A1 diff · cause: process · made: Day 21 · catchable: self ·
  the PR body claimed `held` puts back an outer box; the test sees only none before it, and
  `current = None` in place of `current = outer` passes (fixed in the body: the claim narrowed).
- **Defect** D21.30 — found: track-reviewer · at: Track A2 brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief replaced `home.git` with six `boxgit.read(` calls and dropped the `home` import, so
  C21.3's break (back to `home.git`) had no unique find and would raise `NameError` (fixed in the
  brief: one `from driver.boxgit import read as _git`).
- **Defect** D21.31 — found: track-reviewer · at: Track A2 brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief took the halt's driver folder from `switches.__file__`, which in the in-process tests
  is the repository, not the copy where Track B's C21.5 needs `gh` to run (fixed in the brief:
  `halt(..., home)` from `run-steps.py`).
- **Defect** D21.32 — found: track-reviewer · at: Track A2 brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief left out the test's own host `git commit` after the programs were planted, and the
  planted programs' exit codes, where a non-zero `reference-transaction` aborts ref updates
  (fixed in the brief).
- **Defect** D21.33 — found: Track A2 · at: Track A2 build · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief named `driver.tests.test_review` and `driver.tests.test_audit`, which do not exist,
  and gave `test-parallel.py` a path where it takes the bare file name.
- **Defect** D21.34 — found: track-reviewer · at: Track A2 diff · cause: process · made: Day 21 · catchable: self ·
  `once.url_of` rewrote the find of Day 13's recorded break "\"origin\" read as a URL"
  (`text in ("", "origin")`), so the break no longer applied (fixed: the find kept as it was; the
  break run again reports what it recorded, `differs: 0, 1, 2`).
- **Defect** D21.35 — found: track-reviewer · at: Track A2 diff · cause: process · made: Day 21 · catchable: self ·
  the PR body's draft had no `Oversized:` line for 579 changed lines, said boxed `status` and
  `off` read nothing on the host (their `gh` still runs with `cwd` the checkout, until Track B),
  said the default `driver.json` boxes the commands beside `--project` (only a given `--config`
  does), and named only `own_repository` for the unchecked image (fixed in the body).
- **Departure** — Track A2: boxed, `own_repository`'s `docker run <image> git ls-remote` runs
  before `box_line` checks the image, and a halt's report runs boxed git with no image check at
  all; with real Docker and the image not built, docker would try to pull it (`boxgit.prefix`
  has no `--pull=never`; the documented tag has no registry part, so a pull most likely fails).
  Adding `--pull=never` changes C21.2's fixed tuple: a spec change, the maintainer's to decide.
- Untested, Track A2: `run-steps.py preflight`'s boxed `box_line` check (C21.8 runs `--once` and
  `--dry-run`); `box_keys`'s "no `--config` given beside `--project`" branch (no test copy holds a
  `driver.json`, so removing it changes no result); a given `--config` naming one container key
  and not the other runs unboxed, silently, where `config.load` refuses the half pair.
- **Defect** D21.36 — found: track-reviewer · at: Track B brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief's C21.4 tuple held the two reason strings, so its failure line ran past unittest's
  cut (`[N chars]`) and `break.py` would refuse to record the break (fixed in the brief: the
  reasons compared as booleans).
- **Defect** D21.37 — found: track-reviewer · at: Track B brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief's C21.5 tuple was cut to `[N chars]` under its break (fixed in the brief: booleans
  folded into two).
- **Defect** D21.38 — found: track-reviewer · at: Track B brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief's C21.6 tuple of nine results was cut under its break (fixed in the brief: the list
  of wrong results, `[]` wanted).
- **Defect** D21.39 — found: track-reviewer · at: Track B brief · cause: spec · made: Day 21 · catchable: auditor ·
  C21.10 names `assertIn` for the `USER node` line, whose failure prints the whole Dockerfile
  (about 1,400 characters, with `/var/lib/apt/lists`), which `break.py` refuses as an absolute
  path; the test uses `assertTrue("USER node" in lines, <the criterion's message>)` (a departure
  from the criterion's word, below).
- **Defect** D21.40 — found: track-reviewer · at: Track B brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief did not say when C21.4 counts the boxed `python` runs; with the test's two later
  calls in the same box the count is 3, not 1 (fixed in the brief: read right after the first).
- **Defect** D21.41 — found: track-reviewer · at: Track B brief · cause: process · made: Day 21 · catchable: track-reviewer ·
  the brief did not name C21.8's re-record, the main session's in this PR, nor a size estimate.
- **Defect** D21.42 — found: Track B · at: Track B build · cause: process · made: Day 21 · catchable: self ·
  the brief gave `test-parallel.py` the path `driver/tests/test_box_drift.py`, which matches no
  file: it takes a file-name glob (as D21.33, in Track A2's brief).
- **Defect** D21.43 — found: track-reviewer · at: Track B diff · cause: spec · made: Day 21 · catchable: auditor ·
  C21.5's break line says the `cwd`s become `<project>`; the break changes `_gh` alone, and
  `issues._write` (the run's issue, the halt's comment and close) still runs from `<home>`, so
  it reports `['<home>', '<project>']`. Recorded as it reports; the criterion's check holds.
- **Defect** D21.44 — found: track-reviewer · at: Track B diff · cause: process · made: Day 21 · catchable: self ·
  the PR body's draft counted the code as 113 lines (110, and `docs/container.md`'s 3), left
  `test_image_files.py`'s 21 out of the `Oversized:` line, and claimed the name's cache and
  nested restore without saying no test sees them (fixed in the body).
- **Departure** — Track B: C21.10's `USER node` check is `assertTrue(... in lines, ...)`, not
  `assertIn` (D21.39); `issues.py` imports `boxgit` in its `from driver import boxgit, lock,
  runlog` line, not a line of its own as the brief said (ruff's I001); C21.10's order check looks
  its lines up with defaults (`len(lines)`, `-1`), so a missing line fails the order, not a
  `StopIteration`. `gh_place` keeps a None name for the whole `held` when its first read fails
  (a `docker run` that fails), so every `gh` of that run returns 127 until `held` returns: the
  spec's "kept until it returns" allows it but does not say it.
- Untested, Track B: `issues._write`'s nameless-origin return and `_gh`'s `stderr=True` arm of
  it (only `pr_state` boxes a nameless origin); `gh_place`'s cache (reading the origin at every
  call passes every test) and `held`'s restore of the name (nothing nests `held`); `run_drift`'s
  boxed `OSError` catch, which `box_line` guards before a step but not `loop.py`'s `kit_lines`
  between steps. C21.5's test puts a wrong `GH_REPO` into its failure line raw, a temporary
  folder's random name: no recorded break reaches it, but one would not replay.
- **Departure** — the fake `docker` maps an argument to a mount's source when it equals the
  mount's target or starts with the target and `/`, not when it merely starts with the target as
  In scope words it: `/work` must not catch `/workspace`. C21.4's `--out /out/spec-drift.json`
  maps under both (Track A1).
- **Departure** — a second spec-change PR, not in the header's count until it: Track 0's two
  disagreements stopped the Day, and the maintainer said to fix both (2026-12-12). It also
  opened and closed bearing #189 for item 5, at the maintainer's word.
  D21.17 to D21.19 are tagged `found: self`: Track 0 is the main session's own run, and
  `Track <X>` on the `found:` list names a lettered track (`dashboard/build/pipeline/counts/spec_drift_metrics.py` reads
  `track [a-z]\d*`), so `Track 0` would count as off the list.
- The recheck's three notes are taken: C21.8 has a dry-run case and names what stays untested;
  C21.9 says where `open_record` reads the two keys; C21.6's Red line names Track A2.
- The auditor's six notes are taken too: the Goal says "no program the checkout can name"
  (docker itself starts with `cwd=project`); the fake runs only `git` and `spec-drift.py`, and
  `docker.cmd`'s lost characters are said; Track A is split in two; H20.3 is named; the
  citations of `box.py` and `remote_line` are corrected; `own_repository`'s two reads are said,
  with a Track 0 check.
- **At the close** (2026-12-13, main at `9781188`): C21.1 to C21.10 are ticked, each with its
  test, the PR it landed in and its `broken:` line; Verify's `unittest` line ran 81 tests, OK.
  `break-lines.py` finds the spec's 12 `broken:` lines agree with `specs/breaks/day-21.json`.
- **Departure** — the image was not rebuilt before the close, as the Day's plan said the
  maintainer would after Track B: `agentic-workflow-driver-session:2.1.322` was still the image
  of 2026-11-11, without `numpy`. The close session rebuilt it with `docs/container.md`'s
  command, under the same tag, its three build arguments read from the old image (`claude
  --version` and `git config --system user.name`/`user.email`); the old image is kept as
  `:2.1.322-pre-numpy`. The new one has `numpy` 2.5.5 and Python 3.13.5.
- **C21.10's live check** ran `preflight.run_drift` on bearing at `main` (clean), inside
  `boxgit.held` with `driver.json`'s image and secrets, then on the host, and compared the two
  JSONs. The first two runs failed the comparison: inside the box `gh` answered
  `HTTP 401: Bad credentials` for the secrets file's `GH_TOKEN`, and `spec-drift.py` still
  exited 0 and wrote a drift with no pull request (every Day `active`, `prs: []`), 1,289 leaves
  apart from the host's. The maintainer made a new token (same scope as `plan.md`'s "The token")
  and replaced it in the secrets file; `gh pr list`, `gh issue list` and `gh run list` in the
  box then exited 0. The third run: both exit 0 with no reason, and the two JSONs are equal but for the three fields C21.10 allows (412 s boxed, 195 s on the host; Track 0 timed the host at 103 s).
- **Finding** — a `GH_TOKEN` GitHub refuses does not stop a boxed preflight: the kit's
  `spec-drift.py` swallows the failed `gh` reads, exits 0 and writes a drift with no pull
  requests, and `run_drift` returns it with no reason, so the driver would decide its step on a
  drift that is wrong, and the step's session would get the same token. No check of the
  container's reach reads the token today. Hand-off H21.1 below.
- **Hand-off** H21.1 → Day 22's spec (Telegram, Days 22-23 by `plan.md`), or a short spec if the
  maintainer would rather not wait: before a step, a boxed `gh api user` (or `gh auth status`)
  with the secrets file, refusing to start on a token GitHub refuses, beside `box_line`'s check
  that Docker runs.
- **Hand-off** H20.3 is still owed: the light area PR for the 3000-files park's pattern, after
  this close merges.
- **Departure** — while the Day was open, one area PR merged that unblocked no step: #366, the
  README's logo (2026-12-12, after the spec #365 merged), against `CLAUDE.md`'s rule for an open
  Day.
- **Defect tag corrected at the close:** D21.33 said `found: implementer · at: Track A2 brief`,
  off the `found:` list (`close-views.py` printed it so); it is now `found: Track A2 · at:
  Track A2 build`, as D20.15 tagged the same case.
