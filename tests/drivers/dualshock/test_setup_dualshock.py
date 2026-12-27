"""Tests for ./agx_scripts/drivers/dualshock/setup_dualshock.py."""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from agx_scripts.drivers import udev
from agx_scripts.drivers.dualshock import setup_dualshock
from agx_scripts.install import apt


class SetupDualshockTestCase(unittest.TestCase):
    """Tests for configuring DualShock controllers."""

    def setUp(self) -> None:
        """Create a temporary directory."""
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_enable_pairing_without_pin(self) -> None:
        """Check that only the pairing setting is changed, and that the change is idempotent."""
        path = self.directory / "input.conf"
        path.write_text("[General]\n#IdleTimeout=30\n#ClassicBondedOnly=true\n")
        path.chmod(0o640)
        for _ in range(2):
            setup_dualshock.enable_pairing_without_pin(path)
            assert path.read_text() == "[General]\n#IdleTimeout=30\nClassicBondedOnly=false\n"
            assert path.stat().st_mode & 0o777 == 0o640

    def test_unbonded_is_opt_in(self) -> None:
        """Check that the Bluetooth security is weakened only when requested, and with a warning."""
        for argv, expected in (([], False), (["--allow-unbonded"], True)):
            with (
                self.subTest(argv=argv),
                mock.patch.object(os, "geteuid", return_value=0),
                mock.patch.object(apt, "install"),
                mock.patch.object(udev, "install_rules") as install_rules,
                mock.patch.object(setup_dualshock, "enable_pairing_without_pin") as enable,
                mock.patch.object(setup_dualshock, "run"),
                mock.patch("builtins.print") as print_mock,
            ):
                setup_dualshock.main(argv)
                assert enable.called == expected
                assert [path.name for path in install_rules.call_args.args[0]] == [
                    "99-ds3-controllers.rules", "99-ds4-controllers.rules"]
                assert (mock.call(setup_dualshock.UNBONDED_WARNING) in print_mock.call_args_list) == expected
                assert (mock.call(setup_dualshock.PS3_NOTE) in print_mock.call_args_list) != expected
