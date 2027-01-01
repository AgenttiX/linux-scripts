"""Tests for ./agx_scripts/install/utils.py."""

import unittest

from agx_scripts.install import utils as install_utils
from tests.install.helpers import HEADLESS_VM, KDE_LAPTOP


class InstallUtilsTestCase(unittest.TestCase):
    """Tests for the shared install utilities."""

    def test_system_info_desktop(self) -> None:
        """Check the desktop and laptop properties of the system info."""
        assert not HEADLESS_VM.is_desktop
        assert not HEADLESS_VM.is_laptop
        assert KDE_LAPTOP.is_desktop
        assert KDE_LAPTOP.is_laptop

    def test_system_info_detect(self) -> None:
        """Check that the system info of the running system can be detected."""
        info = install_utils.SystemInfo.detect(desktop_env="")
        assert not info.is_desktop
        assert info.arch
