"""Tests for ./agx_scripts/testing/security.py."""

import contextlib
import io
import pathlib
import tempfile
import unittest
from unittest import mock
import urllib.error

from agx_scripts.testing import security


class SecurityTestCase(unittest.TestCase):
    """Tests for the security scanners. Nothing is downloaded or scanned."""

    def setUp(self) -> None:
        """Use temporary paths for the scanners."""
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.stdout: io.StringIO = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.lynis_dir: pathlib.Path = self.directory / "lynis"
        self.linpeas: pathlib.Path = self.directory / "linpeas.sh"
        self.enterContext(mock.patch.multiple(security, LYNIS_DIR=self.lynis_dir, LINPEAS_PATH=self.linpeas))
        self.run_tee: mock.MagicMock = self.enterContext(mock.patch.object(security, "run_tee", return_value=0))

    def test_install_linpeas_offline(self) -> None:
        """A failed download does not raise an error."""
        with mock.patch.object(security, "download_file", side_effect=urllib.error.URLError("offline")):
            security.install_linpeas()
        assert "failed" in self.stdout.getvalue()

    def test_install_lynis(self) -> None:
        """Lynis is cloned if it does not exist and pulled otherwise."""
        with mock.patch.object(security, "run_interactive", return_value=0) as run_interactive, \
                mock.patch.object(security, "pull") as pull:
            security.install_lynis()
            run_interactive.assert_called_once_with(
                ["git", "clone", security.LYNIS_URL, str(self.lynis_dir)], check=False)
            pull.pull.assert_not_called()
            self.lynis_dir.mkdir()
            security.install_lynis()
            run_interactive.assert_called_once()
            pull.pull.assert_called_once_with(self.lynis_dir)

    def test_main(self) -> None:
        """The scanners are installed and run, and existing files in the output directory are kept."""
        output = self.directory / "output"
        output.mkdir()
        (output / "old.txt").touch()
        steps = mock.Mock()
        with mock.patch.object(security, "alert_if_root"), \
                mock.patch.multiple(security, install_scanners=steps.install, run_scanners=steps.run):
            security.main([str(output)])
        assert steps.mock_calls == [mock.call.install(), mock.call.run(output.resolve())]
        assert (output / "old.txt").exists()

    def test_run_scanners(self) -> None:
        """Lynis is run as root in its own directory, and LinPEAS as a normal user."""
        self.lynis_dir.mkdir()
        lynis = self.lynis_dir / "lynis"
        lynis.touch()
        self.linpeas.touch()
        security.run_scanners(self.directory)
        assert self.run_tee.call_args_list == [
            mock.call(
                [str(lynis), "audit", "system"], self.directory / "lynis.txt", cwd=self.lynis_dir, sudo=True),
            mock.call([str(self.linpeas)], self.directory / "linpeas.txt"),
        ]

    def test_run_scanners_missing(self) -> None:
        """Missing scanners are skipped."""
        security.run_scanners(self.directory)
        self.run_tee.assert_not_called()
