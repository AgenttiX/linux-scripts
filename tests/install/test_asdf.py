"""Tests for ./agx_scripts/install/asdf.py."""

import unittest

from agx_scripts.install import asdf
from tests.install.helpers import HEADLESS_VM, KDE_LAPTOP


class AsdfTestCase(unittest.TestCase):
    """Tests for selecting the asdf plugins."""

    def test_plugins(self) -> None:
        """Check that headless systems get only the basic plugins and desktops get more."""
        assert asdf.get_plugins(HEADLESS_VM) == ["actionlint"]
        assert "protonge" in asdf.get_plugins(KDE_LAPTOP)
