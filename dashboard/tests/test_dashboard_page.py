"""The dashboard page: what each of its graphs draws and says, and what the page file must hold.

docs/dashboard/dashboard.js keeps its reading of the data in model(), which touches no document, so
these tests run it in node on small made-up data and compare what comes out. The page itself is
booted on a document that accepts anything, to see that drawing does not throw. Needs node.

The tests live in dashboard/tests/dashboard_page/, one file per part of the page, with the harnesses
they share in page_harness.py. This file stays at this path and runs them all: Day 14's break record
runs it by this module name (C14.9), and dashboard/tests/test_demo_data.py uses its harnesses.

    python dashboard/tests/test_dashboard_page.py
"""
import importlib.util
import os
import re
import sys
import unittest

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard_page")
sys.path.insert(0, FOLDER)
from page_harness import boot, model, sd  # noqa: E402, F401  (dashboard/tests/test_demo_data.py reads them here)


def page_tests(folder=FOLDER):
    """{name: class} for every unittest.TestCase class the test_page_*.py files in folder define, so a class or
    a file added there runs without an edit here: CI's loop over tooling/tests/test_*.py does not reach them."""
    found = {}
    for name in sorted(os.listdir(folder)):
        if not re.fullmatch(r"test_page_\w+\.py", name):
            continue
        spec = importlib.util.spec_from_file_location(name[:-3], os.path.join(folder, name))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for key, value in vars(module).items():
            if isinstance(value, type) and issubclass(value, unittest.TestCase) and value.__module__ == module.__name__:
                found[key] = value
    return found


globals().update(page_tests())

if __name__ == "__main__":
    unittest.main()
