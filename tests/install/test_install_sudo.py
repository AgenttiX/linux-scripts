"""Tests for ./agx_scripts/install/install_sudo.py."""

import sys
import unittest
from unittest import mock

from agx_scripts.install import apparmor, apt_packages, apt_sources, install_sudo, snap
from agx_scripts.install import utils as install_utils


class InstallSudoTestCase(unittest.TestCase):
    """Tests for the privileged install script."""

    def _main(self, *args: str) -> mock.MagicMock:
        with (
            mock.patch.object(sys, "argv", ["install_sudo.py", "--desktop-env=", *args]),
            mock.patch.object(install_utils, "require_root"),
            mock.patch.object(install_utils, "setup_logging"),
            mock.patch.object(install_utils, "command_exists", return_value=True),
            mock.patch.object(apt_sources, "setup_sources") as setup_sources,
            mock.patch.object(apt_packages, "install_packages") as install_packages,
            mock.patch.object(snap, "install_snaps"),
            mock.patch.object(apparmor, "fix_unprivileged_userns"),
        ):
            install_sudo.main()
        install_packages.assert_called_once()
        return setup_sources

    def test_sources_skipped_by_default(self) -> None:
        """Check that the apt sources are not configured by default."""
        self._main().assert_not_called()

    def test_sources(self) -> None:
        """Check that "--sources" configures the apt sources."""
        self._main("--sources").assert_called_once()
