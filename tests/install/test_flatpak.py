"""Tests for ./agx_scripts/install/flatpak.py."""

import dataclasses
import unittest

from agx_scripts.install import flatpak
from tests.install.helpers import HEADLESS_VM, KDE_LAPTOP


class FlatpakTestCase(unittest.TestCase):
    """Tests for selecting the Flatpak packages."""

    def test_headless(self) -> None:
        """Check that headless systems get no Flatpak packages."""
        assert flatpak.get_packages(HEADLESS_VM) == []

    def test_desktop(self) -> None:
        """Check that desktops get the desktop Flatpak packages."""
        packages = flatpak.get_packages(KDE_LAPTOP)
        assert "org.zotero.Zotero" in packages
        assert "com.slack.Slack" in packages
        assert "org.telegram.desktop" in packages

    def test_steamos(self) -> None:
        """Check that SteamOS gets its own package selection."""
        info = dataclasses.replace(KDE_LAPTOP, os_release={"NAME": "SteamOS"})
        packages = flatpak.get_packages(info)
        assert "org.keepassxc.KeePassXC" in packages
        assert "org.zotero.Zotero" in packages
        assert "com.slack.Slack" not in packages
