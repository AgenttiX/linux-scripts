"""Tests for ./agx_scripts/testing/stability.py."""

import contextlib
import io
import unittest
from unittest import mock

import pytest

from agx_scripts.testing import stability


class StabilityTestTestCase(unittest.TestCase):
    """Tests for the stability testing script. No commands are run."""

    def setUp(self) -> None:
        """Mock running the commands."""
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(mock.patch.object(stability, "alert_if_root"))
        self.enterContext(mock.patch.object(stability.apt, "install"))
        self.enterContext(mock.patch.object(stability, "read_meminfo", return_value={"MemFree": 4 * 1024**3}))
        self.run_interactive: mock.MagicMock = self.enterContext(
            mock.patch.object(stability, "run_interactive", return_value=0))

    def test_main(self) -> None:
        """Memtester is run as root with half of the free RAM."""
        stability.main([])
        assert self.run_interactive.call_args_list[0].args[0][0] == "stress-ng"
        assert self.run_interactive.call_args_list[1] == mock.call(
            ["memtester", "2048M", "10"], check=False, sudo=True)

    def test_main_fails(self) -> None:
        """Memtester is run and the failure is reported even if stress-ng fails."""
        self.run_interactive.side_effect = [2, 0]
        with pytest.raises(SystemExit, match=r"^Failed tests: stress-ng$"):
            stability.main([])
        assert self.run_interactive.call_count == 2
