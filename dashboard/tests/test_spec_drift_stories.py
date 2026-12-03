"""The words the page shows: plain first sentences, the test inventory, the user stories and
the abilities a promise names.

    python dashboard/tests/test_spec_drift_stories.py
"""
import json
import os
import re
import shutil
import tempfile
import unittest

from test_spec_drift import HERE, sd


class PlainWordsTest(unittest.TestCase):
    FILE = os.path.join(HERE, "..", "page", "plain-promises.json")

    def test_the_first_sentence_is_cut_at_its_end_and_loses_its_backticks(self):
        self.assertEqual(sd.first_sentence("`classify()` gives a kind. Then more."), "classify() gives a kind.")
        self.assertEqual(sd.first_sentence("Run `run-steps.py --once` first. Next."), "Run run-steps.py --once first.")
        self.assertEqual(sd.first_sentence("No full stop here"), "No full stop here")
        long = sd.first_sentence("word " * 80)
        self.assertLessEqual(len(long), 201)
        self.assertTrue(long.endswith("…"))

    def write(self, text):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = os.path.join(tmp.name, "plain.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_a_written_sentence_is_used_and_a_promise_with_none_falls_back(self):
        rows = [dict(id="C1", claim="`x` does a thing. More."), dict(id="C2", claim="`y` does another. More.")]
        sd.attach_plain(rows, self.write('{"C1": "Written for a reader."}'))
        self.assertEqual((rows[0]["plain"], rows[0]["plain_source"]), ("Written for a reader.", "written"))
        self.assertEqual((rows[1]["plain"], rows[1]["plain_source"]), ("y does another.", "first sentence"))

    def test_a_file_that_cannot_be_read_breaks_nothing(self):
        for text in ("not json", "[1]", '{"C1": 3}', '{"C1": "  "}'):
            rows = [dict(id="C1", claim="It works. More.")]
            sd.attach_plain(rows, self.write(text))
            self.assertEqual(rows[0]["plain"], "It works.", text)
        rows = [dict(id="C1", claim="It works.")]
        sd.attach_plain(rows, os.path.join(HERE, "no-such-file.json"))
        self.assertEqual(rows[0]["plain_source"], "first sentence")

    def test_each_written_sentence_is_one_short_plain_sentence_of_a_real_criterion(self):
        with open(self.FILE, encoding="utf-8") as f:
            written = json.load(f)
        specs = ""
        for name in sorted(os.listdir(os.path.join(HERE, "..", "..", "specs"))):
            if re.match(r"day-\d+.*\.md$", name):
                with open(os.path.join(HERE, "..", "..", "specs", name), encoding="utf-8") as f:
                    specs += f.read()
        self.assertGreaterEqual(len(written), 62)
        self.assertEqual([k for k in written if not re.search(rf"^- \[[ x]\] {re.escape(k)}\b", specs, re.M)], [])
        for cid, text in written.items():
            self.assertRegex(text, r"^[A-Z].*\.$", cid)
            self.assertLessEqual(len(text), 200, cid)
            self.assertNotIn("`", text, cid)
            self.assertNotRegex(text, r"\bC\d\d\.\d", cid)


class TestInventoryTest(unittest.TestCase):
    MODULE = ("import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        pass\n"
              "    def test_b(self):\n        text = 'def test_in_a_string(self): pass'\n    def helper(self):\n        pass\n"
              "def test_state():\n    pass\n")

    def inventory(self, paths):
        return {g["key"]: g for g in sd.test_inventory(paths, lambda path: self.MODULE)["groups"]}

    def test_each_file_counts_in_the_first_group_that_names_it(self):
        groups = self.inventory(["tests/test_live_cli.py", "dashboard/tests/test_dashboard_gap.py", "tests/test_once.py", "scripts/test_break.py"])
        self.assertEqual({k: g["tests"] for k, g in groups.items()}, dict(driver=2, live=2, gap=2, tooling=2))
        self.assertEqual({k: g["files"] for k, g in groups.items()}, dict(driver=1, live=1, gap=1, tooling=1))

    def test_a_scripts_test_is_tooling_in_its_folder_and_beside_the_scripts(self):
        # The scripts' tests sit in tooling/tests/<folder>/; two are held beside their scripts (tooling/README.md).
        groups = self.inventory(["tooling/tests/breaks/test_break.py", "tooling/start/test_setup_check.py", "tooling/tests/helper.py"])
        self.assertEqual((groups["tooling"]["files"], groups["tooling"]["tests"]), (2, 4))
        self.assertEqual(groups["driver"]["files"], 0)

    def test_the_guards_tests_in_their_folder_count_as_tooling(self):
        # The guards' tests sit in tooling/tests/guards/ since #337.
        groups = self.inventory(["tooling/tests/guards/test_step_guard.py"])
        self.assertEqual((groups["tooling"]["files"], groups["tooling"]["tests"]), (1, 2))

    def test_the_page_tests_in_their_folder_count_as_tooling(self):
        # The dashboard page's tests sit in dashboard/tests/dashboard_page/, run by dashboard/tests/test_dashboard_page.py.
        groups = self.inventory(["dashboard/tests/dashboard_page/test_page_cell.py", "dashboard/tests/dashboard_page/page_harness.py"])
        self.assertEqual((groups["tooling"]["files"], groups["tooling"]["tests"]), (1, 2))

    def test_the_drivers_tests_in_its_folder_count_as_driver_and_live(self):
        # The driver's tests sit in driver/tests/ (repository layout, PR 4).
        groups = self.inventory(["driver/tests/test_once.py", "driver/tests/test_live_cli.py", "driver/tests/fake_docker.py"])
        self.assertEqual({k: g["files"] for k, g in groups.items()}, dict(driver=1, live=1, gap=0, tooling=0))

    def test_only_a_test_method_of_a_class_counts(self):
        self.assertEqual(self.inventory(["tests/test_x.py"])["driver"]["tests"], 2)

    def test_files_that_are_not_tests_are_left_out_and_the_total_is_the_sum(self):
        out = sd.test_inventory(["tests/helpers.py", "tests/test_a.py", "scripts/test_b.py", "tooling/breaks/break.py"], lambda path: self.MODULE)
        self.assertEqual(out["total"], 4)

    def test_a_module_that_does_not_parse_is_named_not_counted_as_zero_silently(self):
        out = sd.test_inventory(["tests/test_bad.py"], lambda path: "def broken(:")
        self.assertEqual(out["total"], 0)
        self.assertEqual(out["unreadable"], ["tests/test_bad.py"])

    def test_every_group_says_when_it_runs(self):
        for g in sd.test_inventory([], lambda path: "")["groups"]:
            self.assertTrue(g["label"] and g["when"], g)


class UserStoriesTest(unittest.TestCase):
    KEYS = [a["key"] for a in sd.ABILITIES]
    TEMPLATE = ("As a [type of user], I want [goal or capability], so that [benefit or outcome]. "
                "Ability: [one of rehearse, stop, loop, park, recover, see, record]")

    def pr(self, number, body=None, branch="day-05/track-a", state="MERGED"):
        return dict(number=number, title=f"PR {number}", url=f"https://example.test/pull/{number}",
                    headRefName=branch, state=state, body=body, mergedAt="2026-11-01T10:00:00Z")

    def written(self, data):
        folder = tempfile.mkdtemp(prefix="user-stories-")
        self.addCleanup(shutil.rmtree, folder, True)
        path = os.path.join(folder, "user-stories.json")
        with open(path, "wb") as f:
            f.write(json.dumps(data).encode("utf-8"))
        return path

    def test_story_section_keeps_the_story_and_the_ability_line_and_drops_the_comment(self):
        body = ("## User story\n\n<!-- plain words only -->\nAs the maintainer, I want x,\nso that y.\n"
                "Ability: loop\n\n## What I built\n\nSomething else.\n")
        self.assertEqual(sd.story_section(body), "As the maintainer, I want x, so that y. Ability: loop")

    def test_story_section_is_empty_without_the_section(self):
        self.assertEqual(sd.story_section(""), "")
        self.assertEqual(sd.story_section("## What I built\n\nx\n"), "")

    def test_story_ability_reads_the_key_and_refuses_the_template_and_other_words(self):
        self.assertEqual(sd.story_ability("Ability: loop"), "loop")
        self.assertEqual(sd.story_ability("Ability: [stop]"), "stop")
        self.assertEqual(sd.story_ability("Ability: LOOP"), "loop")
        self.assertIsNone(sd.story_ability(self.TEMPLATE))
        self.assertIsNone(sd.story_ability("As the maintainer, I want x"))
        self.assertIsNone(sd.story_ability("Ability: flying"))

    def test_story_sentence_drops_the_ability_line_and_the_untouched_template(self):
        self.assertEqual(sd.story_sentence("As the maintainer, I want x, so that y. Ability: loop"),
                         "As the maintainer, I want x, so that y.")
        self.assertEqual(sd.story_sentence(self.TEMPLATE), "")

    def test_story_sentence_ends_where_a_size_of_change_paragraph_starts(self):
        # #54's story carried its "Size of change: an area branch ..." paragraph (#213, B5).
        self.assertEqual(sd.story_sentence("As me, I want x.\n\nSize of change: a rung."), "As me, I want x.")

    def test_story_reader_says_who_the_story_is_written_for(self):
        self.assertEqual(sd.story_reader("As the maintainer, I want x"), "desk")
        self.assertEqual(sd.story_reader("As the maintainer away from my desk, I want x"), "away")
        self.assertEqual(sd.story_reader("As someone reading the project's dashboard, I want x"), "reader")
        self.assertEqual(sd.story_reader("As the maintainer reading the dashboard on my phone, I want x"), "away")
        self.assertEqual(sd.story_reader("no clause here"), "desk")

    def test_user_stories_takes_the_body_then_the_file_and_names_what_is_missing(self):
        prs = [
            self.pr(1, "## User story\n\nAs the maintainer, I want x, so that y.\nAbility: loop\n\n## What I built\n"),
            self.pr(2, "## What I built\n"),
            self.pr(3, "## What I built\n"),
            self.pr(4, "## User story\n\nAs the maintainer, I want z.\nAbility: see\n", state="OPEN"),
        ]
        path = self.written({"2": dict(ability="see", story="As the maintainer, I want w, so that v.")})
        data = sd.user_stories(prs, path)
        self.assertEqual([r["number"] for r in data["stories"]], [1, 2, 3])
        first, second, third = data["stories"]
        self.assertEqual((first["story_source"], first["ability_source"]), ("pr", "pr"))
        self.assertEqual((second["story_source"], second["ability_source"]), ("written", "written"))
        self.assertEqual((second["story"], second["ability"]), ("As the maintainer, I want w, so that v.", "see"))
        self.assertEqual((third["story"], third["ability"]), ("", None))
        self.assertEqual((first["day"], first["date"]), (5, "2026-11-01"))
        self.assertEqual([a["key"] for a in data["abilities"]], self.KEYS)
        self.assertEqual(len(data["problems"]), 2)
        self.assertTrue(all(p.startswith("#3 ") for p in data["problems"]))

    def test_user_stories_gives_area_work_no_day_and_a_pr_with_no_branch_does_not_crash(self):
        prs = [self.pr(6, "## User story\n\nAs the maintainer, I want q.\nAbility: see\n", branch="specs/status-day-05"),
               dict(number=7, title="PR 7", url="https://example.test/pull/7", state="MERGED", body=None, mergedAt="2026-11-01T10:00:00Z")]
        data = sd.user_stories(prs, self.written({}))
        self.assertEqual([(r["number"], r["day"]) for r in data["stories"]], [(6, None), (7, None)])

    def test_user_stories_falls_back_as_if_empty_on_a_missing_or_unreadable_file(self):
        prs = [self.pr(1, "## User story\n\nAs the maintainer, I want x, so that y.\nAbility: loop\n")]
        folder = tempfile.mkdtemp(prefix="user-stories-")
        self.addCleanup(shutil.rmtree, folder, True)
        bad = os.path.join(folder, "bad.json")
        with open(bad, "wb") as f:
            f.write(b"not json")
        for path in (os.path.join(folder, "missing.json"), bad):
            data = sd.user_stories(prs, path)
            self.assertEqual([(r["number"], r["ability"]) for r in data["stories"]], [(1, "loop")])

    def test_the_template_lists_the_abilities_in_the_same_order(self):
        with open(os.path.join(HERE, "..", "..", ".github", "pull_request_template.md"), encoding="utf-8") as f:
            line = re.search(r"^Ability: \[one of ([^\]]*)\]$", f.read(), re.M)
        self.assertIsNotNone(line)
        self.assertEqual(line.group(1).split(", "), self.KEYS)

    def test_the_backfill_names_known_abilities_and_a_story_for_each_of_1_to_29(self):
        with open(os.path.join(HERE, "..", "page", "user-stories.json"), encoding="utf-8") as f:
            data = json.load(f)
        numbers = [k for k in data if k != "_about"]
        for k in numbers:
            self.assertRegex(k, r"^[1-9][0-9]*$")
            self.assertIn(data[k]["ability"], self.KEYS)
        for n in range(1, 30):
            if str(n) in data:
                self.assertTrue(data[str(n)].get("story", "").strip(), n)
        self.assertEqual(sum(1 for k in numbers if data[k].get("story")), 29)


class PromiseAbilitiesTest(unittest.TestCase):
    STORIES = [dict(number=13, ability="stop"), dict(number=16, ability="stop"),
               dict(number=18, ability="rehearse"), dict(number=5, ability="rehearse"),
               dict(number=28, ability="loop"), dict(number=22, ability="loop"),
               dict(number=29, ability="stop"), dict(number=40, ability=None)]

    def abilities(self, prs):
        index = [dict(id="C1", prs=prs)]
        sd.attach_abilities(index, self.STORIES)
        return index[0]["abilities"]

    def test_a_promise_takes_the_ability_most_of_its_pull_requests_grew(self):
        self.assertEqual(self.abilities([13, 16, 18]), ["stop", "rehearse"])
        self.assertEqual(self.abilities([5, 13, 16]), ["stop", "rehearse"])

    def test_a_tie_goes_to_the_pull_request_cited_first(self):
        self.assertEqual(self.abilities([5, 28]), ["rehearse", "loop"])
        self.assertEqual(self.abilities([22, 29]), ["loop", "stop"])

    def test_a_promise_citing_no_pull_request_with_an_ability_has_none(self):
        self.assertEqual(self.abilities([]), [])
        self.assertEqual(self.abilities([40]), [])
        self.assertEqual(self.abilities([999]), [])
        self.assertEqual(self.abilities([40, 28]), ["loop"])


if __name__ == "__main__":
    unittest.main()
