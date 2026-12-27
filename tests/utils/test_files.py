"""Tests for ./agx_scripts/utils/files.py."""

import pathlib
import tempfile
import unittest
from unittest import mock

from agx_scripts.utils import files


class FilesTestCase(unittest.TestCase):
    """Tests for the file utilities."""

    def test_install_file(self) -> None:
        """Check that files are installed as root with the given mode."""
        with mock.patch.object(files, "run_interactive") as run:
            files.install_file(pathlib.Path("/source"), pathlib.Path("/target"), mode=0o755)
        run.assert_called_once_with(
            ["install", "-D", "-o", "root", "-g", "root", "-m", "755", "/source", "/target"], sudo=True)

    def test_write_file(self) -> None:
        """Check that files are written atomically with the given mode and without leftovers."""
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "sub" / "file"
            files.write_file(path, "test", mode=0o600)
            assert path.read_text() == "test"
            assert path.stat().st_mode & 511 == 384
            files.write_file(path, b"new")
            assert path.read_bytes() == b"new"
            assert list(path.parent.iterdir()) == [path]
