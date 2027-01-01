"""Tests for ./agx_scripts/utils/files.py."""

import pathlib
import tempfile
import unittest
from unittest import mock

from agx_scripts.utils import files


class FilesTestCase(unittest.TestCase):
    """Tests for the file utilities."""

    def test_edit_file(self) -> None:
        """Check that a file is written only if it changes, and that its permissions are preserved."""
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "file"
            path.write_text("old")
            path.chmod(0o600)
            assert files.edit_file(path, lambda text: text.replace("old", "new"))
            assert path.read_text() == "new"
            assert path.stat().st_mode & 0o777 == 0o600
            assert not files.edit_file(path, lambda text: text.replace("old", "new"))

    def test_install_file(self) -> None:
        """Check that files are installed as root with the given mode."""
        with mock.patch.object(files, "run_interactive") as run:
            files.install_file(pathlib.Path("/source"), pathlib.Path("/target"), mode=0o755)
        run.assert_called_once_with(
            ["install", "-D", "-o", "root", "-g", "root", "-m", "755", "/source", "/target"], sudo=True)

    def test_find_files_recursive(self) -> None:
        """Check that the matching files are found also in sub-directories."""
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "sub" / "a.jpg"
            path.parent.mkdir()
            path.touch()
            path.with_suffix(".txt").touch()
            assert files.find_files_recursive(temp_dir, "*.jpg") == [path]

    def test_write_atomically(self) -> None:
        """Check that the content is replaced while retaining the permissions and without leftovers."""
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "file"
            path.write_text("old")
            path.chmod(0o600)
            files.write_atomically(path, "new")
            assert path.read_text() == "new"
            assert path.stat().st_mode & 0o777 == 0o600
            assert list(path.parent.iterdir()) == [path]

    def test_write_if_changed(self) -> None:
        """Check that an up-to-date file is not rewritten."""
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "file"
            assert files.write_if_changed(path, "test")
            assert not files.write_if_changed(path, "test")
            assert files.write_if_changed(path, "new")
            assert path.read_text() == "new"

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
