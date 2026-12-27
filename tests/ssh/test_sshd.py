"""Tests for ./agx_scripts/ssh/sshd.py."""

import pathlib
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.ssh import sshd

LINE: str = "Banner /etc/issue.net"


class SshdTestCase(unittest.TestCase):
    """Tests for editing the SSH server config."""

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
                assert sshd.edit_config(text, "Banner", "/etc/issue.net") == expected
                # Running the script again does not change the config.
                assert sshd.edit_config(expected, "Banner", "/etc/issue.net") == expected

    def test_set_option(self) -> None:
        """An option that is overridden by another file is an error."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch("builtins.print"),
            mock.patch.object(sshd, "run_cmd") as run_cmd,
        ):
            path = pathlib.Path(temp_dir) / "sshd_config"
            path.write_text("#Banner none\n")
            for output in ("port 22\nbanner /etc/issue.net\n", None):
                run_cmd.return_value = output
                sshd.set_option("Banner", "/etc/issue.net", path)
            assert path.read_text() == f"#Banner none\n{LINE}\n"
            run_cmd.return_value = "port 22\nbanner none\n"
            with pytest.raises(SystemExit, match="not effective"):
                sshd.set_option("Banner", "/etc/issue.net", path)
