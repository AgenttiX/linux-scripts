"""Tests for ./agx_scripts/maintenance/__main__.py."""

import unittest
from unittest import mock

import pytest

from agx_scripts.git import pull
from agx_scripts.maintenance import __main__ as maintenance_main
from agx_scripts.maintenance import common, sudo
from tests.helpers import REPO_PATH


class MainTestCase(unittest.TestCase):
    """Tests for the user part."""

    def test_git_pull(self) -> None:
        """Check that the repository is pulled and that a failed pull stops the script."""
        for returncode in (0, 1):
            result = pull.PullResult(REPO_PATH, returncode, "output\n")
            with mock.patch.object(pull, "pull", return_value=result) as pull_mock, mock.patch("builtins.print"):
                if returncode:
                    with pytest.raises(SystemExit):
                        maintenance_main.git_pull()
                else:
                    maintenance_main.git_pull()
            pull_mock.assert_called_once_with(REPO_PATH)

    def test_sudo_command(self) -> None:
        """Check that the relevant arguments are passed to the root part."""
        args = maintenance_main.parse_args(["--deep", "--firefox", "--reboot", "--no-pull"])
        command = maintenance_main.sudo_command(args, zerofree=True)
        assert command[:3] == ["sudo", common.SYSTEM_PYTHON, str(common.PACKAGE_DIR / "sudo.py")]
        assert command[3:] == ["--deep", "--firefox", "--reboot", "--zerofree"]
        # The root part must accept all the arguments.
        sudo_args = sudo.parse_args(command[3:])
        assert sudo_args.deep
        assert sudo_args.reboot
        assert sudo_args.zerofree

    def test_reboot_and_shutdown(self) -> None:
        """Check that reboot and shutdown cannot be selected simultaneously."""
        with pytest.raises(SystemExit), mock.patch("sys.stderr"):
            maintenance_main.parse_args(["--reboot", "--shutdown"])
