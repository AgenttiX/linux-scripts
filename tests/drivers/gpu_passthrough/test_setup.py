"""Tests for ./agx_scripts/drivers/gpu-passthrough/setup.py."""

import os
import types
import unittest
from unittest import mock

import pytest

from agx_scripts.drivers import udev
from tests.helpers import REPO_PATH, load_module

SCRIPT = REPO_PATH / "agx_scripts" / "drivers" / "gpu-passthrough" / "setup.py"
gpu_passthrough_setup: types.ModuleType = load_module("gpu_passthrough_setup", SCRIPT)


class GpuPassthroughSetupTestCase(unittest.TestCase):
    """Tests for installing the udev rules for GPU passthrough."""

    def setUp(self) -> None:
        """Mock the user and the udev utilities."""
        self.geteuid: mock.MagicMock = self.enterContext(mock.patch.object(os, "geteuid", return_value=0))
        self.install_rules: mock.MagicMock = self.enterContext(mock.patch.object(udev, "install_rules"))
        self.print_status: mock.MagicMock = self.enterContext(mock.patch.object(udev, "print_status"))

    def test_main(self) -> None:
        """Check that the existing rule file is installed."""
        gpu_passthrough_setup.main()
        self.install_rules.assert_called_once_with([SCRIPT.parent / "40-passthrough.rules"])
        assert gpu_passthrough_setup.RULES_PATH.is_file()
        self.print_status.assert_called_once_with()

    def test_not_root(self) -> None:
        """Check that nothing is installed without root privileges."""
        self.geteuid.return_value = 1000
        with pytest.raises(SystemExit):
            gpu_passthrough_setup.main()
        self.install_rules.assert_not_called()
