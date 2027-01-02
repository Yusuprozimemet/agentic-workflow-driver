"""The driver's config, the JSON file run-steps.py reads for the project when --project is not given.
load() checks the whole file and returns every problem as one line, so a person fixes them in one
pass. The optional container_image and container_secrets come as a pair, and a session's container
needs both. The optional stale_minutes, a number above 0 (10 when absent), is how long a session may
go without an event before the run's issue says so. The optional review, true or false, turns the
reviewer on; absent is off. The optional level, 1, 2 or 3, is 1 when absent. The optional waived_checks, a
list of the kit's check names each once, is [] when absent. The optional waive_earned_counts, true or
false, is false when absent. The optional resume_after_restart, true or false, is false when absent: a
pull request found open at a start parks on a red check or a blocker. The optional merge_oversized, true or false, and merge_protected, a list of
files, are false and [] when absent; at level 2 or 3 they lift the park on Oversized: and on the files
listed, and a folder or plan.md in the list is refused. The optional telegram, an absolute path to
the bot's file (its token and chat id), must name a file that exists. The optional
container_review_secrets, with container_image only, is the reviewer's own secrets file: an absolute
path, not the step's container_secrets. Plain stdlib: the file is read
as UTF-8 bytes, and a problem is never raised."""

import json
import os
import posixpath
from pathlib import Path

from driver.github import KIT_CHECKS


def is_path(value):
    return isinstance(value, str) and value != ""


def is_paths(value):
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def is_budget(value):
    # bool is an int in Python, but a true budget is not a number: reject it by type first.
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def is_steps(value):
    # A float such as 2.0 is rejected: the driver counts steps, and a count is a whole number.
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def is_abs_path(value):
    return isinstance(value, str) and os.path.isabs(value)


def same_file(one, other):
    # Two paths to the same file, as the host resolves them.
    return os.path.normcase(os.path.realpath(one)) == os.path.normcase(os.path.realpath(other))


def is_level(value):
    # 2.0 equals 2 and True equals 1 in Python: a level is the int 1, 2 or 3, so the type is tested first.
    return isinstance(value, int) and not isinstance(value, bool) and value in (1, 2, 3)


def is_waived(value):
    # A list of distinct names, each one of the kit's checks; the names are tested before the set, so
    # an unhashable item is refused and not raised.
    return (
        isinstance(value, list)
        and all(item in KIT_CHECKS for item in value)
        and len(set(value)) == len(value)
    )


def review_secrets(path, config):
    # The reviewer's own secrets file, optional: a file of its own, for a token that cannot push. At
    # most one line, in this order.
    if "container_review_secrets" not in config:
        return []
    review, step = config["container_review_secrets"], config.get("container_secrets")
    if "container_image" not in config:
        return [f"cannot start: {path} has container_review_secrets but no container_image"]
    if not is_abs_path(review):
        return [f"cannot start: {path}'s container_review_secrets must be an absolute path"]
    if isinstance(step, str) and same_file(review, step):
        line = f"cannot start: {path}'s container_review_secrets must not be the step's container_secrets"
        return [line]
    return []


def is_protected(path, config, entries):
    # A list of files, each once, as git writes a path: relative, with / and nothing to normalise. The
    # types are tested before the set, so an unhashable item is refused and not raised. Matching is by the
    # exact path, so a folder would lift nothing: one in the project on disk is refused too, when project
    # can be read.
    if not isinstance(entries, list) or not all(is_path(entry) for entry in entries):
        return False
    for entry in entries:
        if "\\" in entry or entry.startswith(("/", "../")) or entry in (".", "..", "plan.md"):
            return False
        if posixpath.normpath(entry) != entry:
            return False
        project = config.get("project")
        if is_path(project) and os.path.isdir(os.path.join(os.path.dirname(path), project, entry)):
            return False
    return len(set(entries)) == len(entries)


def merge_lines(path, config):
    # The two merge settings, optional: at most one line per key, merge_oversized first.
    lines = []
    if "merge_oversized" in config and not isinstance(config["merge_oversized"], bool):
        lines.append(f"cannot start: {path}'s merge_oversized must be true or false")
    if "merge_protected" in config and not is_protected(path, config, config["merge_protected"]):
        lines.append(
            f"cannot start: {path}'s merge_protected must be a list of files, each once and as git "
            "writes its path: no folder, no plan.md"
        )
    return lines


def problems(path, config):
    # One line per key, in this order. A key that is absent is reported as missing, not as the
    # wrong type, so each line says what to add or what to change.
    rules = [
        ("project", is_path, f"cannot start: {path}'s project must be a path"),
        ("human_only", is_paths, f"cannot start: {path}'s human_only must be a list of paths"),
        ("budget_usd", is_budget, f"cannot start: {path}'s budget_usd must be a number above 0"),
        (
            "steps_per_night",
            is_steps,
            f"cannot start: {path}'s steps_per_night must be an integer of 1 or more",
        ),
    ]
    lines = []
    for key, ok, message in rules:
        if key not in config:
            lines.append(f"cannot start: {path} has no {key}")
        elif not ok(config[key]):
            lines.append(message)
    # The container keys are optional and come as a pair; each one present is checked for its type.
    image = "container_image" in config
    secrets = "container_secrets" in config
    if image and not secrets:
        lines.append(f"cannot start: {path} has container_image but no container_secrets")
    if secrets and not image:
        lines.append(f"cannot start: {path} has container_secrets but no container_image")
    if image and not is_path(config["container_image"]):
        lines.append(f"cannot start: {path}'s container_image must be an image name")
    if secrets and not is_abs_path(config["container_secrets"]):
        lines.append(f"cannot start: {path}'s container_secrets must be an absolute path")
    lines += review_secrets(path, config)
    # Absent is no bot: nothing reads one and nothing changes.
    bot = config.get("telegram")
    if "telegram" in config and not is_abs_path(bot):
        lines.append(f"cannot start: {path}'s telegram must be an absolute path")
    elif "telegram" in config and not os.path.isfile(bot):
        lines.append(f"cannot start: {path}'s telegram names no file")
    # Absent is fine: the driver then uses 10 minutes, as once.run sets it.
    if "stale_minutes" in config and not is_budget(config["stale_minutes"]):
        lines.append(f"cannot start: {path}'s stale_minutes must be a number above 0")
    # Absent is off: the reviewer runs only when driver.json says true.
    if "review" in config and not isinstance(config["review"], bool):
        lines.append(f"cannot start: {path}'s review must be true or false")
    # Absent is false: level 2 and 3 start and merge only on the counts they earned.
    if "waive_earned_counts" in config and not isinstance(config["waive_earned_counts"], bool):
        lines.append(f"cannot start: {path}'s waive_earned_counts must be true or false")
    # Absent is false: a pull request found open at a start has no session to fix it.
    if "resume_after_restart" in config and not isinstance(config["resume_after_restart"], bool):
        lines.append(f"cannot start: {path}'s resume_after_restart must be true or false")
    # Absent is 1, so the driver runs as it did before the key existed. The level in force may be lower:
    # switchlog.in_force reads it.
    if "level" in config and not is_level(config["level"]):
        lines.append(f"cannot start: {path}'s level must be 1, 2 or 3")
    # Absent is []: no check is waived, and level 2 needs all nine.
    if "waived_checks" in config and not is_waived(config["waived_checks"]):
        lines.append(
            f"cannot start: {path}'s waived_checks must be a list of the kit's check names, each once"
        )
    lines += merge_lines(path, config)
    return lines


def load(path: Path) -> tuple[dict | None, list[str]]:
    # The path is printed as it was given, not resolved, so the person sees the name they typed.
    try:
        config = json.loads(path.read_bytes())
    except FileNotFoundError:
        return None, [f"cannot start: no --project, and no config at {path}"]
    except (OSError, ValueError):
        return None, [f"cannot start: {path} is not a JSON object"]
    if not isinstance(config, dict):
        return None, [f"cannot start: {path} is not a JSON object"]
    lines = problems(path, config)
    if lines:
        return None, lines
    # A relative project is relative to the config's own folder, so the config works from any cwd.
    project = (path.parent / config["project"]).resolve()
    return {**config, "project": project}, []
