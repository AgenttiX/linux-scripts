"""Tests for ./agx_scripts/utils/files.py."""

import pathlib
import tempfile
import unittest

from agx_scripts.utils import files


class FilesTestCase(unittest.TestCase):
    """Tests for the file utilities."""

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
