"""The dashboard's tests, run with `python -m unittest discover -s dashboard/tests -t .`.

The tests that came from tooling/tests/ import each other by bare name (`import test_spec_drift`), as
they did when each ran as a script from its own folder: that folder goes on the path here.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
