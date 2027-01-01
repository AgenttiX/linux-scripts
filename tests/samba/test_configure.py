"""Tests for ./agx_scripts/samba/configure.py."""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.samba import configure


class ConfigureTestCase(unittest.TestCase):
    """Tests for configuring Samba. No commands are run."""

    def setUp(self) -> None:
        """Create a temporary directory."""
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch("builtins.print"))

    def test_add_winbind(self) -> None:
        """Winbind is added once for only the users and groups."""
        text = "passwd:         files systemd\ngroup: files # comment\nshadow: files\n#passwd: files\ngshadow: files\n"
        expected = (
            "passwd:         files systemd winbind\ngroup: files winbind # comment\n"
            "shadow: files\n#passwd: files\ngshadow: files\n")
        assert configure.add_winbind(text) == expected
        assert configure.add_winbind(expected) == expected

    def test_back_up(self) -> None:
        """Only the original version of an existing file is backed up."""
        path = self.directory / "smb.conf"
        backup = self.directory / "smb.conf.bak"
        configure.back_up(path)
        assert not backup.exists()
        for text in ("original", "new"):
            path.write_text(text)
            configure.back_up(path)
            assert backup.read_text() == "original"

    def test_create_databases(self) -> None:
        """Only the missing databases are created."""
        existing = self.directory / "secrets.ldb"
        existing.touch()
        missing = self.directory / "sam.ldb"
        with mock.patch("subprocess.run") as run:
            configure.create_databases([existing, missing])
        assert [call.args[0] for call in run.call_args_list] == [["ldbadd", "-H", str(missing)]]

    def test_main(self) -> None:
        """The config is tested before it is installed, and nothing is done if a config file is missing."""
        config_dir = self.directory / "private" / "samba"
        config_dir.mkdir(parents=True)
        nsswitch = self.directory / "nsswitch.conf"
        nsswitch.write_text("passwd: files\n")
        calls = mock.Mock()
        targets = {name: self.directory / name for name in configure.CONFIGS}
        with (
            mock.patch.object(os, "geteuid", return_value=0),
            mock.patch.multiple(
                configure, CONFIGS=targets, NSSWITCH_CONF=nsswitch, REPO_DIR=self.directory / "linux-scripts",
                create_databases=calls.create_databases, install_file=calls.install_file, print_acl_support=mock.Mock(),
                run_interactive=calls.run, yes_or_no=mock.Mock(return_value=True)),
            mock.patch.object(configure.apt, "install", calls.install),
        ):
            with pytest.raises(SystemExit, match=r"krb5\.conf"):
                configure.main(["private"])
            assert not calls.mock_calls
            for name in targets:
                (config_dir / name).touch()
            configure.main(["private"])
        assert "libpam-winbind" in calls.install.call_args.args[0]
        assert [call[0] for call in calls.mock_calls] == [
            "install", "run", *["install_file"] * 3, "create_databases", "run"]
        assert calls.run.call_args_list[0].args[0][0] == "testparm"
        assert nsswitch.read_text() == "passwd: files winbind\n"
