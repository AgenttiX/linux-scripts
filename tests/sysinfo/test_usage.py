"""Tests for ./agx_scripts/sysinfo/usage.py."""

import contextlib
import getpass
import io
import unittest
from unittest import mock

import pytest

from agx_scripts.sysinfo import usage
from agx_scripts.utils.run import run_cmd

PMON: str = """\
# gpu         pid   type     sm    mem    enc    dec    jpg    ofa     fb   ccpm    command
# Idx           #    C/G      %      %      %      %      %      %     MB     MB    name
    0         11     G      -      -      -      -      -      -      4      0    kwin_wayland
    0         12     C     50      1      -      -      -      -   1024      0    python3
    1         12     C     25      1      -      -      -      -   1020      0    python3
    2          -     -      -      -      -      -      -      -      -      -    -
"""
PS: str = """\
    0 root    1 1048576  1.0  2.0
  120 gdm    10  524288  0.5  0.5
  130 www    13  524288  2.0  0.5
65534 nobody 14       0  0.0  0.0
 1000 zoe    11 2097152 10.0  4.0
 1001 adam   12 1048576  3.0  2.0
 1001 adam   15       0  1.0  0.0
"""


class UsageTestCase(unittest.TestCase):
    """Tests for the resource usage of each user."""

    def setUp(self) -> None:
        """Mock the outputs of the commands."""
        self.command_exists: mock.MagicMock = self.enterContext(mock.patch.object(usage, "command_exists"))
        self.run_cmd: mock.MagicMock = self.enterContext(mock.patch.object(
            usage, "run_cmd", side_effect=lambda command: PMON if command[0] == "nvidia-smi" else PS))

    @staticmethod
    def rows(*args: str) -> list[list[str]]:
        """Get the columns of each line of the table.

        :param args: command-line arguments
        :return: columns of each line
        """
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            usage.main(args)
        return [line.split() for line in stdout.getvalue().splitlines()]

    def test_all_users(self) -> None:
        """All users are sorted by the CPU usage, and the total is on the last line."""
        assert self.rows() == [
            ["USER", "%CPU", "%MEM", "MEM", "%GPU", "VRAM", "PROCESSES"],
            ["zoe", "10.0", "4.0", "2.0G", "0.0", "0.0G", "1"],
            ["adam", "4.0", "2.0", "1.0G", "75.0", "2.0G", "2"],
            ["www", "2.0", "0.5", "0.5G", "0.0", "0.0G", "1"],
            ["root", "1.0", "2.0", "1.0G", "0.0", "0.0G", "1"],
            ["gdm", "0.5", "0.5", "0.5G", "0.0", "0.0G", "1"],
            ["nobody", "0.0", "0.0", "0.0G", "0.0", "0.0G", "1"],
            ["TOTAL", "17.5", "9.0", "5.0G", "75.0", "2.0G", "7"],
        ]

    def test_non_system(self) -> None:
        """The system users that are not kept are summed on the line OTHERS."""
        for args, expected in (
            ([], ["adam", "gdm", "root", "zoe", "OTHERS", "TOTAL"]),
            (["--keep", ""], ["adam", "zoe", "OTHERS", "TOTAL"]),
            (["--keep=www,root"], ["adam", "root", "www", "zoe", "OTHERS", "TOTAL"]),
        ):
            with self.subTest(args=args):
                rows = self.rows("--non-system", "--sort-by-name", *args)
                assert [row[0] for row in rows[1:]] == expected
                assert sum(int(row[-1]) for row in rows[1:-1]) == int(rows[-1][-1]) == 7

    def test_ps_fails(self) -> None:
        """A missing output of ps is an error."""
        self.run_cmd.side_effect = None
        self.run_cmd.return_value = None
        with pytest.raises(SystemExit, match="ps"):
            usage.main([])

    def test_real_processes(self) -> None:
        """The output of the real ps can be parsed, and it has the current user."""
        self.command_exists.return_value = False
        self.run_cmd.side_effect = run_cmd
        names = [row[0] for row in self.rows()]
        assert getpass.getuser() in names
        assert names[-1] == "TOTAL"

    def test_without_nvidia_smi(self) -> None:
        """The GPU columns are left out if nvidia-smi is not available."""
        self.command_exists.return_value = False
        rows = self.rows()
        assert rows[0] == ["USER", "%CPU", "%MEM", "MEM", "PROCESSES"]
        assert {len(row) for row in rows} == {5}
