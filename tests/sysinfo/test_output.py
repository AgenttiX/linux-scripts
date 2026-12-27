"""Tests for ./agx_scripts/sysinfo/output.py."""

import unittest

from agx_scripts.sysinfo import output


class TestOutput(unittest.TestCase):
    """Tests for the output formatting."""

    def test_label(self) -> None:
        """Field names are converted to labels with the correct acronyms."""
        assert output.label("pcie_link_max") == "PCIe link max"
        assert output.label("vram_type") == "VRAM type"
        assert output.label("gpus") == "GPUs"
