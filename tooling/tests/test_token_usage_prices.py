"""token-usage.py prices each model a session ran on: a model with no row costs 0 on the dashboard.

    python tooling/tests/test_token_usage_prices.py
"""

import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, os.pardir, "token-usage.py")


def load():
    spec = importlib.util.spec_from_file_location("token_usage", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tu = load()


class PricesTest(unittest.TestCase):
    def test_opus_5_6_costs_what_its_session_reported(self):
        # One reply of a real session, and the dollars its own costBasis "list" figure gave.
        usage = {
            "input_tokens": 4,
            "cache_creation_input_tokens": 22934,
            "cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": 22934},
            "cache_read_input_tokens": 21742,
            "output_tokens": 230,
        }
        self.assertAlmostEqual(
            tu.cost("claude-opus-5-6", usage), 0.1924364, places=7,
            msg="claude-opus-5-6 is not priced as its session reported",
        )


if __name__ == "__main__":
    unittest.main()
