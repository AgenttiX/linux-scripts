"""Tests for ./agx_scripts/security/disks.py."""

import json
import pathlib
import tempfile
import typing
import unittest
from unittest import mock

import pytest

from agx_scripts.security import disks

DISK: pathlib.Path = pathlib.Path("/dev/test-disk")


def lsblk(device_type: str = "disk", children: list[dict[str, typing.Any]] | None = None, **kwargs: typing.Any) -> str:
    """Create an output of lsblk.

    :param device_type: type of the device
    :param children: devices on top of the device
    :param kwargs: other information of the device
    :return: JSON output
    """
    device = {"name": "sda", "type": device_type, "mountpoints": [None], "children": children or [], **kwargs}
    return json.dumps({"blockdevices": [device]})


class CheckDiskTestCase(unittest.TestCase):
    """Tests for checking whether a disk can be erased."""

    def setUp(self) -> None:
        """Mock the disk."""
        self.is_block_device: mock.MagicMock = self.enterContext(
            mock.patch.object(pathlib.Path, "is_block_device", return_value=True))
        self.run_cmd: mock.MagicMock = self.enterContext(mock.patch.object(disks, "run_cmd", return_value=lsblk()))

    def test_unused(self) -> None:
        """An unused disk is accepted, also with unmounted partitions."""
        assert disks.check_disk(DISK) == DISK
        self.run_cmd.return_value = lsblk(children=[{"name": "sda1", "type": "part", "mountpoints": [None]}])
        assert disks.check_disk(DISK) == DISK

    def test_mounted(self) -> None:
        """A disk is refused if it or anything on top of it is mounted or used as swap."""
        volume = {"name": "root", "type": "lvm", "mountpoints": ["/"]}
        crypt = {"name": "crypt", "type": "crypt", "mountpoints": [None], "children": [volume]}
        partition = {"name": "sda1", "type": "part", "mountpoints": [None], "children": [crypt]}
        for output in (
            lsblk(mountpoints=["/mnt/test"]),
            lsblk(children=[{"name": "sda1", "type": "part", "mountpoints": ["[SWAP]"]}]),
            lsblk(children=[partition]),
        ):
            self.run_cmd.return_value = output
            with self.subTest(output=output), pytest.raises(SystemExit, match="in use"):
                disks.check_disk(DISK)

    def test_not_a_disk(self) -> None:
        """Partitions, files and unknown devices are refused."""
        self.run_cmd.return_value = lsblk("part")
        with pytest.raises(SystemExit, match="whole disk"):
            disks.check_disk(DISK)
        self.run_cmd.return_value = None
        with pytest.raises(SystemExit, match="Could not get"):
            disks.check_disk(DISK)
        self.is_block_device.return_value = False
        with pytest.raises(SystemExit, match="Not a block device"):
            disks.check_disk(DISK)


class CheckNvmeTestCase(unittest.TestCase):
    """Tests for checking whether an NVMe drive can be erased."""

    def setUp(self) -> None:
        """Create a directory of device files."""
        self.dev_dir: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for name in ("nvme0", "nvme0n1", "nvme0n1p1", "nvme0n2", "nvme1", "nvme1n1", "sda"):
            (self.dev_dir / name).touch()
        self.check_disk: mock.MagicMock = self.enterContext(mock.patch.object(disks, "check_disk"))

    def test_namespaces(self) -> None:
        """All the namespaces of the drive are checked, but not those of the other drives."""
        for name in ("nvme0", "nvme0n1"):
            self.check_disk.reset_mock()
            path = self.dev_dir / name
            with self.subTest(name=name):
                assert disks.check_nvme(path, self.dev_dir) == path
                assert [call.args[0].name for call in self.check_disk.call_args_list] == ["nvme0n1", "nvme0n2"]

    def test_invalid(self) -> None:
        """Partitions, missing drives and other drives are refused."""
        for name in ("nvme0n1p1", "nvme2", "sda"):
            with self.subTest(name=name), pytest.raises(SystemExit):
                disks.check_nvme(self.dev_dir / name, self.dev_dir)


class ConfirmEraseTestCase(unittest.TestCase):
    """Tests for asking for a confirmation."""

    def test_confirm(self) -> None:
        """The script stops if the user declines."""
        with mock.patch("builtins.print"), mock.patch.object(disks, "yes_or_no", return_value=True) as yes_or_no:
            disks.confirm_erase(DISK)
            yes_or_no.return_value = False
            with pytest.raises(SystemExit):
                disks.confirm_erase(DISK)
