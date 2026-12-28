"""Day 26's two merge settings in the merge wait (driver/loop.py, wait_merge): C26.4 to C26.10.
Each direct case is LevelMergeTest.direct's call, with human_only ["docs/"] and the settings on
args; each night is LevelMergeTest.test_on_merges's run with the settings in driver.json."""

import contextlib
import functools
import io
import json
import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from driver.tests import test_box_preflight as preflight
from driver.tests import test_box_session as box_session
from driver.tests import test_merge_wait as merge_wait
from driver.tests.fake_docker import docker_calls
from driver.tests.test_dry_run import commit_file, drift_of, git
from driver.tests.test_level_2_blocker import container_merges
from driver.tests.test_level_2_merge import MOVED, PR_MERGE, seeded_run
from driver.tests.test_level_2_start import CLASSIC, NO_RULES, RULES, protected
from driver.tests.test_merge_wait import run, view
from driver.tests.test_on import RED
from driver.tests.test_once import DASHED
from driver.tests.test_path_check import files_path, rows_of
from driver.tests.test_review_loop import (
    BLOCKER_ONLY,
    HEAD,
    NIGHT,
    R,
    ReviewCase,
    rewrite,
    same,
    value_of,
)

OVERSIZED = "Oversized: 500 lines"
KIT = ["docs/kit.md"]
PARK_KIT = "park: #12 touches a human-only path: `docs/kit.md`"
PARK_OTHER = "park: #12 touches a human-only path: `docs/other.md`"
PARK_OLD = "park: #12 touches a human-only path: `docs/old.md`"
PARK_OVERSIZED = "park: #12 carries Oversized:"
PARK_3000 = "park: #12 has 3000 files or more: the path check cannot read them all"
# The keys a gated park gives once.finish: the pull request and the head of the read.
PARKED = {"pr": 12, "head": HEAD}
BOTH = {"merge_oversized": True, "merge_protected": KIT}
# docs/old.md renamed to docs/kit.md, as the files call gives it.
RENAMED = [{"filename": "docs/kit.md", "previous_filename": "docs/old.md", "status": "renamed"}]


def opened(paths=("driver/once.py",), body=""):
    # A pull request read OPEN, then MERGED, both on HEAD.
    return [view("OPEN", paths, body, HEAD), view("MERGED", paths, body, HEAD)]


def stood_on(records):
    # The merged line of #12, by and settings as present: absent is told apart from null.
    return [
        {key: r[key] for key in ("by", "settings") if key in r}
        for r in records
        if r.get("event") == "merged" and r.get("pr") == 12
    ]


def read_jsonl(path):
    # One JSON record per line, read as bytes; none when the file is not there.
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_bytes().splitlines()]


class MergeSettingsTest(unittest.TestCase):
    def direct(self, views, settings=None, api=None, runs=None, in_force=None, **more):
        # LevelMergeTest.direct's call: #12, a clean review of HEAD after more.get("merges", 15) in
        # a row, human_only ["docs/"], level2 given unless more["level2"] is False. settings go on
        # args, api answers the files call, runs the evidence runs. Returns ((line, code, keys),
        # merges, merged, case): the merge calls as matches of PR_MERGE, the merged line's by and
        # settings.
        case = merge_wait.MergeWaitTest("test_closed_parks")
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.build(views, runs=runs)
        if api is not None:
            rewrite(case.root / "gh" / "fake.json", api={files_path(12): {"code": 0, "out": api}})
        if more.get("merge_code"):
            rewrite(case.root / "gh" / "fake.json", merge_code=more["merge_code"])
        (case.root / "state" / "run.jsonl").write_bytes(
            b"".join(
                json.dumps(r).encode("utf-8") + b"\n" for r in seeded_run(more.get("merges", 15))
            )
        )
        home = case.root / "home"
        home.mkdir()
        git(home, "init", "-b", "main")
        git(home, "config", "core.autocrlf", "false")
        commit_file(home, "a.txt")
        started = git(home, "rev-parse", "HEAD").stdout.strip()
        for key, value in (settings or {}).items():
            setattr(case.args, key, value)
        level2 = (str(home), started) if more.get("level2", True) else None
        with contextlib.redirect_stdout(io.StringIO()):
            line, code, keys = case.loop.wait_merge(
                case.args,
                case.project,
                12,
                case.record,
                ["docs/"],
                case.read_facts,
                case.git,
                level2=level2,
                in_force=in_force,
            )
        # The scratch commit's sha differs each run; a report must not.
        line = line and line.replace(case.head[:7], "<head>")
        merges = [call == PR_MERGE for call in case.gh_of("pr", "merge")]
        merged = stood_on(read_jsonl(case.root / "state" / "run.jsonl"))
        return (line, code, keys), merges, merged, case

    def check(self, cases):
        # cases: name to (the direct call's arguments, the expected tuple). The park lines first,
        # alone, so that a red run shows them, one case at a time (a dict of them would be
        # shortened); then each case's tuple of what returned, merges and merged. Returns each
        # case's direct call.
        found = {name: self.direct(**given) for name, (given, _) in cases.items()}
        for name, (_, want) in cases.items():
            with self.subTest(case=name, park=True):
                self.assertEqual(found[name][0][0], want[0][0])
        for name, (_, want) in cases.items():
            with self.subTest(case=name):
                same(self, found[name][:3], want)
        return found

    def test_oversized_merges(self):
        # C26.4: merge_oversized lifts the Oversized: park; the merge names HEAD and the merged line
        # the setting it stood on.
        given = {
            "views": opened(body=OVERSIZED),
            "settings": {"merge_oversized": True, "merge_protected": []},
        }
        want = ((None, 0, {}), [True], [{"by": "driver", "settings": {"merge_oversized": True}}])
        self.check({"oversized": (given, want)})

    def test_protected_merges(self):
        # C26.5 (a) to (c): a listed file's park is lifted, a rename's two paths each listed, the
        # new one named first, and both settings named when both were needed.
        merged = [(None, 0, {}), [True]]
        cases = {
            "a": (
                {"views": opened(KIT), "settings": {"merge_protected": KIT}},
                (*merged, [{"by": "driver", "settings": {"merge_protected": KIT}}]),
            ),
            "b": (
                {
                    "views": opened(KIT),
                    "api": RENAMED,
                    "settings": {"merge_protected": ["docs/kit.md", "docs/old.md"]},
                },
                (
                    *merged,
                    [
                        {
                            "by": "driver",
                            "settings": {"merge_protected": ["docs/kit.md", "docs/old.md"]},
                        }
                    ],
                ),
            ),
            "c": (
                {"views": opened(KIT, OVERSIZED), "settings": BOTH},
                (*merged, [{"by": "driver", "settings": BOTH}]),
            ),
        }
        self.check(cases)

    def test_only_what_was_needed(self):
        # C26.5 (d): both on, an Oversized: line and a file no setting lists: only merge_oversized
        # named. Then the other way round, and a listed file that human_only does not cover.
        listed = ["driver/once.py", *KIT]
        only_kit = [{"by": "driver", "settings": {"merge_protected": KIT}}]
        cases = {
            "d": (
                {"views": opened(body=OVERSIZED), "settings": BOTH},
                (
                    (None, 0, {}),
                    [True],
                    [{"by": "driver", "settings": {"merge_oversized": True}}],
                ),
            ),
            "no oversized line": (
                {"views": opened(KIT), "settings": BOTH},
                ((None, 0, {}), [True], only_kit),
            ),
            "listed, not protected": (
                {"views": opened(listed), "settings": {"merge_protected": listed}},
                ((None, 0, {}), [True], only_kit),
            ),
        }
        self.check(cases)

    def test_what_is_not_covered_parks(self):
        # C26.6: what no setting covers parks on its own line, with pr and head, and no merge asked.
        thousands = rows_of([f"src/f{i:04d}.py" for i in range(3000)])
        cases = {
            "a": (
                {
                    "views": opened(["docs/kit.md", "docs/other.md"]),
                    "settings": {"merge_protected": KIT},
                },
                ((PARK_OTHER, 1, PARKED), [], []),
            ),
            "b": (
                {"views": opened(KIT), "api": RENAMED, "settings": {"merge_protected": KIT}},
                ((PARK_OLD, 1, PARKED), [], []),
            ),
            "c": (
                {
                    "views": opened(KIT, OVERSIZED),
                    "settings": {"merge_oversized": False, "merge_protected": KIT},
                },
                ((PARK_OVERSIZED, 1, PARKED), [], []),
            ),
            "d": (
                {"views": opened(body=OVERSIZED), "api": thousands, "settings": BOTH},
                ((PARK_3000, 1, PARKED), [], []),
            ),
        }
        self.check(cases)

    def test_later_checks_decide(self):
        # C26.7: past the lifted Oversized: park, a moved head parks, a count below 15 waits for the
        # maintainer, a failed merge is read again, and a failed evidence run parks and lowers the
        # level.
        on = {"merge_oversized": True, "merge_protected": []}
        moved = [
            view("OPEN", body=OVERSIZED, head=MOVED),
            view("MERGED", body=OVERSIZED, head=MOVED),
        ]
        waits = [view("OPEN", body=OVERSIZED, head=HEAD), *opened(body=OVERSIZED)]
        failure = "park: the evidence run on `<head>` ended `failure`"
        cases = {
            "a": (
                {"views": moved, "settings": on},
                (("park: #12 moved after the review", 1, {"pr": 12, "head": MOVED}), [], []),
            ),
            "b": ({"views": waits, "settings": on, "merges": 14}, ((None, 0, {}), [], [{}])),
            "c": (
                {"views": opened(body=OVERSIZED), "settings": on, "merge_code": 1},
                ((None, 0, {}), [True], [{}]),
            ),
            "d": (
                {
                    "views": opened(body=OVERSIZED),
                    "settings": on,
                    "runs": [run("completed", "failure")],
                    "in_force": 2,
                },
                (
                    (failure, 1, {}),
                    [True],
                    [{"by": "driver", "settings": {"merge_oversized": True}}],
                ),
            ),
        }
        found = self.check(cases)
        # The level lines: (b)'s wait in the run log, (d)'s lowering in the switch log.
        waited, lowered = found["b"][3].root / "state", found["d"][3].root / "state"
        found = (
            len([r for r in read_jsonl(waited / "run.jsonl") if r.get("event") == "level"]),
            [
                (r.get("level"), r.get("from"))
                for r in read_jsonl(lowered / "switches.jsonl")
                if r.get("event") == "level"
            ],
        )
        same(self, found, (1, [(1, 2)]))

    def test_plan_and_unlisted_park(self):
        # C26.9 (a), (b): with both on, plan.md and a file not listed still park.
        cases = {
            "a": (
                {"views": opened(["plan.md"]), "settings": BOTH},
                (("park: #12 touches plan.md", 1, PARKED), [], []),
            ),
            "b": (
                {"views": opened(["docs/other.md"], OVERSIZED), "settings": BOTH},
                ((PARK_OTHER, 1, PARKED), [], []),
            ),
        }
        self.check(cases)

    def test_off_and_level_1_park(self):
        # C26.10 (a), (b): with both off, or both on at level 1, the parks are today's.
        off = {"merge_oversized": False, "merge_protected": []}
        kit, big = opened(KIT), opened(body=OVERSIZED)
        cases = {
            "off kit": ({"views": kit, "settings": off}, ((PARK_KIT, 1, PARKED), [], [])),
            "off oversized": (
                {"views": big, "settings": off},
                ((PARK_OVERSIZED, 1, PARKED), [], []),
            ),
            "level 1 kit": (
                {"views": kit, "settings": BOTH, "level2": False},
                ((PARK_KIT, 1, PARKED), [], []),
            ),
            "level 1 oversized": (
                {"views": big, "settings": BOTH, "level2": False},
                ((PARK_OVERSIZED, 1, PARKED), [], []),
            ),
        }
        self.check(cases)

    def test_plain_names_none(self):
        # C26.10 (c): with both on, a pull request that needs neither merges with no settings named.
        given = {"views": opened(), "settings": BOTH}
        self.check({"plain": (given, ((None, 0, {}), [True], [{"by": "driver"}]))})


def reviewer_answer(text):
    # The reviewer's stdout in the container: one result line, its session R.
    return json.dumps({"type": "result", "is_error": False, "result": text, "session_id": R})


class MergeSettingsRunTest(ReviewCase, unittest.TestCase):
    # BoxSessionTest's container helpers and BoxPreflightTest's in-process runner, by assignment.
    box = box_session.BoxSessionTest.box
    hidden = box_session.BoxSessionTest.hidden
    plain = box_session.BoxSessionTest.plain
    named = box_session.BoxSessionTest.named
    names = box_session.BoxSessionTest.names
    run_steps = preflight.BoxPreflightTest.run_steps

    def night(self, name, run, ids, checks=None, **config):
        # test_on_merges's set-up, with human_only ["docs/"] and both settings in driver.json, on
        # #12 changing docs/kit.md and carrying Oversized:. ids are the uuids the sessions take, the
        # last for every later call. Returns (code, out lines, the lines that start with park:).
        self.box(name, run=run, steps=1, **({} if checks is None else {"checks": checks}))
        self.reviewed(views=[view("OPEN", KIT, OVERSIZED, HEAD), *opened(KIT, OVERSIZED)])
        rewrite(self.folder / "driver.json", human_only=["docs/"], **BOTH, **config)
        rewrite(self.folder / "gh" / "fake.json", api={CLASSIC: protected(True), RULES: NO_RULES})
        (self.state / "run.jsonl").write_bytes(
            b"".join(json.dumps(r).encode("utf-8") + b"\n" for r in container_merges(101, 15))
        )

        def uuids():
            yield from (uuid.UUID(i) for i in ids[:-1])
            while True:
                yield uuid.UUID(ids[-1])

        with mock.patch("uuid.uuid4", side_effect=uuids().__next__):
            code, out, _ = self.run_steps("on")
        lines = out.splitlines()
        return code, lines, [line for line in lines if line.startswith("park:")]

    def kinds(self):
        # The sessions the fake docker ran, by kind: the reviewer's agent, or a step's.
        calls = docker_calls(self.folder / "docker")
        return sorted(
            value_of(call, "--agent") or "step"
            for call in calls
            if call[:1] == ["run"] and "--session-id" in call
        )

    def merged_night(self, name, **config):
        # C26.8's run at a level: the step, the reviewer, one merge of HEAD, the night's count.
        run = [
            {"tail": ["--session-id", box_session.U], "stdout": box_session.result(box_session.U)},
            {"tail": ["--session-id", R], "stdout": reviewer_answer("REVIEW: none")},
        ]
        code, lines, parks = self.night(name, run, (box_session.U, R), **config)
        self.assertEqual(parks, [])
        log = self.run_log()
        found = (
            code,
            lines[-1:],
            [call == PR_MERGE for call in self.gh_of("pr", "merge")],
            self.kinds(),
            [r.get("line") for r in log if r.get("event") == "park"],
            stood_on(log),
        )
        want = [{"by": "driver", "settings": BOTH}]
        same(self, found, (0, [NIGHT], [True], ["reviewer", "step"], [], want))

    def test_level_2(self):
        # C26.8 at level 2.
        self.merged_night("settings_level_2", level=2)

    def test_level_3(self):
        # C26.8 at level 3, its earned counts waived.
        self.merged_night("settings_level_3", level=3, waive_earned_counts=True)

    def found_night(self, name, answer, checks=None):
        # C26.9 (c), (d): #12 found open at the start at level 2; its evidence run closes the run's
        # issue, so a break that merges ends the run. No step runs, so the reviewer takes every
        # uuid.
        self.build = functools.partial(
            self.build,
            drift=drift_of(DASHED, open_prs=(12,)),
            run_steps=[{**run("completed", "success"), "closes": [1]}],
        )
        reviewer = [{"tail": ["--session-id", R], "stdout": reviewer_answer(answer)}]
        code, lines, parks = self.night(name, reviewer, (R,), checks, level=2)
        return code, lines, parks

    def test_red_check_parks(self):
        # C26.9 (c): a red required check parks with both on; the reviewer's answer is clean, so a
        # break that skips the check wait reaches the merge.
        code, lines, parks = self.found_night("settings_red", "REVIEW: none", checks=[RED])
        want = "park: the checks on #12 are red: tests"
        self.assertEqual(parks, [want])
        same(self, (code, lines[-1:], self.gh_of("pr", "merge")), (1, [want], []))

    def test_blocker_parks(self):
        # C26.9 (d): the reviewer's blocker parks with both on.
        code, lines, parks = self.found_night("settings_blocker", BLOCKER_ONLY)
        want = "park: the reviewer has a blocker on #12: no test"
        self.assertEqual(parks, [want])
        same(self, (code, lines[-1:], self.gh_of("pr", "merge")), (1, [want], []))


if __name__ == "__main__":
    unittest.main()
