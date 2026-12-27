"""Tests for ./agx_scripts/drivers/pipewire/configure.py."""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.drivers.pipewire import configure


class ConfigurePipewireTestCase(unittest.TestCase):
    """Tests for installing the PipeWire config."""

    def setUp(self) -> None:
        """Mock the user and running the commands."""
        self.geteuid: mock.MagicMock = self.enterContext(mock.patch.object(os, "geteuid", return_value=1000))
        self.run: mock.MagicMock = self.enterContext(mock.patch.object(configure, "run"))
        self.install_file: mock.MagicMock = self.enterContext(
            mock.patch.object(configure, "install_file"))
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_install(self) -> None:
        """Check that the config is installed and PipeWire is restarted as the user."""
        configure.main(self.directory)
        self.install_file.assert_called_once_with(
            configure.CONFIG_PATH, pathlib.Path("/etc/pipewire/pipewire.conf.d/agx-custom.conf"))
        assert configure.CONFIG_PATH.is_file()
        assert self.run.call_args.args[0][:3] == ["systemctl", "--user", "restart"]

    def test_errors(self) -> None:
        """Check that nothing is run as root or without PipeWire."""
        with pytest.raises(SystemExit):
            configure.main(self.directory / "missing")
        self.geteuid.return_value = 0
        with pytest.raises(SystemExit):
            configure.main(self.directory)
        self.run.assert_not_called()
        self.install_file.assert_not_called()
