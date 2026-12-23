"""Check that no file or function grows past its size limit, and that the list of today's exceptions only shrinks.

A file of code (.py, .js, .css, .html) that git tracks or would add holds 400 lines at most; a test
file (a `tests` folder in its path, or a name that starts with `test_`) and the dashboard's page
800. A Python function, tests included, holds 60, from its `def` to its last line, decorators out;
a nested function counts in its parent and on its own. Its key is `<path>::<Class.outer.name>`;
two with one key (none today) keep the larger. JavaScript functions are not measured.

What is over its limit today is listed in tooling/gates/code-size.json, and the list can only
shrink. An entry may not grow, and a new one is refused unless it moved: the list held an entry of
the same name (a file's basename, a function's last name) that is gone from the tree and no
smaller. Each gone entry covers one move, so deleting one `main` leaves a place for another no
bigger: the list never grows, but may swap. A listed file or function given a new name is refused
on purpose: keep the name, or bring it under the limit. So is one moved while a wrapper of its name
stays at the old place, and the revert of a merged shrink. A list smaller than the tree or holding
what is gone fails until `--update` rewrites it, so it keeps no room to grow back; with --base, the
list is held to the base's by the same rule, so an entry raised or added by hand is refused.
A .py file under driver/ may not import dashboard/ or tooling/ code, by package or by the bare
name of one of their scripts; loading a script by its path (spec_from_file_location) is allowed.

GitHub does not require a branch to be up to date, so two green pull requests can together take a
file over its limit on main; the next pull request then shrinks it.
Prints one line per problem and exits 1 on any; exits 2 when git cannot answer (an unknown --base).
Usage: python tooling/gates/code-size.py [--base REF] [--update] [--root DIR]
"""

import argparse
import ast
import json
import subprocess
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIST = "tooling/gates/code-size.json"
CODE = (".py", ".js", ".css", ".html")
FILE_LIMIT, TEST_LIMIT, FUNCTION_LIMIT = 400, 800, 60
LAYERS = ("dashboard", "tooling")
KINDS = ("files", "functions")
RESTORE = f"restore it with git checkout main -- {LIST}"
MISSING = f"{LIST} is missing: {RESTORE}"
UNREADABLE = f"{LIST} is not JSON (a merge conflict?): {RESTORE}, then run --update"


class GitError(Exception):
    pass


def git(root, *args):
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if proc.returncode:
        raise GitError(f"git {' '.join(args)}: {proc.stderr.decode(errors='replace').strip()}")
    return proc.stdout


def limit(path):
    """The most lines the file at this repository path may hold."""
    parts = path.split("/")
    if "tests" in parts[:-1] or parts[-1].startswith("test_") or path == "dashboard/page/index.html":
        return TEST_LIMIT
    return FILE_LIMIT


def functions(tree, path):
    """{key: lines} of every def and async def in the module."""
    found = {}

    def walk(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if not isinstance(child, ast.ClassDef):
                    key = f"{path}::{prefix}{child.name}"
                    found[key] = max(found.get(key, 0), child.end_lineno - child.lineno + 1)
                walk(child, f"{prefix}{child.name}.")
            else:
                walk(child, prefix)

    walk(tree, "")
    return found


def imports(tree, foreign):
    """(line, name) of each import of a module that is not the driver's."""
    found = []
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module]
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
            called = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
            if called in ("import_module", "__import__") and isinstance(node.args[0].value, str):
                names = [node.args[0].value]
        found += [(node.lineno, name) for name in names if name.split(".")[0] in foreign]
    return sorted(found)


def measure(root):
    """(files, functions, problems): the lines of each file and function in the tree."""
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").decode("utf-8")
    paths = sorted({p for p in listed.split("\0") if p.endswith(CODE) and (root / p).is_file()})
    # The dashboard's scripts import each other by bare name, on sys.path.
    foreign = {Path(p).stem for p in paths if p.endswith(".py") and p.split("/")[0] in LAYERS}
    # A script named as a standard module (none today) does not make that module foreign.
    foreign = foreign - {"__init__"} - sys.stdlib_module_names | set(LAYERS)
    files, funcs, problems = {}, {}, []
    for path in paths:
        data = (root / path).read_bytes()
        files[path] = len(data.splitlines())
        if not path.endswith(".py"):
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                tree = ast.parse(data, path)
        except (SyntaxError, ValueError):
            problems.append(f"{path}: does not parse, so its functions are not measured")
            continue
        for key, lines in functions(tree, path).items():
            funcs[key] = max(funcs.get(key, 0), lines)
        if path.startswith("driver/"):
            problems += [f"{path}:{line}: imports {name}, which is not the driver's" for line, name in imports(tree, foreign)]
    return files, funcs, problems


def name(key):
    return key.split("::")[1].split(".")[-1] if "::" in key else key.rsplit("/", 1)[-1]


def refused(new, old, exists):
    """[(key, lines, what old allows or None)] of the entries of new that old does not allow."""
    # A gone entry is a place for one moved entry of its name, no bigger: smallest first, each
    # given the smallest place that fits, so two moved `main`s do not take each other's place.
    free = sorted((lines, key) for key, lines in old.items() if key not in exists and key not in new)
    out = []
    for key, lines in sorted(new.items(), key=lambda entry: (entry[1], entry[0])):
        if key in old:
            if lines > old[key]:
                out.append((key, lines, old[key]))
            continue
        fit = next((i for i, (room, gone) in enumerate(free) if room >= lines and name(gone) == name(key)), None)
        if fit is None:
            out.append((key, lines, None))
        else:
            free.pop(fit)
    return sorted(out)


def write_list(path, over):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(over, indent=2, sort_keys=True) + "\n").encode("utf-8"))


def check(root, base, update):
    files, funcs, problems = measure(root)
    over = {"files": {k: n for k, n in files.items() if n > limit(k)},
            "functions": {k: n for k, n in funcs.items() if n > FUNCTION_LIMIT}}
    exists = {"files": set(files), "functions": set(funcs)}
    counts = f"{len(over['files'])} files and {len(over['functions'])} functions"
    path = root / LIST
    # Its functions would drop off a list written now, and be refused as new once it parses again.
    unread = [p for p in problems if "does not parse" in p]
    if update and unread:
        print("\n".join(unread))
        return 1
    if not path.is_file():
        if update and not git(root, "ls-tree", "HEAD", "--", LIST).strip():
            write_list(path, over)
            print(f"wrote {LIST}: {counts}")
            return 0
        print(MISSING)
        return 1
    try:
        raw = json.loads(path.read_bytes())
    except ValueError:
        print(UNREADABLE)
        return 1
    listed = {kind: raw.get(kind, {}) for kind in KINDS}
    grown = [f"{key}: {lines} lines, " + (f"the list allows {was}" if was is not None else
                                          f"the limit is {limit(key) if kind == 'files' else FUNCTION_LIMIT}")
             for kind in KINDS for key, lines, was in refused(over[kind], listed[kind], exists[kind])]
    if update:
        if grown:
            print("\n".join(grown))
            return 1
        write_list(path, over)
        print(f"wrote {LIST}: {counts}")
        return 0
    problems += grown
    if not grown and listed != over:
        stale = sorted(k for kind in KINDS for k in set(listed[kind]) | set(over[kind]) if listed[kind].get(k) != over[kind].get(k))
        problems.append(f"the list differs from the tree ({', '.join(stale)}): run python tooling/gates/code-size.py --update")
    if base:
        merge_base = git(root, "merge-base", base, "HEAD").decode().strip()
        if not git(root, "ls-tree", merge_base, "--", LIST).strip():
            print(f"no {LIST} at the base: the list is not compared with it")
        else:
            old = json.loads(git(root, "show", f"{merge_base}:{LIST}"))
            problems += [f"{key}: {lines} lines, " + (f"the list at the base allows {was}" if was is not None else
                                                      "not on the list at the base")
                         for kind in KINDS for key, lines, was in refused(listed[kind], old.get(kind, {}), exists[kind])]
    if problems:
        print("\n".join(problems))
        return 1
    print(f"{counts} over their limit, all on the list")
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", help="compare the list with the list at the merge base of this ref and HEAD")
    ap.add_argument("--update", action="store_true", help="rewrite the list from the tree, when nothing grew")
    ap.add_argument("--root", default=str(ROOT), help="the repository (default: this one)")
    a = ap.parse_args(argv)
    try:
        return check(Path(a.root), a.base, a.update)
    except GitError as e:
        print(f"code-size.py: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
