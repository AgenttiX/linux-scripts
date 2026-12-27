"""Tests for ./agx_scripts/install/install.py."""

import sys
import unittest
from unittest import mock

import pytest

from agx_scripts.install import asdf, flatpak, install
from agx_scripts.install import utils as install_utils


class InstallTestCase(unittest.TestCase):
    """Tests for the unprivileged install script."""

    def _main(self, *args: str) -> mock.MagicMock:
        with (
            mock.patch.object(sys, "argv", ["install.py", "--desktop-env=KDE", *args]),
            mock.patch.object(install_utils, "require_not_root"),
            mock.patch.object(install_utils, "setup_logging"),
            mock.patch.object(install_utils, "run") as run,
            mock.patch.object(flatpak, "install_packages"),
            mock.patch.object(asdf, "install_plugins"),
        ):
            install.main()
        return run

    def test_sources_not_passed_by_default(self) -> None:
        """Check that the sudo script is run without "--sources" by default."""
        command = self._main().call_args.args[0]
        assert command[:2] == ["sudo", install.SYSTEM_PYTHON]
        assert "--desktop-env=KDE" in command
        assert "--sources" not in command

    def test_sources_passed(self) -> None:
        """Check that "--sources" is passed on to the sudo script."""
        assert "--sources" in self._main("--sources").call_args.args[0]

    def test_sources_with_skip_sudo(self) -> None:
        """Check that "--sources" cannot be combined with "--skip-sudo"."""
        with pytest.raises(SystemExit), mock.patch("sys.stderr"):
            self._main("--sources", "--skip-sudo")
