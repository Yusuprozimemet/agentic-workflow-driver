"""A scratch probe, never merged: one failing test, to see CI's required "Tests" check go red."""

import unittest


class ScratchRedTest(unittest.TestCase):
    def test_fails_on_purpose(self):
        self.fail("scratch probe: this test fails on purpose, to show the Tests check red")


if __name__ == "__main__":
    unittest.main()
