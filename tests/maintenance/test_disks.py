"""Tests for ./agx_scripts/maintenance/disks.py."""

import unittest
from unittest import mock

from agx_scripts.maintenance import disks


class ZerofreeTestCase(unittest.TestCase):
    """Tests for deciding whether to zero free disk space."""

    def test_not_requested_physical(self) -> None:
        """Check that physical machines are not zeroed by default and the user is not asked."""
        with mock.patch.object(disks, "is_virtual", return_value=False), \
                mock.patch.object(disks, "yes_or_no") as yes_or_no:
            assert not disks.should_zero_free_space(requested=False)
            yes_or_no.assert_not_called()

    def test_requested_virtual(self) -> None:
        """Check that virtual machines are zeroed without asking when requested."""
        with mock.patch.object(disks, "is_virtual", return_value=True), \
                mock.patch.object(disks, "yes_or_no") as yes_or_no, mock.patch("builtins.print"):
            assert disks.should_zero_free_space(requested=True)
            yes_or_no.assert_not_called()

    def test_not_requested_virtual_asks(self) -> None:
        """Check that the user is asked whether to zero a virtual machine."""
        with mock.patch.object(disks, "is_virtual", return_value=True), \
                mock.patch.object(disks, "yes_or_no", return_value=False), mock.patch("builtins.print"):
            assert not disks.should_zero_free_space(requested=False)
