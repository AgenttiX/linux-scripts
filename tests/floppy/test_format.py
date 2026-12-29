"""Tests for ./agx_scripts/floppy/format.py. No commands are run."""

import pathlib
import subprocess
import unittest
from unittest import mock

import pytest

from agx_scripts.floppy import format as floppy_format

FD: pathlib.Path = pathlib.Path("/dev/fd0")
USB: pathlib.Path = pathlib.Path("/dev/sdx")


class CheckFloppyDriveTestCase(unittest.TestCase):
    """Tests for checking the type of the drive."""

    def test_names(self) -> None:
        """Only floppy and USB drives should be accepted."""
        for name, valid in (
                ("fd0", True), ("sdb", True), ("sdaa", True),
                ("nvme0n1", False), ("mmcblk0", False), ("sr0", False), ("dm-0", False)):
            device = pathlib.Path("/dev") / name
            with self.subTest(name=name), mock.patch.object(floppy_format, "check_disk", return_value=device):
                if valid:
                    assert floppy_format.check_floppy_drive(device) == device
                else:
                    with pytest.raises(SystemExit):
                        floppy_format.check_floppy_drive(device)


class FormatTestCase(unittest.TestCase):
    """Tests for formatting a floppy."""

    def setUp(self) -> None:
        """Mock the drive and running the commands."""
        self.commands: list[list[str]] = []
        self.failing: str | None = None
        self.medium: tuple[int, list[str]] = (0, ["1474560", "512"])
        self.bad_blocks: list[str] = []
        self.tools: set[str] = {"fdformat"}
        self.enterContext(mock.patch("builtins.print"))
        self.enterContext(mock.patch.object(floppy_format, "check_disk", side_effect=lambda path: path))
        self.enterContext(mock.patch.object(floppy_format, "command_exists", side_effect=lambda x: x in self.tools))
        self.ensure_command: mock.MagicMock = self.enterContext(
            mock.patch.object(floppy_format.apt, "ensure_command"))
        self.confirm: mock.MagicMock = self.enterContext(mock.patch.object(floppy_format, "confirm_erase"))
        self.enterContext(mock.patch.object(floppy_format, "run", side_effect=self._run))
        self.enterContext(mock.patch.object(floppy_format, "run_interactive", side_effect=self._run_interactive))

    def _run(self, command: list[str], **_kwargs: object) -> tuple[int, list[str]]:
        if command[0] == "blockdev":
            return self.medium
        self.commands.append(command)
        return 0, self.bad_blocks

    def _run_interactive(self, command: list[str], **_kwargs: object) -> int:
        self.commands.append(command)
        if command[0] == self.failing:
            raise subprocess.CalledProcessError(1, command)
        return 0

    def _tools_run(self) -> list[str]:
        return [command[0] for command in self.commands]

    def test_bad_blocks(self) -> None:
        """The number of bad blocks should be returned, and the file system should still be created."""
        self.bad_blocks = ["12", "13"]
        assert floppy_format.format_floppy(USB) == 2
        assert self._tools_run()[-1] == "mkfs.vfat"

    def test_ensure_tools(self) -> None:
        """The tools should depend on the type of the drive."""
        for device, tools, expected in (
                (USB, set(), ["ufiformat"]), (FD, {"fdformat"}, []), (FD, set(), ["superformat"])):
            with self.subTest(device=device, tools=tools):
                self.tools = tools
                self.ensure_command.reset_mock()
                floppy_format.ensure_tools(device)
                commands = [call.args[0] for call in self.ensure_command.call_args_list]
                assert commands == [*expected, "badblocks", "mkfs.vfat"]

    def test_failure(self) -> None:
        """The disk should not be processed further if formatting fails."""
        self.failing = "ufiformat"
        with pytest.raises(subprocess.CalledProcessError):
            floppy_format.format_floppy(USB)
        assert self._tools_run() == ["modprobe", "ufiformat"]

    def test_fd(self) -> None:
        """Floppies of true floppy drives should be formatted with fdformat, or superformat if it's not available."""
        floppy_format.format_floppy(FD)
        assert self.commands[0] == ["fdformat", "--repair", "10", str(FD)]
        assert self._tools_run() == ["fdformat", "badblocks", "mkfs.vfat"]

        self.commands.clear()
        self.tools = set()
        floppy_format.format_floppy(FD)
        assert self._tools_run() == ["superformat", "badblocks", "mkfs.vfat"]

    def test_main(self) -> None:
        """Nothing should be formatted without a confirmation."""
        self.confirm.side_effect = SystemExit
        with pytest.raises(SystemExit):
            floppy_format.main([str(USB)])
        assert self.commands == []

        self.confirm.side_effect = None
        floppy_format.main([str(USB)])
        assert "ufiformat" in self._tools_run()

    def test_read_medium(self) -> None:
        """Missing and unformatted floppies should not be considered readable."""
        assert floppy_format.read_medium(USB) == floppy_format.Medium(size=1474560, sector_size=512)
        for code, lines in ((1, []), (0, ["0", "512"])):
            with self.subTest(code=code, lines=lines):
                self.medium = (code, lines)
                assert floppy_format.read_medium(USB) is None

    def test_too_large(self) -> None:
        """Disks that are larger than floppies should never be formatted."""
        self.medium = (0, ["500107862016", "512"])
        with pytest.raises(SystemExit, match="too large"):
            floppy_format.format_floppy(USB)
        assert self.commands == []

    def test_unformatted(self) -> None:
        """An unformatted floppy cannot be read, but it should be possible to format it."""
        self.medium = (1, [])
        floppy_format.format_floppy(USB)
        assert self._tools_run() == ["modprobe", "ufiformat", "ufiformat", "badblocks", "mkfs.vfat"]
