"""Tests for ./agx_scripts/floppy/backup.py. No commands are run."""

import csv
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.floppy import backup
from agx_scripts.floppy.format import Medium

DEVICE: pathlib.Path = pathlib.Path("/dev/sdx")
MEDIUM: Medium = Medium(size=1474560, sector_size=512)

# These have been created with ddrescue 1.30. The unreadable sectors have been simulated with its test mode.
MAP_COMPLETE: str = """\
# Mapfile. Created by GNU ddrescue version 1.30
# Command line: ddrescue -d -b 512 -r 3 a.img out.img out.map
# Start time:   2026-12-30 01:39:38
# Current time: 2026-12-30 01:39:38
# Finished
# current_pos  current_status  current_pass
0x00160000     +               1
#      pos        size  status
0x00000000  0x00168000  +
"""
MAP_UNREADABLE: str = """\
# Mapfile. Created by GNU ddrescue version 1.30
# Command line: ddrescue -d -b 512 -r 3 -H simmap a.img bad.img bad.map
# Start time:   2026-12-30 01:41:51
# Current time: 2026-12-30 01:41:51
# Finished
# current_pos  current_status  current_pass
0x00002200     +               3
#      pos        size  status
0x00000000  0x00002000  +
0x00002000  0x00000400  -
0x00002400  0x00165C00  +
"""


class BackupTestCase(unittest.TestCase):
    """Tests for backing up floppies."""

    def setUp(self) -> None:
        """Mock the drive, the user and running the commands."""
        self.directory: pathlib.Path = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory())) / "backup"
        self.map_text: str = MAP_COMPLETE
        self.image_size: int = MEDIUM.size
        self.codes: dict[str, int] = {}
        self.commands: list[str] = []
        self.enterContext(mock.patch("builtins.print"))
        self.input: mock.MagicMock = self.enterContext(mock.patch("builtins.input"))
        self.enterContext(mock.patch.object(os, "geteuid", return_value=1000))
        self.enterContext(mock.patch.object(backup.apt, "ensure_command"))
        self.enterContext(mock.patch.object(backup, "ensure_tools"))
        self.enterContext(mock.patch.object(backup, "check_floppy_drive", side_effect=lambda path: path))
        self.read_medium: mock.MagicMock = self.enterContext(
            mock.patch.object(backup, "read_medium", return_value=MEDIUM))
        self.format: mock.MagicMock = self.enterContext(
            mock.patch.object(backup, "format_floppy", side_effect=self._format))
        self.enterContext(mock.patch.object(backup, "run_interactive", side_effect=self._run))
        self.yes_or_no: mock.MagicMock = self.enterContext(
            mock.patch.object(backup, "yes_or_no", return_value=False))

    def _format(self, _device: pathlib.Path) -> int:
        self.commands.append("format")
        return 0

    def _main(self, *answers: str) -> None:
        self.input.side_effect = [*answers, KeyboardInterrupt]
        backup.main([str(DEVICE)], directory=self.directory)

    def _rows(self) -> list[dict[str, str]]:
        with open(self.directory / backup.CSV_NAME, encoding="utf-8", newline="") as file:
            return list(csv.DictReader(file))

    def _run(self, command: list[str], **_kwargs: object) -> int:
        self.commands.append(command[0])
        code = self.codes.get(command[0], 0)
        if command[0] == "ddrescue":
            pathlib.Path(command[-2]).write_bytes(bytes(self.image_size))
            pathlib.Path(command[-1]).write_text(self.map_text, encoding="utf-8")
        return code

    def test_check_name(self) -> None:
        """Invalid names and those that are in use should be rejected."""
        self.directory.mkdir()
        for name in ("directory", "image.img", "map.map"):
            (self.directory / name).touch()
        for name in ("", ".", "..", ".hidden", "a/b", "a\x1b", backup.CSV_NAME, "directory", "image", "map"):
            with self.subTest(name=name):
                assert backup.check_name(name, self.directory) is not None
        assert backup.check_name("Työt 1-2", self.directory) is None

    def test_count_unreadable_sectors(self) -> None:
        """Everything that has not been copied should be counted, also if it's missing from the map."""
        assert backup.count_unreadable_sectors(MAP_COMPLETE, MEDIUM) == 0
        assert backup.count_unreadable_sectors(MAP_UNREADABLE, MEDIUM) == 2
        assert backup.count_unreadable_sectors(MAP_UNREADABLE, Medium(size=1474560, sector_size=1024)) == 1
        assert backup.count_unreadable_sectors("", MEDIUM) == 2880
        assert backup.count_unreadable_sectors("0x0 ? 1\n0x0 0x168000 ?\n", MEDIUM) == 2880

    def test_extraction_failure(self) -> None:
        """A complete image should be sufficient for formatting the floppy."""
        self.codes["7z"] = 2
        self._main("Disk", "")
        row, = self._rows()
        assert (row["backup_successful"], row["extracted"], row["format_run"]) == ("True", "False", "True")
        assert not (self.directory / "Disk").exists()

    def test_format_failure(self) -> None:
        """A failure in formatting should be saved to the CSV file."""
        for error in (subprocess.CalledProcessError(1, "ufiformat"), SystemExit("in use")):
            with self.subTest(error=error):
                self.format.side_effect = error
                self._main(f"Disk {type(error).__name__}", "")
                row = self._rows()[-1]
                assert (row["format_run"], row["format_successful"], row["format_bad_blocks"]) == ("True", "False", "")

    def test_format_interrupted(self) -> None:
        """The row should be saved even if formatting is interrupted, as the floppy may have been erased."""
        self.format.side_effect = KeyboardInterrupt
        self._main("Disk", "")
        row, = self._rows()
        assert (row["backup_successful"], row["format_run"], row["format_successful"]) == ("True", "True", "False")

    def test_multiple(self) -> None:
        """Multiple floppies should be backed up, and each of them formatted only after its backup."""
        # The name of the first floppy is first offered also for the second one.
        self._main("Disk 1", 'Notes, with "quotes"', "", "Disk 1", "Disk 2", "")
        rows = self._rows()
        assert [row["name"] for row in rows] == ["Disk 1", "Disk 2"]
        assert rows[0]["description"] == 'Notes, with "quotes"'
        assert (rows[0]["total_sectors"], rows[0]["unreadable_sectors"]) == ("2880", "0")
        assert (rows[0]["format_successful"], rows[0]["format_bad_blocks"]) == ("True", "0")
        assert self.commands == ["ddrescue", "7z", "format"] * 2
        assert (self.directory / "Disk 1.img").stat().st_size == MEDIUM.size
        assert (self.directory / "Disk 2").is_dir()
        self.yes_or_no.assert_not_called()

    def test_not_inserted(self) -> None:
        """The user should be asked to insert a floppy before asking for its name."""
        self.read_medium.side_effect = [None, None, MEDIUM, MEDIUM]
        self._main("", "", "Disk", "")
        assert "Insert" in self.input.call_args_list[0].args[0]
        assert "Name" in self.input.call_args_list[2].args[0]
        assert len(self._rows()) == 1

    def test_root(self) -> None:
        """The script should not be run as root, as the files would be saved to the wrong home directory."""
        with mock.patch.object(os, "geteuid", return_value=0), pytest.raises(SystemExit):
            self._main()

    def test_unreadable(self) -> None:
        """The user should be asked after the backup whether to format a floppy that has unreadable sectors."""
        self.map_text = MAP_UNREADABLE
        for answer in (False, True):
            with self.subTest(answer=answer):
                self.commands.clear()
                self.yes_or_no.reset_mock()
                self.yes_or_no.side_effect = lambda answer=answer: self.commands.append("ask") or answer
                self._main(f"Disk {answer}", "")
                assert self.commands == ["ddrescue", "7z", "ask", *(["format"] if answer else [])]
                row = self._rows()[-1]
                assert (row["backup_successful"], row["unreadable_sectors"]) == ("False", "2")
                assert (row["format_run"], row["format_successful"]) == (str(answer), "True" if answer else "")

    def test_unsuccessful(self) -> None:
        """The floppy must not be formatted without asking if the image is not complete."""
        for name, map_text, image_size, code, unreadable in (
                ("truncated", MAP_COMPLETE, MEDIUM.size - 512, 0, ""),
                ("empty map", "", 0, 0, "2880"),
                ("failure", MAP_COMPLETE, MEDIUM.size, 1, "")):
            with self.subTest(name=name):
                self.map_text = map_text
                self.image_size = image_size
                self.codes["ddrescue"] = code
                self.yes_or_no.reset_mock()
                self._main(name, "")
                row = self._rows()[-1]
                assert row["name"] == name
                assert (row["backup_successful"], row["format_run"], row["format_successful"]) == ("False", "False", "")
                assert row["unreadable_sectors"] == unreadable
                assert self.yes_or_no.called == bool(unreadable)
        self.format.assert_not_called()
