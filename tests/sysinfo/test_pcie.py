"""Tests for ./sysinfo/pcie.py."""

import unittest

from sysinfo import common, pcie


class TestPCIe(unittest.TestCase):
    """Tests for the PCIe helpers."""

    def test_pcie(self) -> None:
        """PCIe link speeds are converted to versions."""
        assert pcie.pcie_generation("16.0 GT/s PCIe") == 4
        assert pcie.pcie_generation("2.5 GT/s PCIe") == 1
        assert pcie.pcie_generation("Unknown") is None
        assert pcie.pcie_text("8.0 GT/s PCIe", 16) == "PCIe 3.0 x16"
        assert common.normalize_pci_address("00000000:01:00.0") == "0000:01:00.0"
