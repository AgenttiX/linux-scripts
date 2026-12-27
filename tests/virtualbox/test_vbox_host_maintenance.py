"""Tests for ./agx_scripts/virtualbox/vbox_host_maintenance.py."""

import subprocess
import unittest
from unittest import mock

import pytest

from agx_scripts.virtualbox import vbox_host_maintenance

OUTPUT: list[str] = [
    "UUID:           11111111-1111-1111-1111-111111111111",
    "State:          created",
    "Location:       /home/user/VirtualBox VMs/Test: 1/disk.vdi",
    "UUID:           22222222-2222-2222-2222-222222222222",
    "Location:       /vms/disk2.vdi",
]
PATHS: list[str] = ["/home/user/VirtualBox VMs/Test: 1/disk.vdi", "/vms/disk2.vdi"]


class VboxHostMaintenanceTestCase(unittest.TestCase):
    """Tests for optimizing the disk images."""

    def setUp(self) -> None:
        """Mock running the commands and asking the user."""
        module = vbox_host_maintenance
        self.enterContext(mock.patch("builtins.print"))
        self.enterContext(mock.patch.object(module, "tool_exists", return_value=True))
        self.run: mock.MagicMock = self.enterContext(mock.patch.object(module, "run", return_value=(0, OUTPUT)))
        self.run_live: mock.MagicMock = self.enterContext(mock.patch.object(module, "run_live", return_value=0))
        self.yes_or_no: mock.MagicMock = self.enterContext(mock.patch.object(module, "yes_or_no", return_value=True))

    def test_optimize(self) -> None:
        """Check that all the images are optimized, including those with spaces and colons in their paths."""
        vbox_host_maintenance.main()
        assert [call.args[0] for call in self.run_live.call_args_list] == [
            ["vboxmanage", "modifymedium", "disk", path, "--compact"] for path in PATHS]

    def test_declined(self) -> None:
        """Check that nothing is optimized if the user declines."""
        self.yes_or_no.return_value = False
        vbox_host_maintenance.main()
        self.run_live.assert_not_called()

    def test_no_images(self) -> None:
        """Check that the user is not asked if there are no images."""
        self.run.return_value = (0, [])
        vbox_host_maintenance.main()
        self.yes_or_no.assert_not_called()

    def test_failure(self) -> None:
        """Check that a failure stops the optimization."""
        self.run_live.side_effect = subprocess.CalledProcessError(1, [])
        with pytest.raises(subprocess.CalledProcessError):
            vbox_host_maintenance.main()
        self.run_live.assert_called_once()
