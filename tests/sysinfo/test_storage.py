"""Tests for ./agx_scripts/sysinfo/storage.py."""

import contextlib
import io
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.sysinfo import storage

DISK_PATH: str = "/dev/disk/by-id/ata-Model_123"
SMARTCTL_DATA: dict[str, dict[str, object]] = {
    "smartctl": {"output": ["smartctl 7.5", "", "Model: 123", ""], "exit_status": 1}}
#: The formatting and the number differ from what Python would write.
SMARTCTL_JSON: str = json.dumps(SMARTCTL_DATA, indent=3)[:-2] + ',\n   "large": 1.00000000000000000000001\n}\n'


def fake_run(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
    """Imitate a failing command.

    :param command: command and its arguments
    :return: the JSON output of smartctl, or the command itself as the output of the other commands
    """
    output = SMARTCTL_JSON if "smartctl" in command else f"{' '.join(command)}\n\noutput\n"
    return subprocess.CompletedProcess(command, 1, stdout=output)


def make_disk(name: str = "sda", links: tuple[str, ...] = (), size: int = 1) -> mock.Mock:
    """Create a mock disk.

    :param name: kernel name of the disk
    :param links: names in /dev/disk/by-id/
    :param size: size of the disk
    :return: mock of ``diskinfo.Disk``
    """
    disk = mock.Mock()
    disk.get_name.return_value = name
    disk.get_path.return_value = f"/dev/{name}"
    disk.get_byid_path.return_value = [f"/dev/disk/by-id/{link}" for link in links]
    disk.get_size.return_value = size
    return disk


class ListDisksTestCase(unittest.TestCase):
    """Tests for listing the disks."""

    def test_list_disks(self) -> None:
        """Virtual devices, optical drives and empty card readers are not listed."""
        disks = [
            make_disk("dm-0", ("dm-name-root",)), make_disk("sda", ("ata-Model_123",)), make_disk("sdb", size=0),
            make_disk("sr0", ("ata-DVD",)), make_disk("vda")]
        with tempfile.TemporaryDirectory() as temp_dir, \
                mock.patch.object(storage, "SYS_BLOCK_DIR", pathlib.Path(temp_dir)), \
                mock.patch.object(storage, "DiskInfo") as disk_info:
            for name in ("sda", "sdb", "sr0", "vda"):
                (pathlib.Path(temp_dir) / name / "device").mkdir(parents=True)
            (pathlib.Path(temp_dir) / "dm-0").mkdir()
            disk_info.return_value.get_disk_list.return_value = disks
            assert storage.list_disks() == [DISK_PATH, "/dev/vda"]

    # Diskinfo uses deprecated features of pyudev.
    @pytest.mark.filterwarnings("ignore:Will be removed in 1.0:DeprecationWarning")
    def test_list_disks_real(self) -> None:
        """Listing the disks of the machine that runs the tests does not fail."""
        disks = storage.list_disks()
        assert len(set(disks)) == len(disks)
        assert all(disk.startswith("/dev/") for disk in disks)

    def test_persistent_path(self) -> None:
        """The name with the model of the disk is preferred regardless of the order of the links."""
        for links, expected in (
            (("wwn-0x5", "scsi-35", "scsi-1ATA_Model_123", "ata-Model_123"), "ata-Model_123"),
            (("nvme-eui.1", "nvme-Model_123_1", "nvme-Model_123"), "nvme-Model_123"),
            (("wwn-0x5",), "wwn-0x5"),
        ):
            with self.subTest(expected=expected):
                assert storage.persistent_path(make_disk(links=links)) == f"/dev/disk/by-id/{expected}"
        assert storage.persistent_path(make_disk("vda")) == "/dev/vda"


class StorageTestCase(unittest.TestCase):
    """Tests for the storage device information. No commands are run."""

    def setUp(self) -> None:
        """Create a temporary output directory and mock running the commands."""
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.stdout: io.StringIO = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.stderr: io.StringIO = self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.tool_exists: mock.MagicMock = self.enterContext(
            mock.patch.object(storage, "tool_exists", return_value=True))
        self.list_disks: mock.MagicMock = self.enterContext(
            mock.patch.object(storage, "list_disks", return_value=[DISK_PATH]))
        self.run_cmd: mock.MagicMock = self.enterContext(mock.patch.object(storage, "run_cmd", return_value=None))
        self.run_command: mock.MagicMock = self.enterContext(
            mock.patch.object(storage.sp, "run", side_effect=fake_run))

    def test_dump_raid(self) -> None:
        """The details of all RAID devices are saved to the same file."""
        self.run_cmd.return_value = "ARRAY /dev/md0 UUID=1\nARRAY /dev/md1 UUID=2\n"
        storage.dump_raid(self.directory)
        assert (self.directory / "mdadm.txt").read_text() == (
            "sudo mdadm --detail /dev/md0\n\noutput\nsudo mdadm --detail /dev/md1\n\noutput\n")

    def test_dump_raid_no_devices(self) -> None:
        """No file is created without RAID devices."""
        storage.dump_raid(self.directory)
        assert list(self.directory.iterdir()) == []

    def test_dump_smartctl(self) -> None:
        """The output directory is created, and the output of smartctl is saved there for each disk."""
        self.list_disks.return_value = [DISK_PATH, "/dev/vda"]
        directory = self.directory / "smartctl"
        storage.dump_smartctl(directory)
        assert sorted(path.name for path in directory.iterdir()) == [
            "ata-Model_123.json", "ata-Model_123.txt", "vda.json", "vda.txt"]

    def test_dump_storage(self) -> None:
        """The output of both hdparm and smartctl is saved for each disk, even if they fail."""
        storage.dump_storage(self.directory)
        text = (self.directory / "hdparm" / "ata-Model_123.txt").read_text()
        assert text == f"sudo hdparm -I {DISK_PATH}\n\noutput\n"
        smartctl_dir = self.directory / "smartctl"
        assert (smartctl_dir / "ata-Model_123.txt").read_text() == "smartctl 7.5\n\nModel: 123\n"
        # The original output is saved without changes.
        assert (smartctl_dir / "ata-Model_123.json").read_text() == SMARTCTL_JSON

    def test_dump_storage_no_hdparm(self) -> None:
        """Smartctl is run even if hdparm is not available."""
        self.tool_exists.side_effect = lambda name: name != "hdparm"
        storage.dump_storage(self.directory)
        assert [path.name for path in self.directory.iterdir()] == ["smartctl"]

    def test_main(self) -> None:
        """Only the given disks are printed, or all disks and RAID devices by default."""
        storage.main(["/dev/sdb"])
        assert [call.args[0][-1] for call in self.run_command.call_args_list] == ["/dev/sdb", "/dev/sdb"]
        assert "# smartctl: /dev/sdb\nsmartctl 7.5\n\nModel: 123\n" in self.stdout.getvalue()
        self.run_cmd.return_value = "ARRAY /dev/md0 UUID=1\n"
        storage.main([])
        assert f"# smartctl: {DISK_PATH}\n" in self.stdout.getvalue()
        assert "# mdadm: /dev/md0\n" in self.stdout.getvalue()

    def test_main_no_disks(self) -> None:
        """Missing disks are reported as an error."""
        self.list_disks.return_value = []
        with pytest.raises(SystemExit, match="No storage devices"):
            storage.main([])

    def test_parse_mdadm_scan(self) -> None:
        """RAID devices are parsed and other lines are ignored."""
        text = "ARRAY /dev/md0 metadata=1.2 UUID=1:2\n   devices=/dev/sda1\nARRAY /dev/md/test UUID=3\n\n"
        assert storage.parse_mdadm_scan(text) == ["/dev/md0", "/dev/md/test"]
        assert storage.parse_mdadm_scan("") == []

    def test_smartctl_info(self) -> None:
        """The text and the JSON are obtained with a single command, and failures are reported."""
        assert storage.smartctl_info(DISK_PATH) == (
            {**SMARTCTL_DATA, "large": 1.0}, "smartctl 7.5\n\nModel: 123\n")
        assert list(self.directory.iterdir()) == []
        self.run_command.assert_called_once()
        assert self.run_command.call_args.args[0] == ["sudo", "smartctl", "--all", "--json=o", DISK_PATH]
        # Error messages would make the JSON invalid.
        assert self.run_command.call_args.kwargs["stderr"] is None
        assert f"Checking smartctl data for {DISK_PATH} failed" in self.stderr.getvalue()

    def test_smartctl_info_name(self) -> None:
        """The output files can be named, also if the name contains a dot."""
        storage.smartctl_info(DISK_PATH, output_dir=self.directory, name="ata-Model_1.2_start")
        assert sorted(path.name for path in self.directory.iterdir()) == [
            "ata-Model_1.2_start.json", "ata-Model_1.2_start.txt"]

    def test_smartctl_info_invalid(self) -> None:
        """Output that is not from smartctl is returned as text, and no JSON file is created for it."""
        self.run_command.side_effect = lambda command, **_: subprocess.CompletedProcess(command, 1, stdout="error")
        assert storage.smartctl_info(DISK_PATH) == ({}, "error")
        storage.smartctl_info(DISK_PATH, output_dir=self.directory)
        assert [path.name for path in self.directory.iterdir()] == ["ata-Model_123.txt"]
