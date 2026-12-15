"""Test zsh utilities."""

import os
import pathlib
import subprocess
import unittest

import pytest

from tests.utils import UTILS_ZSH


class ZshCustomUtilsTestCase(unittest.TestCase):
    """Tests for the Zsh utility functions."""

    @staticmethod
    def _run_function(name: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["zsh", "-c", f"source {UTILS_ZSH} && {name}"],
            capture_output=True,
            check=True,
            text=True,
        )

    def test_per_user_usage(self) -> None:
        """Check that the per-user resource usage has a header and the current user."""
        result = self._run_function("per-user-usage")
        lines = result.stdout.splitlines()
        assert len(lines) >= 1
        assert lines[0].split() == ["USER", "%CPU", "%MEM", "PROCESSES"]
        # The current user should always have at least one running process.
        assert pathlib.Path.home().name in result.stdout
        # Root has processes, and every process count is positive.
        assert "root" in [line.split()[0] for line in lines[1:]]
        assert all(int(line.split()[3]) > 0 for line in lines[1:])

    def test_active_users(self) -> None:
        """Check that the active users are the non-system users in alphabetical order."""
        result = self._run_function("active-users")
        lines = result.stdout.splitlines()
        assert lines[0].split() == ["USER", "%CPU", "%MEM", "PROCESSES"]
        users = [line.split()[0] for line in lines[1:]]
        assert users == sorted(users)
        assert "root" not in users
        if os.getuid() >= 1000:
            assert pathlib.Path.home().name in users

    def test_per_user_usage_unknown_option(self) -> None:
        """Check that an unknown option is an error."""
        with pytest.raises(subprocess.CalledProcessError):
            self._run_function("per-user-usage --no-such-option")
