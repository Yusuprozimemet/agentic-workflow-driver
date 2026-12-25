"""Warn, and never fail, when a pull request removes a test or an assert from a test file on the base.

invariants.py refuses a drop in the test count, a net count: a test deleted while another is added
passes it, and so does a test that lost its asserts. This names them. A test file is a path
matching TEST_FILE, fixed here and not read from the project file: the way to remove tests on
purpose takes the `test_count` rule out first, and this warning must still speak then. Each
outermost function of a changed test file, where the branch left the base, is compared with the
head: a function gone from its file is looked for among the head's new functions, by its qualified
name, then its last name, then its body, so a move or a rename passes; a test only as a test,
since one renamed `skip_test_x` never runs. A test not found is named
removed; any function with fewer asserts, found or not, is named with its counts. An assert is an
`assert`, a call of `assert*`, `fail` or `raises`, or a bare, `self.` or `cls.` call of a
helper that holds one of those: a function that is no test, in any compared file. One line a file, an annotation on GitHub.

What it does not see: an assert made weaker but still there, a test skipped, or hidden by a second
one of its name in its class, a call to a helper that asserts only through another or that no
compared file defines, a test deleted while a test of the same last name or the same body is added
in any test file. Asserts moved into a helper are reported though
nothing was lost.

    python tooling/gates/lost-asserts.py <base> <head>
"""
import ast
import os
import re
import subprocess
import sys

TEST_FILE = re.compile(r"(^|/)test_[^/]*\.py$")
OLD_SIDE, NEW_SIDE = set("MTDR"), set("ACMTR")
BLOCKS = (ast.If, ast.Try) + ((ast.TryStar,) if hasattr(ast, "TryStar") else ())
TITLE = "A test or an assert was removed"


class GitError(Exception):
    pass


def git(*args):
    proc = subprocess.run(["git", *args], capture_output=True)
    if proc.returncode:
        raise GitError(proc.stderr.decode("utf-8", "replace"))
    return proc.stdout


def changed(fork, head):
    """(old path or None, new path or None) of each changed test file, from git's NUL-split diff."""
    fields = git("diff", "--name-status", "-M", "-l0", "-z", fork, head).decode("utf-8").split("\0")
    pairs, i = [], 0
    while i < len(fields) and fields[i]:
        status = fields[i][0]
        if status in "RC":
            old, new, i = fields[i + 1], fields[i + 2], i + 3
        else:
            old = new = fields[i + 1]
            i += 2
        old = old if status in OLD_SIDE and TEST_FILE.search(old) else None
        new = new if status in NEW_SIDE and TEST_FILE.search(new) else None
        if old or new:
            pairs.append((old, new))
    return pairs


def outermost(tree):
    """(qualified name, node) of each outermost function: in a class or an if/try block, not in a function."""
    def walk(body, prefix):
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield prefix + node.name, node
            elif isinstance(node, ast.ClassDef):
                yield from walk(node.body, f"{prefix}{node.name}.")
            elif isinstance(node, BLOCKS):
                for part in ("body", "orelse", "finalbody"):
                    yield from walk(getattr(node, part, []), prefix)
                for handler in getattr(node, "handlers", []):
                    yield from walk(handler.body, prefix)
    return walk(tree.body, "")


def called(node):
    if not isinstance(node, ast.Call):
        return None
    f = node.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None


def direct(node):
    """Whether a node asserts by itself: an `assert`, or a call of assert*, fail or raises."""
    name = called(node)
    return isinstance(node, ast.Assert) or bool(name and (name.startswith("assert") or name in ("fail", "raises")))


def helped(node, helpers):
    """Whether a node calls a helper: by its bare name or on self or cls, so `json.load` is not a helper `load`."""
    if called(node) not in helpers:
        return False
    on = node.func.value if isinstance(node.func, ast.Attribute) else None
    return on is None or isinstance(on, ast.Name) and on.id in ("self", "cls")


def is_test(name):
    return name.rsplit(".", 1)[-1].startswith("test")


def nodes(fn):
    # Decorators are not part of the body.
    return [n for stmt in fn.body for n in ast.walk(stmt)]


def functions(tree, helpers):
    """Qualified name -> (asserts, body); the last of two of one name wins, as in Python."""
    found = {}
    for name, fn in outermost(tree):
        inside = nodes(fn)
        count = sum(direct(n) or helped(n, helpers) for n in inside)
        found[name] = (count, ast.dump(ast.Module(body=fn.body, type_ignores=[])))
    return found


def parse(rev, path):
    try:
        return ast.parse(git("show", f"{rev}:{path}"))
    except (SyntaxError, ValueError):
        return None


def plural(n):
    return f"{n} assert{'s' * (n != 1)}"


def losses(fork, head):
    """{old path: [loss, ...]}, and the count of old-side test files compared."""
    files, broken = [], {}
    for old, new in changed(fork, head):
        before = parse(fork, old) if old else None
        after = parse(head, new) if new else None
        if (old and before is None) or (new and after is None):
            broken[old or new] = ["cannot be parsed, not compared"]
        else:
            files.append((old, new, before, after))
    # A helper is the last name of a function that is no test and asserts by itself, on either side.
    helpers = {name.rsplit(".", 1)[-1] for _, _, *trees in files for tree in trees if tree
               for name, fn in outermost(tree)
               if not is_test(name) and any(direct(n) for n in nodes(fn))}
    found, pending, fresh = {}, [], []
    for old, new, before, after in files:
        was = functions(before, helpers) if before else {}
        now = functions(after, helpers) if after else {}
        fresh += [(new, name, *now[name]) for name in now if name not in was]
        for order, (name, (count, body)) in enumerate(was.items()):
            if name in now:
                if now[name][0] < count:
                    found.setdefault(old, []).append((order, f"{name} had {plural(count)}, now {now[name][0]}"))
            else:
                pending.append((old, name, count, body, order))
    pending.sort(key=lambda p: (p[0], p[1]))
    fresh.sort(key=lambda f: (f[0], f[1]))
    keys = (lambda name, body: name, lambda name, body: name.rsplit(".", 1)[-1], lambda name, body: body)
    for key in keys:
        left = []
        for old, name, count, body, order in pending:
            match = next((f for f in fresh if key(f[1], f[3]) == key(name, body)
                          and (is_test(f[1]) or not is_test(name))), None)
            if match is None:
                left.append((old, name, count, body, order))
                continue
            fresh.remove(match)
            if match[2] < count:
                found.setdefault(old, []).append((order, f"{name} had {plural(count)}, now {match[2]}"))
        pending = left
    for old, name, count, body, order in pending:
        if is_test(name):
            found.setdefault(old, []).append((order, f"{name} removed" + (f" ({plural(count)})" if count else "")))
        elif count:
            found.setdefault(old, []).append((order, f"{name} removed ({plural(count)})"))
    found = {path: [loss for _, loss in sorted(items)] for path, items in found.items()}
    return {**found, **broken}, sum(1 for old, _, _, _ in files if old)


def escape(text, path=False):
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return text.replace(":", "%3A").replace(",", "%2C") if path else text


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):  # a path named in the report may be non-ASCII; Windows pipes cp1252
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) != 2:
        print("usage: python tooling/gates/lost-asserts.py <base> <head>", file=sys.stderr)
        return 2
    base, head = argv
    try:
        # Where the branch left the base: what the base gained since is not the branch's.
        fork = git("merge-base", base, head).decode("utf-8").strip()
        lost, compared = losses(fork, head)
    except GitError as e:
        print(e, file=sys.stderr)
        return 2
    github = os.environ.get("GITHUB_ACTIONS") == "true"
    for path in sorted(lost):
        # One annotation a file: GitHub shows ten a step.
        text = "; ".join(lost[path])
        print(f"::warning file={escape(path, True)},title={escape(TITLE)}::{escape(text)}" if github
              else f"WARN {path}: {text}")
    if not lost:
        print(f"OK: no test and no assert was removed ({compared} changed test file{'s' * (compared != 1)} compared).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
