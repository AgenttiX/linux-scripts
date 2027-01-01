"""Tests for ./agx_scripts/sysinfo/os.py."""

import unittest

from agx_scripts.sysinfo.os import os_release


class OSTestCase(unittest.TestCase):
    """Tests for the operating system information."""

    def test_os_release(self) -> None:
        """Check that os-release is parsed with comments, quotes and blank lines."""
        text = '# Comment\nNAME="Ubuntu"\nVERSION_ID="26.04"\nVERSION_CODENAME=resolute\nID_LIKE=\'debian\'\n\n'
        assert os_release(text) == {
            "NAME": "Ubuntu", "VERSION_ID": "26.04", "VERSION_CODENAME": "resolute", "ID_LIKE": "debian",
        }
