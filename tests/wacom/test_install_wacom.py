"""Tests for ./agx_scripts/wacom/install_wacom.py."""

import getpass
import os
import pathlib
import unittest
from unittest import mock

import pytest

from agx_scripts.drivers import udev
from agx_scripts.install import apt
from agx_scripts.wacom import install_wacom


class InstallWacomTestCase(unittest.TestCase):
    """Tests for installing the launcher of the tablet configuration script."""

    def setUp(self) -> None:
        """Mock the user and running the commands."""
        self.enterContext(mock.patch("builtins.print"))
        self.geteuid: mock.MagicMock = self.enterContext(mock.patch.object(os, "geteuid", return_value=1000))
        self.install: mock.MagicMock = self.enterContext(mock.patch.object(apt, "install"))
        self.install_file: mock.MagicMock = self.enterContext(mock.patch.object(install_wacom, "install_file"))
        self.install_rules: mock.MagicMock = self.enterContext(mock.patch.object(udev, "install_rules"))
        self.run: mock.MagicMock = self.enterContext(mock.patch.object(install_wacom, "run_interactive"))

    def test_get_launcher(self) -> None:
        """Check that the placeholders are replaced."""
        launcher = install_wacom.get_launcher("test-user", pathlib.Path("/repo/wacom"))
        assert launcher.startswith("#!/bin/sh")
        assert launcher.endswith('\nsudo -u test-user python3 "/repo/wacom/wacom.py"\n')

    def test_main(self) -> None:
        """Check that the launcher and the rules are installed before running the launcher."""
        calls: list[str] = []

        def install_file(source: pathlib.Path, target: pathlib.Path, mode: int) -> None:
            assert source.read_text() == install_wacom.get_launcher("test-user")
            assert (target, mode) == (install_wacom.LAUNCHER_PATH, 0o755)
            calls.append("launcher")

        self.install_file.side_effect = install_file
        self.install_rules.side_effect = lambda paths: calls.extend(path.name for path in paths)
        self.run.side_effect = calls.extend
        with mock.patch.object(getpass, "getuser", return_value="test-user"):
            install_wacom.main()
        assert calls == [
            "launcher",
            "99-wacom-tablet-android.rules",
            "99-wacom-tablet-bluetooth.rules",
            "99-wacom-tablet.rules",
            "/usr/local/bin/wacom.sh",
        ]

    def test_root(self) -> None:
        """Check that nothing is installed when run as root."""
        self.geteuid.return_value = 0
        with pytest.raises(SystemExit):
            install_wacom.main()
        self.install.assert_not_called()
        self.install_file.assert_not_called()
        self.install_rules.assert_not_called()
        self.run.assert_not_called()
