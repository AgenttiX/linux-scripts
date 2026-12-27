"""Tests for ./agx_scripts/install/utils.py."""

import unittest

from agx_scripts.install import utils as install_utils
from tests.install.helpers import HEADLESS_VM, KDE_LAPTOP


class InstallUtilsTestCase(unittest.TestCase):
    """Tests for the shared install utilities."""

    def test_detect_chassis(self) -> None:
        """Check the chassis detection from machine-info and DMI data."""
        assert install_utils.detect_chassis("", "10\n", is_physical=True) == "laptop"
        assert install_utils.detect_chassis("", "3\n", is_physical=True) == "desktop"
        assert install_utils.detect_chassis("", "", is_physical=True) == ""
        assert install_utils.detect_chassis("", "10\n", is_physical=False) == "vm"
        assert install_utils.detect_chassis('CHASSIS="server"\n', "10\n", is_physical=True) == "server"

    def test_parse_os_release(self) -> None:
        """Check that os-release is parsed with comments, quotes and blank lines."""
        text = '# Comment\nNAME="Ubuntu"\nVERSION_ID="26.04"\nVERSION_CODENAME=resolute\nID_LIKE=\'debian\'\n\n'
        assert install_utils.parse_os_release(text) == {
            "NAME": "Ubuntu", "VERSION_ID": "26.04", "VERSION_CODENAME": "resolute", "ID_LIKE": "debian",
        }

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
