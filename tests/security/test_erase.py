"""Tests for the scripts of ./agx_scripts/security/ that erase disks. No commands are run."""

import os
import pathlib
import subprocess
import tempfile
import types
import unittest
from unittest import mock

import pytest

from agx_scripts.install import apt
from agx_scripts.security import erase_and_check_hdd, erase_and_check_usb, erase_nvme_ssd, erase_sata_ssd

DISK: pathlib.Path = pathlib.Path("/dev/test-disk")
HDPARM_OUTPUT: list[str] = [
    "Security: ",
    "\tMaster password revision code = 65534",
    "\t\tsupported",
    "\tnot\tenabled",
    "\tnot\tlocked",
    "\tnot\tfrozen",
    "\tnot\texpired: security count",
    "\t\tsupported: enhanced erase",
]


class EraseTestCase(unittest.TestCase):
    """Base class that mocks everything that has side effects."""

    module: types.ModuleType
    commands: list[list[str]]

    def setUp(self) -> None:
        """Mock the user, the disk and running the commands."""
        self.commands = []
        self.outputs: dict[str, tuple[int, list[str]]] = {}
        self.enterContext(mock.patch("builtins.print"))
        self.enterContext(mock.patch.object(os, "geteuid", return_value=0))
        self.enterContext(mock.patch.object(apt, "ensure_command"))
        for name in ("check_disk", "check_nvme"):
            if hasattr(self.module, name):
                self.enterContext(mock.patch.object(self.module, name, return_value=DISK))
        if hasattr(self.module, "setup_logging"):
            self.enterContext(mock.patch.object(self.module, "setup_logging"))
        self.confirm: mock.MagicMock = self.enterContext(mock.patch.object(self.module, "confirm_erase"))
        for name in ("run", "run_interactive", "run_live", "run_tee"):
            if hasattr(self.module, name):
                self.enterContext(mock.patch.object(self.module, name, side_effect=self._run))

    def _run(
            self, command: list[str], *_args: object, check: bool = False, get_output: bool = False,
            **_kwargs: object) -> int | tuple[int, list[str]]:
        self.commands.append(command)
        # The output is selected by any of the arguments.
        code, lines = next((self.outputs[arg] for arg in command if arg in self.outputs), (0, []))
        if check and code:
            raise subprocess.CalledProcessError(code, command)
        return (code, lines) if get_output else code

    def _ran(self, arg: str) -> bool:
        return any(arg in command for command in self.commands)


class EraseHddTestCase(EraseTestCase):
    """Tests for erasing hard disk drives."""

    module = erase_and_check_hdd

    def setUp(self) -> None:
        """Mock also the information of the disk, the time and the questions."""
        super().setUp()
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.data: dict[str, dict[str, int]] = {}
        self.enterContext(mock.patch.object(erase_and_check_hdd, "Disk"))
        self.enterContext(mock.patch.object(
            erase_and_check_hdd, "persistent_path", return_value="/dev/disk/by-id/ata-Model_1.2"))
        self.enterContext(mock.patch.object(erase_and_check_hdd, "hdparm_info", return_value="hdparm output"))
        self.smartctl_info: mock.MagicMock = self.enterContext(
            mock.patch.object(erase_and_check_hdd, "smartctl_info", side_effect=lambda *_, **__: (self.data, "")))
        self.enterContext(mock.patch.object(erase_and_check_hdd, "get_timestamp", side_effect=["start", "end"] * 3))
        self.rerun_as_root: mock.MagicMock = self.enterContext(
            mock.patch.object(erase_and_check_hdd, "rerun_as_root"))
        self.yes_or_no: mock.MagicMock = self.enterContext(
            mock.patch.object(erase_and_check_hdd, "yes_or_no", return_value=False))

    def _main(self) -> None:
        erase_and_check_hdd.main([str(DISK)], report_dir=self.directory)

    def test_healthy(self) -> None:
        """A healthy disk is erased without additional questions. A failed optional SMART command is not an issue."""
        for code in (0, 0b100):
            self.commands.clear()
            self.data = {"smartctl": {"exit_status": code}}
            with self.subTest(code=code):
                self._main()
                assert [command[0] for command in self.commands] == ["badblocks", "smartctl"]
        self.yes_or_no.assert_not_called()

    def test_files(self) -> None:
        """The files are named after the disk and the start and end times."""
        self.data = {"smartctl": {"exit_status": 0}}
        self._main()
        assert (self.directory / "hdparm" / "ata-Model_1.2_start.txt").read_text() == "hdparm output"
        assert str(self.directory / "badblocks" / "ata-Model_1.2_start.txt") in self.commands[0]
        assert self.smartctl_info.call_args_list == [
            mock.call("/dev/disk/by-id/ata-Model_1.2", output_dir=self.directory / "smartctl", name=name)
            for name in ("ata-Model_1.2_start", "ata-Model_1.2_end")]

    def test_root(self) -> None:
        """The directories are created as the user before switching to root."""
        self.rerun_as_root.side_effect = SystemExit
        with pytest.raises(SystemExit):
            self._main()
        assert sorted(path.name for path in self.directory.iterdir()) == ["badblocks", "hdparm", "smartctl"]
        self.rerun_as_root.assert_called_once_with(erase_and_check_hdd.__file__, [str(DISK)])
        assert not self.commands

    def test_errors(self) -> None:
        """The user is asked whether to erase a disk that has errors or the SMART data of which is not available."""
        for data in ({"smartctl": {"exit_status": code}} for code in (0b10, 0b1000, 0b1000000)):
            self.data = data
            with self.subTest(data=data), pytest.raises(SystemExit):
                erase_and_check_hdd.check_smart(self.data)
        self.data = {}
        with pytest.raises(SystemExit):
            self._main()
        assert not self.commands

    def test_declined(self) -> None:
        """Nothing is erased if the user declines."""
        self.data = {"smartctl": {"exit_status": 0}}
        self.confirm.side_effect = SystemExit
        with pytest.raises(SystemExit):
            self._main()
        assert not self.commands


class EraseNvmeTestCase(EraseTestCase):
    """Tests for erasing NVMe SSDs."""

    module = erase_nvme_ssd

    def setUp(self) -> None:
        """Mock also suspending and Secure Boot."""
        super().setUp()
        self.enterContext(mock.patch.object(erase_nvme_ssd.time, "sleep"))
        self.enterContext(mock.patch.object(erase_nvme_ssd, "yes_or_no", return_value=True))
        self.enterContext(mock.patch.object(erase_nvme_ssd, "ALLOW_TPM_PATH", pathlib.Path("/nonexistent")))
        self.run_cmd: mock.MagicMock = self.enterContext(mock.patch.object(erase_nvme_ssd, "run_cmd"))
        self.run_cmd.return_value = "SecureBoot disabled\n"

    def test_sanitize(self) -> None:
        """The drive is sanitized without suspending."""
        erase_nvme_ssd.main([str(DISK)])
        assert self._ran("sanitize")
        assert not self._ran("suspend")

    def test_locked(self) -> None:
        """A locked drive is retried after suspending, and then the user is asked for the PSID."""
        self.outputs["sanitize"] = (1, ["NVMe status: Access Denied: ..."])
        with pytest.raises(SystemExit, match="PSID"):
            erase_nvme_ssd.main([str(DISK)])
        assert [command[1] for command in self.commands if command[1] in ("sanitize", "suspend")] == [
            "sanitize", "suspend", "sanitize"]

    def test_sanitize_fails(self) -> None:
        """Other failures are not mistaken for a locked drive."""
        self.outputs["sanitize"] = (1, ["Invalid Field in Command"])
        with pytest.raises(SystemExit, match="failed"):
            erase_nvme_ssd.main([str(DISK)])
        assert not self._ran("suspend")

    def test_psid(self) -> None:
        """The PSID is used without sanitizing, and its success is checked from the output."""
        self.outputs["TEST-PSID"] = (0, ["- 14:06:39.709 INFO: revertTper completed successfully"])
        erase_nvme_ssd.main([str(DISK), "TEST-PSID"])
        assert not self._ran("sanitize")
        self.outputs["TEST-PSID"] = (0, ["NOT_AUTHORIZED"])
        with pytest.raises(SystemExit, match="failed"):
            erase_nvme_ssd.main([str(DISK), "TEST-PSID"])

    def test_secure_boot(self) -> None:
        """Sedutil is not used with Secure Boot."""
        self.run_cmd.return_value = "SecureBoot enabled\n"
        with pytest.raises(SystemExit, match="Secure Boot"):
            erase_nvme_ssd.main([str(DISK), "TEST-PSID"])
        assert not self._ran("TEST-PSID")


class EraseSataTestCase(EraseTestCase):
    """Tests for erasing SATA SSDs."""

    module = erase_sata_ssd

    def test_parse_status(self) -> None:
        """The security status is parsed from the output of hdparm."""
        status = erase_sata_ssd.SecurityStatus
        assert erase_sata_ssd.parse_status(HDPARM_OUTPUT) == status(enabled=False, enhanced_erase=True, frozen=False)
        assert erase_sata_ssd.parse_status(
            ["\t\tenabled", "\t\tfrozen", "\tnot\tsupported: enhanced erase"],
        ) == status(enabled=True, enhanced_erase=False, frozen=True)
        assert erase_sata_ssd.parse_status([]) == status(enabled=None, enhanced_erase=False, frozen=None)

    def test_erase(self) -> None:
        """The password is set before erasing, and enhanced erase is used only if it's supported."""
        for lines, option in (
            (HDPARM_OUTPUT, "--security-erase-enhanced"),
            (HDPARM_OUTPUT[:-1], "--security-erase"),
        ):
            self.commands.clear()
            self.outputs["-I"] = (0, lines)
            with self.subTest(option=option):
                erase_sata_ssd.main([str(DISK)])
                assert [command[3] for command in self.commands if len(command) > 3] == [
                    "--security-set-pass", option]

    def test_frozen(self) -> None:
        """Nothing is changed if the drive is frozen or its status is not known."""
        for lines in (["\t\tfrozen"], []):
            self.outputs["-I"] = (0, lines)
            with self.subTest(lines=lines), pytest.raises(SystemExit):
                erase_sata_ssd.main([str(DISK)])
        assert not self._ran("--security-set-pass")

    def test_erase_fails(self) -> None:
        """The user is told how to remove the password if erasing fails."""
        self.outputs["-I"] = (0, HDPARM_OUTPUT)
        self.outputs["--security-erase-enhanced"] = (5, [])
        with pytest.raises(SystemExit, match="--security-disable"):
            erase_sata_ssd.main([str(DISK)])


class EraseUsbTestCase(EraseTestCase):
    """Tests for erasing USB drives."""

    module = erase_and_check_usb

    def setUp(self) -> None:
        """Mock also partitioning and the mount point."""
        super().setUp()
        self.sfdisk: mock.MagicMock = self.enterContext(mock.patch.object(erase_and_check_usb.subprocess, "run"))
        self.enterContext(mock.patch.object(erase_and_check_usb.os, "sync"))
        self.enterContext(mock.patch.object(erase_and_check_usb.tempfile, "mkdtemp", return_value="/nonexistent/mnt"))

    def test_erase(self) -> None:
        """The drive is probed, formatted, tested and unmounted."""
        # Discarding is optional.
        self.outputs["blkdiscard"] = (1, [])
        erase_and_check_usb.main([str(DISK)])
        assert [command[0] for command in self.commands] == [
            "blkdiscard", "f3probe", "blkdiscard", "udevadm", "mkfs.vfat", "mount", "f3write", "f3read", "fstrim",
            "umount"]
        self.sfdisk.assert_called_once()

    def test_test_fails(self) -> None:
        """The drive is unmounted if the test fails."""
        self.outputs["f3read"] = (1, [])
        with pytest.raises(subprocess.CalledProcessError):
            erase_and_check_usb.main([str(DISK)])
        assert self.commands[-1][0] == "umount"

    def test_declined(self) -> None:
        """Nothing is run if the user declines."""
        self.confirm.side_effect = SystemExit
        with pytest.raises(SystemExit):
            erase_and_check_usb.main([str(DISK)])
        assert not self.commands

    def test_partition_path(self) -> None:
        """The partition names depend on the type of the disk."""
        for disk, partition in (("sda", "sda1"), ("mmcblk0", "mmcblk0p1")):
            assert erase_and_check_usb.partition_path(pathlib.Path("/dev") / disk) == pathlib.Path("/dev") / partition


# The base class has no tests of its own.
del EraseTestCase
