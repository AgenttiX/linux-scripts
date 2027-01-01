"""Tests for ./agx_scripts/ssh/configure_sshd.py."""

import pathlib
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.ssh import configure_sshd

LINE: str = "Banner /etc/issue.net"


class SshdTestCase(unittest.TestCase):
    """Tests for configuring the SSH server. No commands are run."""

    def test_check_config(self) -> None:
        """The new configs are checked together with the current config, and an invalid config is an error."""
        contents: list[str] = []
        return_codes = iter((0, 255))

        def run_interactive(command: list[str], check: bool) -> int:
            assert command[:3] == ["sshd", "-t", "-f"]
            assert not check
            contents.append(pathlib.Path(command[3]).read_text())
            return next(return_codes)

        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch.object(configure_sshd, "PRIVILEGE_SEPARATION_DIR", pathlib.Path(temp_dir) / "sshd"),
            mock.patch.object(configure_sshd, "run_interactive", run_interactive),
        ):
            path = pathlib.Path(temp_dir) / "sshd_config"
            path.write_text("UsePAM yes\n")
            configure_sshd.check_config(pathlib.Path("/new configs"), path)
            with pytest.raises(SystemExit, match="not installed"):
                configure_sshd.check_config(pathlib.Path("/new configs"), path)
        assert contents == ['Include "/new configs/*.conf"\nUsePAM yes\n'] * 2

    def test_edit_config(self) -> None:
        """The option is set once before the first Match line."""
        match = "Match User test\n  Banner none\n"
        for text, expected in (
            ("Port 22\n#Banner none\nUsePAM yes\n", f"Port 22\n#Banner none\n{LINE}\nUsePAM yes\n"),
            ("Port 22\nbanner /etc/old\nUsePAM yes\n", f"Port 22\n{LINE}\nUsePAM yes\n"),
            (f"Port 22\n{match}", f"Port 22\n{LINE}\n{match}"),
            ("BannerTest x\n", f"BannerTest x\n{LINE}\n"),
        ):
            with self.subTest(text=text):
                assert configure_sshd.edit_config(text, "Banner", "/etc/issue.net") == expected
                # Running the script again does not change the config.
                assert configure_sshd.edit_config(expected, "Banner", "/etc/issue.net") == expected

    def test_set_option(self) -> None:
        """An option that is overridden by another file is an error."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch("builtins.print"),
            mock.patch.object(configure_sshd, "run_cmd") as run_cmd,
        ):
            path = pathlib.Path(temp_dir) / "sshd_config"
            path.write_text("#Banner none\n")
            for output in ("port 22\nbanner /etc/issue.net\n", None):
                run_cmd.return_value = output
                configure_sshd.set_option("Banner", "/etc/issue.net", path)
            assert path.read_text() == f"#Banner none\n{LINE}\n"
            run_cmd.return_value = "port 22\nbanner none\n"
            with pytest.raises(SystemExit, match="not effective"):
                configure_sshd.set_option("Banner", "/etc/issue.net", path)

    def test_main(self) -> None:
        """The configs are checked before they are installed and the SSH server is restarted."""
        calls = mock.Mock()
        names = ("require_root", "check_config", "install_configs", "restart", "configure_firewall")
        with (
            mock.patch("builtins.print"),
            mock.patch("sys.argv", ["configure_sshd.py"]),
            mock.patch.object(configure_sshd.apt, "install", calls.install),
            mock.patch.multiple(configure_sshd, **{name: getattr(calls, name) for name in names}),
        ):
            configure_sshd.main()
        assert [call[0] for call in calls.mock_calls] == [names[0], "install", *names[1:]]

    def test_install_configs(self) -> None:
        """All config files of this repository are installed."""
        with mock.patch("builtins.print"), mock.patch.object(configure_sshd, "install_file") as install_file:
            configure_sshd.install_configs()
        targets = [call.args[1] for call in install_file.call_args_list]
        assert pathlib.Path("/etc/ssh/sshd_config.d/10-general.conf") in targets
        assert len(targets) == len(list(configure_sshd.CONFIG_SOURCE_DIR.iterdir()))

    def test_restart(self) -> None:
        """The name of the service depends on the distribution."""
        for output, service in (("[Unit]\n", "ssh.service"), (None, "sshd.service")):
            with (
                self.subTest(service=service),
                mock.patch("builtins.print"),
                mock.patch.object(configure_sshd, "command_exists", return_value=True),
                mock.patch.object(configure_sshd, "run_cmd", return_value=output),
                mock.patch.object(configure_sshd, "run_interactive") as run_interactive,
            ):
                configure_sshd.restart()
                run_interactive.assert_called_once_with(["systemctl", "restart", service])
