"""Tests for ./agx_scripts/testing/f3.py."""

import contextlib
import io
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.testing import f3


class F3TestCase(unittest.TestCase):
    """Tests for the flash memory testing script. No commands are run."""

    def setUp(self) -> None:
        """Mock running the commands."""
        self.directory: str = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.enterContext(mock.patch.object(f3, "setup_logging"))
        self.mount_info: mock.MagicMock = self.enterContext(mock.patch.object(f3, "MountInfo"))
        self.enterContext(mock.patch.object(f3, "DiskInfo"))
        self.install: mock.MagicMock = self.enterContext(mock.patch.object(f3.apt, "install"))
        self.run_live: mock.MagicMock = self.enterContext(mock.patch.object(f3, "run_live", return_value=0))
        self.which: mock.MagicMock = self.enterContext(
            mock.patch.object(f3.shutil, "which", return_value="/usr/bin/f3"))

    def test_main(self) -> None:
        """The data is written and then read, with the progress shown."""
        f3.main([self.directory])
        assert [call.args[0][:2] for call in self.run_live.call_args_list] == [
            ["f3write", "--show-progress=1"], ["f3read", "--show-progress=1"]]
        self.install.assert_not_called()

    def test_main_install(self) -> None:
        """F3 is installed if necessary, and the script stops if it's still not available."""
        self.which.return_value = None
        with pytest.raises(SystemExit, match="not found"):
            f3.main([self.directory])
        self.install.assert_called_once_with(["f3"], update=True)
        self.run_live.assert_not_called()

    def test_main_no_device_info(self) -> None:
        """Missing device information does not prevent the test."""
        self.mount_info.side_effect = IndexError
        f3.main([self.directory])
        assert self.run_live.call_count == 2

    def test_main_not_directory(self) -> None:
        """Nothing is written if the path is not a directory."""
        with pytest.raises(SystemExit):
            f3.main([f"{self.directory}/missing"])
        self.run_live.assert_not_called()

    def test_main_write_fails(self) -> None:
        """The data is not read if writing it fails."""
        self.run_live.return_value = 1
        with pytest.raises(SystemExit, match="f3write failed with code 1"):
            f3.main([self.directory])
        self.run_live.assert_called_once()
