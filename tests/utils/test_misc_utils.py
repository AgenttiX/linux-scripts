"""Tests for ./utils/misc_utils.py."""

import unittest

from utils import misc_utils as utils


class UtilsTestCase(unittest.TestCase):
    """Smoke tests for the miscellaneous utilities."""

    def test_apply_backspaces(self) -> None:
        """Check that erased progress indicators are removed."""
        assert utils.apply_backspaces("File ... 10%\b\b\b   \b\b\b50%\b\b\b   \b\b\bOK!") == "File ... OK!"
        assert utils.apply_backspaces("\b\btest") == "test"

    @staticmethod
    def test_print_info() -> None:
        """Check that printing info does not fail."""
        utils.print_info("test")
