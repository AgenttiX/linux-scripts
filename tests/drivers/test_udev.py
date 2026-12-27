"""Tests for ./agx_scripts/drivers/udev.py."""

import pathlib
import tempfile
import unittest
from unittest import mock

from agx_scripts.drivers import udev


class UdevTestCase(unittest.TestCase):
    """Tests for installing udev rules."""

    def test_install_rules(self) -> None:
        """Check that the rules are installed before reloading them."""
        calls = mock.Mock()
        with (
            mock.patch("builtins.print"),
            mock.patch.object(udev, "install_file", calls.install_file),
            mock.patch.object(udev, "run_interactive", calls.run_interactive),
        ):
            udev.install_rules([pathlib.Path("/src/1.rules"), pathlib.Path("/src/2.rules")])
        assert calls.mock_calls == [
            mock.call.install_file(pathlib.Path("/src/1.rules"), pathlib.Path("/etc/udev/rules.d/1.rules")),
            mock.call.install_file(pathlib.Path("/src/2.rules"), pathlib.Path("/etc/udev/rules.d/2.rules")),
            mock.call.run_interactive(["udevadm", "control", "--reload-rules"], sudo=True),
        ]

    def test_print_status(self) -> None:
        """Check that the rule files are listed, and that issues in the rules are not an error."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch("builtins.print") as print_mock,
            mock.patch.object(udev, "run_interactive") as run,
        ):
            rules_dir = pathlib.Path(temp_dir)
            for name in ("2.rules", "1.rules"):
                (rules_dir / name).touch()
            udev.print_status(rules_dir)
        printed = [call.args[0] for call in print_mock.call_args_list]
        assert printed[1:3] == ["1.rules", "2.rules"]
        run.assert_called_once_with(["udevadm", "verify"], check=False)
