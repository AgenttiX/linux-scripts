"""Tests for ./agx_scripts/install/apt.py."""

import contextlib
import io
import pathlib
import subprocess
import unittest
from unittest import mock

import pytest

from agx_scripts.install import apt


class AptTestCase(unittest.TestCase):
    """Tests for installing packages. Nothing is installed."""

    def setUp(self) -> None:
        """Mock running the commands."""
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.command_exists: mock.MagicMock = self.enterContext(
            mock.patch.object(apt.utils, "command_exists", return_value=True))
        self.is_root: mock.MagicMock = self.enterContext(mock.patch.object(apt.utils, "is_root", return_value=False))
        self.run_command: mock.MagicMock = self.enterContext(mock.patch.object(apt.utils, "run"))

    def test_ensure_command(self) -> None:
        """The package is installed only if the command is missing, and the command has to be available after that."""
        apt.ensure_command("command", "package")
        self.run_command.assert_not_called()
        # The second call is for apt.
        self.command_exists.side_effect = [False, True, True]
        apt.ensure_command("command", "package")
        assert self.run_command.call_args_list[-1] == mock.call(["sudo", "apt", "install", "package"])
        self.command_exists.side_effect = [False, True, False]
        with pytest.raises(SystemExit, match="not found"):
            apt.ensure_command("command", "package")

    def test_install(self) -> None:
        """The package lists are updated only when requested."""
        install = mock.call(["sudo", "apt", "install", "a", "b"])
        apt.install(["a", "b"])
        assert self.run_command.call_args_list == [install]
        self.run_command.reset_mock()
        apt.install(["a", "b"], update=True)
        assert self.run_command.call_args_list == [mock.call(["sudo", "apt", "update"]), install]

    def test_install_as_root(self) -> None:
        """Sudo is not used as root, and the confirmations can be skipped."""
        self.is_root.return_value = True
        path = pathlib.Path("/tmp/test.deb")
        apt.install(["a", path], assume_yes=True)
        self.run_command.assert_called_once_with(["apt", "install", "--yes", "a", path])

    def test_install_fails(self) -> None:
        """The script is stopped if the installation fails."""
        self.run_command.side_effect = subprocess.CalledProcessError(1, ["apt"])
        with pytest.raises(SystemExit, match="Running apt failed"):
            apt.install(["a"])

    def test_no_apt(self) -> None:
        """Nothing is run on systems without apt."""
        self.command_exists.return_value = False
        apt.install(["a"], update=True)
        self.run_command.assert_not_called()
