"""Tests for ./agx_scripts/security/firewall.py."""

import os
import shutil
import unittest
from unittest import mock

from agx_scripts.security import firewall


class FirewallTestCase(unittest.TestCase):
    """Tests for configuring the firewall. No commands are run."""

    def setUp(self) -> None:
        """Mock the user and running the commands."""
        self.enterContext(mock.patch("builtins.print"))
        self.enterContext(mock.patch.object(os, "geteuid", return_value=0))
        self.which: mock.MagicMock = self.enterContext(mock.patch.object(shutil, "which"))
        self.yes_or_no: mock.MagicMock = self.enterContext(mock.patch.object(firewall, "yes_or_no"))
        self.run: mock.MagicMock = self.enterContext(mock.patch.object(firewall, "run"))
        self.run_interactive: mock.MagicMock = self.enterContext(mock.patch.object(firewall, "run_interactive"))

    def _main(self) -> list[str]:
        self.run.reset_mock()
        self.run_interactive.reset_mock()
        firewall.main()
        self.run_interactive.assert_called_once_with(["ufw", "enable"])
        return [call.args[0][2] for call in self.run.call_args_list]

    def test_minimal(self) -> None:
        """Only SSH is allowed if the other software is not installed."""
        self.which.return_value = None
        assert self._main() == ["ssh"]

    def test_syncthing_gui(self) -> None:
        """The firewall is enabled regardless of whether the Syncthing GUI is allowed."""
        self.which.return_value = "/usr/bin/test"
        rules = ["mosh", "ssh", "10400/udp", "22000/tcp", "21027/udp"]
        self.yes_or_no.return_value = False
        assert self._main() == rules
        self.yes_or_no.return_value = True
        assert self._main() == [*rules, "8384"]
