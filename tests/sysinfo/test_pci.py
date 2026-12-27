"""Tests for ./agx_scripts/sysinfo/pci.py."""

import unittest

from agx_scripts.sysinfo import pci


class TestPCI(unittest.TestCase):
    """Tests for the PCI helpers."""

    def test_normalize_pci_address(self) -> None:
        """PCI addresses are converted to the sysfs format."""
        assert pci.normalize_pci_address("00000000:01:00.0") == "0000:01:00.0"

    def test_split_pci_name(self) -> None:
        """The lspci device name is split into the codename and the product name."""
        assert pci.split_pci_name("GA102 [GeForce RTX 3090]") == ("GA102", "GeForce RTX 3090")
        assert pci.split_pci_name("Vega 20 [Radeon VII] [66af]") == ("Vega 20", "Radeon VII")
        assert pci.split_pci_name("Some device") == (None, "Some device")
        assert pci.split_pci_name(None) == (None, None)
