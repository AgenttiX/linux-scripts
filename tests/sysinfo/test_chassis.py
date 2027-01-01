"""Tests for ./agx_scripts/sysinfo/chassis.py."""

import unittest

from agx_scripts.sysinfo.chassis import detect_chassis


class ChassisTestCase(unittest.TestCase):
    """Tests for detecting the chassis type."""

    def test_detect_chassis(self) -> None:
        """Check the chassis detection from machine-info and DMI data."""
        assert detect_chassis("", "10\n", is_physical=True) == "laptop"
        assert detect_chassis("", "3\n", is_physical=True) == "desktop"
        assert detect_chassis("", "", is_physical=True) == ""
        assert detect_chassis("", "10\n", is_physical=False) == "vm"
        assert detect_chassis('CHASSIS="server"\n', "10\n", is_physical=True) == "server"
