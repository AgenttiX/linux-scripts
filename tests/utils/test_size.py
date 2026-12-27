"""Tests for ./agx_scripts/utils/size.py."""

import unittest

from agx_scripts.utils import size


class SizeTestCase(unittest.TestCase):
    """Tests for parsing and formatting data sizes."""

    def test_format_bytes(self) -> None:
        """Sizes are formatted with binary units."""
        assert size.format_bytes(16 * 1024**3) == "16 GiB"
        assert size.format_bytes(1536 * 1024**2) == "1.5 GiB"
        assert size.format_bytes(512) == "512 B"

    def test_parse_size(self) -> None:
        """Sizes in decimal and binary units are parsed as binary units."""
        assert size.parse_size("16 GB") == 16 * 1024**3
        assert size.parse_size("24576 MiB") == 24 * 1024**3
        assert size.parse_size("No Module Installed") is None
