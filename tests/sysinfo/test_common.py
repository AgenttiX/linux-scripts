"""Tests for ./agx_scripts/sysinfo/common.py."""

import unittest

from agx_scripts.sysinfo import common


class TestCommon(unittest.TestCase):
    """Tests for the shared parsing and formatting helpers."""

    def test_compress_ranges(self) -> None:
        """Consecutive numbers are compressed to ranges."""
        assert common.compress_ranges([5, 0, 1, 2, 6, 9]) == "0-2,5-6,9"
        assert common.compress_ranges([]) == ""

    def test_parse_cpu_list(self) -> None:
        """CPU lists are expanded."""
        assert common.parse_cpu_list("0-2,5,7-8\n") == [0, 1, 2, 5, 7, 8]
        assert common.parse_cpu_list("") == []
