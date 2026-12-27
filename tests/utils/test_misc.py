"""Tests for ./agx_scripts/utils/misc.py."""

import unittest

from agx_scripts.utils import misc


class UtilsTestCase(unittest.TestCase):
    """Smoke tests for the miscellaneous utilities."""

    def test_apply_backspaces(self) -> None:
        """Check that erased progress indicators are removed."""
        assert misc.apply_backspaces("File ... 10%\b\b\b   \b\b\b50%\b\b\b   \b\b\bOK!") == "File ... OK!"
        assert misc.apply_backspaces("\b\btest") == "test"

    @staticmethod
    def test_print_info() -> None:
        """Check that printing info does not fail."""
        misc.print_info("test")
