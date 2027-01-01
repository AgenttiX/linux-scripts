"""Tests for ./agx_scripts/ipmi/fix_fans.py."""

import contextlib
import io
import os
import unittest
from unittest import mock

import pytest

from agx_scripts.ipmi import fix_fans

SENSORS = [
    "CPU Temp         | 41.000     | degrees C  | ok    | 0.000     | 0.000     | 0.000     | 90.000",
    "FAN1             | 1200.000   | RPM        | ok    | 300.000   | 500.000   | 700.000   | 25300.000",
    "FANA             | na         |            | na    | na        | na        | na        | na",
]


class FixFansTestCase(unittest.TestCase):
    """Tests for setting the fan thresholds. No IPMI commands are run."""

    def setUp(self) -> None:
        """Mock the user and the commands."""
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.geteuid: mock.MagicMock = self.enterContext(mock.patch.object(os, "geteuid", return_value=0))
        self.enterContext(mock.patch.object(fix_fans, "command_exists", return_value=True))
        self.run_command: mock.MagicMock = self.enterContext(
            mock.patch.object(fix_fans, "run", return_value=(0, SENSORS)))

    def test_main(self) -> None:
        """Check that the thresholds are set only for the fans."""
        fix_fans.main()
        assert self.run_command.call_args_list[1:] == [
            mock.call(["ipmitool", "sensor", "thresh", name, "lower", "100", "200", "450"]) for name in ("FAN1", "FANA")
        ]

    def test_no_fans(self) -> None:
        """Check that missing fans are an error."""
        self.run_command.return_value = (0, SENSORS[:1])
        with pytest.raises(SystemExit, match="No fans"):
            fix_fans.main()

    def test_not_root(self) -> None:
        """Check that nothing is run without root privileges."""
        self.geteuid.return_value = 1000
        with pytest.raises(SystemExit):
            fix_fans.main()
        self.run_command.assert_not_called()
