"""The dashboard page: what each of its graphs draws and says, and what the page file must hold.

docs/dashboard/dashboard.js keeps its reading of the data in model(), which touches no document, so
these tests run it in node on small made-up data and compare what comes out. The page itself is
booted on a document that accepts anything, to see that drawing does not throw. Needs node.

The tests live in scripts/tests/dashboard_page/, one file per part of the page, with the harnesses
they share in page_harness.py. This file stays at this path and runs them all: Day 14's break record
runs it by this module name (C14.9), and scripts/tests/test_demo_data.py uses its harnesses.

    python scripts/test_dashboard_page.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests", "dashboard_page"))
from page_harness import boot, model, sd  # noqa: E402, F401  (scripts/tests/test_demo_data.py reads them here)
from test_page_model import ModelTest, BootTest  # noqa: E402, F401
from test_page_draw_theme import DrawTest, ThemeTest  # noqa: E402, F401
from test_page_gel_protein import GelAndProteinPageTest  # noqa: E402, F401
from test_page_costs_rings import CostAndRingsPageTest  # noqa: E402, F401
from test_page_actogram import ActogramPageTest  # noqa: E402, F401
from test_page_one_day import OneDayPageTest  # noqa: E402, F401
from test_page_rewrites import RewritesPageTest  # noqa: E402, F401
from test_page_cell import CellPageTest, ImmunityLinksTest, ViewSwitchTest, PlainCellTest  # noqa: E402, F401
from test_page_files import PageFilesTest  # noqa: E402, F401

if __name__ == "__main__":
    unittest.main()
