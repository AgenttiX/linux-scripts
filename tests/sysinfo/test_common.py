"""Tests for ./sysinfo/common.py."""

import tempfile
import unittest

from sysinfo import common


class TestCommon(unittest.TestCase):
    """Tests for the shared parsing and formatting helpers."""

    def test_compress_ranges(self) -> None:
        """Consecutive numbers are compressed to ranges."""
        assert common.compress_ranges([5, 0, 1, 2, 6, 9]) == "0-2,5-6,9"
        assert common.compress_ranges([]) == ""

    def test_format_bytes(self) -> None:
        """Sizes are formatted with binary units."""
        assert common.format_bytes(16 * 1024**3) == "16 GiB"
        assert common.format_bytes(1536 * 1024**2) == "1.5 GiB"
        assert common.format_bytes(512) == "512 B"

    def test_parse_cpu_list(self) -> None:
        """CPU lists are expanded."""
        assert common.parse_cpu_list("0-2,5,7-8\n") == [0, 1, 2, 5, 7, 8]
        assert common.parse_cpu_list("") == []

    def test_parse_size(self) -> None:
        """Sizes in decimal and binary units are parsed as binary units."""
        assert common.parse_size("16 GB") == 16 * 1024**3
        assert common.parse_size("24576 MiB") == 24 * 1024**3
        assert common.parse_size("No Module Installed") is None

    def test_run_to_file(self) -> None:
        """Only stdout is saved when stderr is excluded, and missing commands do not raise an error."""
        command = ["sh", "-c", "echo out; echo err >&2; exit 3"]
        for stderr, expected in ((True, b"out\nerr\n"), (False, b"out\n")):
            with self.subTest(stderr=stderr), tempfile.TemporaryFile() as file:
                assert common.run_to_file(command, file, stderr=stderr) == 3
                file.seek(0)
                assert file.read() == expected
        with tempfile.TemporaryFile() as file:
            assert common.run_to_file(["nonexistent-tool"], file) == 127

    def test_split_pci_name(self) -> None:
        """The lspci device name is split into the codename and the product name."""
        assert common.split_pci_name("GA102 [GeForce RTX 3090]") == ("GA102", "GeForce RTX 3090")
        assert common.split_pci_name("Vega 20 [Radeon VII] [66af]") == ("Vega 20", "Radeon VII")
        assert common.split_pci_name("Some device") == (None, "Some device")
        assert common.split_pci_name(None) == (None, None)
