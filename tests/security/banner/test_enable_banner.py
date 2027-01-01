"""Tests for ./agx_scripts/security/banner/enable_banner.py."""

import os
import unittest
from unittest import mock

from agx_scripts.security.banner import enable_banner
from agx_scripts.ssh import configure_sshd


class EnableBannerTestCase(unittest.TestCase):
    """Tests for enabling the banner. No commands are run."""

    def test_main(self) -> None:
        """The banner is installed and configured before restarting the SSH server."""
        calls = mock.Mock()
        with (
            mock.patch.object(os, "geteuid", return_value=0),
            mock.patch.object(enable_banner, "install_file", calls.install_file),
            mock.patch.object(enable_banner, "run", calls.run),
            mock.patch.object(configure_sshd, "set_option", calls.set_option),
        ):
            enable_banner.main()
        assert enable_banner.BANNER_SOURCE.is_file()
        assert calls.mock_calls[:3] == [
            mock.call.install_file(enable_banner.BANNER_SOURCE, enable_banner.BANNER_TARGET),
            mock.call.set_option("Banner", "/etc/issue.net"),
            mock.call.run(["systemctl", "restart", "ssh.service"]),
        ]
