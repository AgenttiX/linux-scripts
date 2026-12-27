"""Tests for ./agx_scripts/utils/read.py."""

import pathlib
import tempfile
import unittest

from agx_scripts.utils import read


class ReadTestCase(unittest.TestCase):
    """Tests for reading values from files."""

    def test_read(self) -> None:
        """Values are stripped and parsed, and missing files and invalid values result in None."""
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "value"
            assert read.read_text(path) is None
            assert read.read_int(path) is None
            path.write_text("0x10\n")
            assert read.read_text(path) == "0x10"
            assert read.read_int(path) == 16
            path.write_text("text")
            assert read.read_int(path) is None
