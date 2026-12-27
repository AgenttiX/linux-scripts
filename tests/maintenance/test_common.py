"""Tests for ./agx_scripts/maintenance/common.py."""

import unittest

from agx_scripts.maintenance import common


class CommonTestCase(unittest.TestCase):
    """Tests for the shared code."""

    def test_run_steps(self) -> None:
        """Check that the steps are run in order."""
        calls: list[int] = []
        common.run_steps([lambda: calls.append(1), lambda: calls.append(2)])
        assert calls == [1, 2]
