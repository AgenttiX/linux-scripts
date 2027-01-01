"""Tests for ./agx_scripts/drivers/gpu_passthrough/setup.py."""

import os
import unittest
from unittest import mock

import pytest

from agx_scripts.drivers import udev
from agx_scripts.drivers.gpu_passthrough import setup, utils


class GpuPassthroughSetupTestCase(unittest.TestCase):
    """Tests for installing the udev rules for GPU passthrough."""

    def setUp(self) -> None:
        """Mock the user and the udev utilities."""
        self.geteuid: mock.MagicMock = self.enterContext(mock.patch.object(os, "geteuid", return_value=0))
        self.install_rules: mock.MagicMock = self.enterContext(mock.patch.object(udev, "install_rules"))
        self.print_status: mock.MagicMock = self.enterContext(mock.patch.object(udev, "print_status"))

    def test_main(self) -> None:
        """Check that the existing rule file is installed."""
        setup.main()
        self.install_rules.assert_called_once_with([setup.RULES_PATH])
        self.print_status.assert_called_once_with()

    def test_not_root(self) -> None:
        """Check that nothing is installed without root privileges."""
        self.geteuid.return_value = 1000
        with pytest.raises(SystemExit):
            setup.main()
        self.install_rules.assert_not_called()

    def test_rules_match_devices(self) -> None:
        """Check that the udev rules are for the same devices as the other scripts."""
        rules = [line for line in setup.RULES_PATH.read_text().splitlines() if line.startswith("ACTION")]
        assert len(rules) == len(utils.PCI_DEVICES)
        for address, rule in zip(utils.PCI_DEVICES, rules, strict=True):
            assert rule.count(address) == 2
