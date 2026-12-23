"""Tests for ./testing/report.py."""

import contextlib
import io
import pathlib
import tempfile
import unittest
from unittest import mock

import pytest

from testing import report


class ReportTestCase(unittest.TestCase):
    """Tests for the reporting script. No commands are run."""

    def setUp(self) -> None:
        """Create a temporary report directory and mock everything that would change the system."""
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory())) / "report"
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(mock.patch.object(report, "alert_if_root"))
        self.run_interactive: mock.MagicMock = self.enterContext(
            mock.patch.object(report, "run_interactive", return_value=0))
        self.enterContext(mock.patch.object(report.shutil, "which", return_value="/usr/bin/tool"))
        self.install: mock.MagicMock = self.enterContext(mock.patch.object(report.apt, "install"))
        self.steps: mock.Mock = mock.Mock()
        self.enterContext(mock.patch.multiple(
            report.dump, write_basic_info=self.steps.basic,
            dump_root_info=self.steps.root, dump_user_info=self.steps.user))
        self.enterContext(mock.patch.multiple(
            report.security, install_scanners=self.steps.install_scanners, run_scanners=self.steps.run_scanners))

    def test_configure_sensors(self) -> None:
        """The sensors are configured only if lm-sensors was just installed."""
        report.configure_sensors(already_installed=True)
        assert mock.call(["sensors-detect"], check=False, sudo=True) not in self.run_interactive.call_args_list
        report.configure_sensors(already_installed=False)
        assert mock.call(["sensors-detect"], check=False, sudo=True) in self.run_interactive.call_args_list

    def test_main(self) -> None:
        """All the steps are run in order, and the scanners are run between the root and user parts."""
        report.main([], directory=self.directory)
        assert [call[0] for call in self.steps.mock_calls] == [
            "install_scanners", "basic", "root", "run_scanners", "user"]
        archive = self.run_interactive.call_args.args[0]
        assert archive[0] == "7zr"
        assert archive[-1] == str(self.directory)
        assert pathlib.Path(archive[-2]).parent == self.directory.parent

    def test_main_flags(self) -> None:
        """The security scanners and the archive can be disabled, as is done by perftest.py."""
        report.main(["--no-report", "--no-security"], directory=self.directory)
        assert [call[0] for call in self.steps.mock_calls] == ["basic", "root", "user"]
        assert not any(call.args[0][0] == "7zr" for call in self.run_interactive.call_args_list)

    def test_main_install_fails(self) -> None:
        """Old results are kept if installing the dependencies fails."""
        self.directory.mkdir()
        (self.directory / "old.txt").touch()
        self.install.side_effect = SystemExit
        with pytest.raises(SystemExit):
            report.main([], directory=self.directory)
        assert (self.directory / "old.txt").exists()

    def test_prepare_directory(self) -> None:
        """Old results are removed without following symlinks, and the readme is filled."""
        self.directory.mkdir()
        target = self.directory.parent / "target"
        target.mkdir()
        (target / "keep.txt").touch()
        (self.directory / "link").symlink_to(target)
        (self.directory / "old").mkdir()
        (self.directory / "old" / "old.txt").touch()
        with mock.patch.object(report, "get_commit_hash", return_value="abc123"):
            report.prepare_directory(self.directory, "2026-01-02_03-04-05")
        assert [path.name for path in self.directory.iterdir()] == ["README.txt"]
        assert (target / "keep.txt").exists()
        readme = (self.directory / "README.txt").read_text()
        assert "2026-01-02_03-04-05" in readme
        assert "/linux-scripts/blob/abc123/testing/report.py" in readme

    def test_prepare_directory_no_git(self) -> None:
        """The readme links to the master branch if the commit is not available."""
        with mock.patch.object(report, "get_commit_hash", side_effect=FileNotFoundError):
            report.prepare_directory(self.directory, "2026-01-02_03-04-05")
        assert "/linux-scripts/blob/master/testing/report.py" in (self.directory / "README.txt").read_text()
