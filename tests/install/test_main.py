"""Tests for ./agx_scripts/install/__main__.py."""

import subprocess
import sys
import unittest

from tests.helpers import REPO_PATH


class InstallMainTestCase(unittest.TestCase):
    """Tests for running the install package as a program."""

    def test_arguments_are_passed(self) -> None:
        """Check that both "python -m agx_scripts.install" and the directory pass their arguments on."""
        # This combination fails in argument parsing, so nothing gets installed.
        for command in (["-m", "agx_scripts.install"], [str(REPO_PATH / "agx_scripts" / "install")]):
            with self.subTest(command=command):
                result = subprocess.run(
                    [sys.executable, *command, "--skip-sudo", "--sources"],
                    capture_output=True, check=False, cwd=REPO_PATH, text=True,
                )
                assert result.returncode == 2
                assert "cannot be used with --skip-sudo" in result.stderr
