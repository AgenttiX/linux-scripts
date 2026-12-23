"""Tests for ./testing/disk_test.py."""

import contextlib
import io
import unittest
from unittest import mock

import pytest

from testing import disk_test


class DiskTestTestCase(unittest.TestCase):
    """Tests for starting the SMART tests. No commands are run."""

    def setUp(self) -> None:
        """Mock running the commands."""
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(mock.patch.object(disk_test, "alert_if_root"))
        self.enterContext(mock.patch.object(
            disk_test, "run_cmd", return_value="/dev/sda -d scsi # SCSI\n/dev/nvme0 -d nvme # NVMe\n"))
        self.install: mock.MagicMock = self.enterContext(mock.patch.object(disk_test.apt, "install"))
        self.run_interactive: mock.MagicMock = self.enterContext(
            mock.patch.object(disk_test, "run_interactive", return_value=0))
        self.which: mock.MagicMock = self.enterContext(
            mock.patch.object(disk_test.shutil, "which", return_value="/usr/sbin/smartctl"))

    def test_main(self) -> None:
        """The test is started on all disks."""
        disk_test.main([])
        assert self.run_interactive.call_args_list == [
            mock.call(["smartctl", "--test=long", disk], check=False, sudo=True) for disk in ("/dev/sda", "/dev/nvme0")]
        self.install.assert_not_called()

    def test_main_fails(self) -> None:
        """A failing disk does not prevent testing the others."""
        self.run_interactive.side_effect = [4, 0]
        with pytest.raises(SystemExit, match=r"failed for: /dev/sda$"):
            disk_test.main([])
        assert self.run_interactive.call_count == 2

    def test_main_install(self) -> None:
        """Smartmontools is installed if necessary, and the script stops if it's still not available."""
        self.which.return_value = None
        with pytest.raises(SystemExit, match="not found"):
            disk_test.main([])
        self.install.assert_called_once_with(["smartmontools"])
        self.run_interactive.assert_not_called()
