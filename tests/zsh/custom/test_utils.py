"""Test zsh utilities."""

import os
import pathlib
import pwd
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest

import pytest

from tests.helpers import UTILS_ZSH


class ZshCustomUtilsTestCase(unittest.TestCase):
    """Tests for the Zsh utility functions."""

    @staticmethod
    def _run_function(name: str, path: str | None = None) -> subprocess.CompletedProcess[str]:
        # The PATH is set after sourcing, so that the utilities can be sourced with the full PATH.
        command = f"source {UTILS_ZSH} && {'PATH=' + shlex.quote(path) + ' && ' if path else ''}{name}"
        return subprocess.run(
            ["zsh", "-c", command],
            capture_output=True,
            check=True,
            text=True,
        )

    @classmethod
    def _users(cls, command: str) -> set[str]:
        # The header and the summary lines are left out.
        lines = cls._run_function(command).stdout.splitlines()[1:]
        return {line.split()[0] for line in lines} - {"OTHERS", "TOTAL"}

    @staticmethod
    def _usage_header() -> list[str]:
        gpu = ["%GPU", "VRAM"] if shutil.which("nvidia-smi") else []
        return ["USER", "%CPU", "%MEM", "MEM", *gpu, "PROCESSES"]

    def test_per_user_usage(self) -> None:
        """Check that the per-user resource usage has a header and the current user."""
        result = self._run_function("per-user-usage")
        lines = result.stdout.splitlines()
        assert len(lines) >= 1
        assert lines[0].split() == self._usage_header()
        # The current user should always have at least one running process.
        assert pathlib.Path.home().name in result.stdout
        # Root has processes, every process count is positive, and the memory is in GiB.
        assert "root" in [line.split()[0] for line in lines[1:]]
        assert all(int(line.split()[-1]) > 0 for line in lines[1:])
        assert all(re.fullmatch(r"\d+\.\dG", line.split()[3]) for line in lines[1:])

    def test_per_user_usage_without_nvidia_smi(self) -> None:
        """Check that the GPU columns are left out if nvidia-smi is not in PATH."""
        with tempfile.TemporaryDirectory() as tmp:
            for command in ("awk", "cut", "ps", "sort"):
                program = shutil.which(command)
                assert program is not None
                pathlib.Path(tmp, command).symlink_to(program)
            result = self._run_function("per-user-usage", path=tmp)
        lines = result.stdout.splitlines()
        assert lines[0].split() == ["USER", "%CPU", "%MEM", "MEM", "PROCESSES"]
        assert lines[-1].split()[0] == "TOTAL"
        assert all(len(line.split()) == 5 for line in lines[1:])

    def test_active_users(self) -> None:
        """Check that the active users are the non-system users, root and gdm in alphabetical order."""
        result = self._run_function("active-users")
        lines = result.stdout.splitlines()
        assert lines[0].split() == self._usage_header()
        names = [line.split()[0] for line in lines[1:]]
        assert names[-1] == "TOTAL"
        users = [name for name in names if name not in {"OTHERS", "TOTAL"}]
        # The summary lines are after the users.
        assert names[:len(users)] == users
        assert users == sorted(users)
        assert "root" in users
        if os.getuid() >= 1000:
            assert pathlib.Path.home().name in users
        # The other system users are left out.
        all_users = self._users("per-user-usage")
        system_users = all_users - set(users) - {"root", "gdm"}
        for user in system_users:
            assert pwd.getpwnam(user).pw_uid < 1000 or pwd.getpwnam(user).pw_uid == 65534

    def test_per_user_usage_total(self) -> None:
        """Check that the last line is the total of the other lines for both sort orders."""
        for command in ("per-user-usage", "active-users"):
            with self.subTest(command=command):
                rows = [line.split() for line in self._run_function(command).stdout.splitlines()[1:]]
                users, total = rows[:-1], rows[-1]
                assert total[0] == "TOTAL"
                assert int(total[-1]) == sum(int(row[-1]) for row in users)
                for col in range(1, len(total) - 1):
                    # Each printed value is rounded to one decimal.
                    expected = sum(float(row[col].rstrip("G")) for row in users)
                    assert float(total[col].rstrip("G")) == pytest.approx(expected, abs=0.05 * len(rows) + 1e-6)

    def test_per_user_usage_others(self) -> None:
        """Check that the users that --non-system leaves out are summed on the second to last line."""
        # Root has processes, and is left out here.
        result = self._run_function("per-user-usage --non-system --keep ''")
        rows = [line.split() for line in result.stdout.splitlines()]
        assert [row[0] for row in rows[-2:]] == ["OTHERS", "TOTAL"]
        assert int(rows[-2][-1]) > 0
        # Without --non-system, all users are listed.
        assert "OTHERS" not in self._run_function("per-user-usage").stdout

    def test_per_user_usage_keep(self) -> None:
        """Check that --keep replaces the system users that --non-system shows."""
        assert "root" not in self._users("per-user-usage --non-system --keep ''")
        assert "root" not in self._users("per-user-usage --non-system --keep=gdm")
        assert "root" in self._users("per-user-usage --non-system --keep=gdm,root")

    def test_per_user_usage_unknown_option(self) -> None:
        """Check that an unknown option is an error."""
        with pytest.raises(subprocess.CalledProcessError):
            self._run_function("per-user-usage --no-such-option")
