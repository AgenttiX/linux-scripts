"""Tests for ./agx_scripts/maintenance/bleachbit.py."""

import unittest
from unittest import mock

from agx_scripts.maintenance import bleachbit


class BleachbitTestCase(unittest.TestCase):
    """Tests for the BleachBit command."""

    def test_command_default(self) -> None:
        """Check that only the default cleaners are used by default."""
        command = bleachbit.bleachbit_command(deep=False, firefox=False, thunderbird=False, root=False)
        assert command == ["bleachbit", "--clean", *bleachbit.BLEACHBIT_FEATURES]

    def test_command_all(self) -> None:
        """Check that all the optional cleaners are added when requested."""
        command = bleachbit.bleachbit_command(deep=True, firefox=True, thunderbird=True, root=True)
        for feature in (
                *bleachbit.BLEACHBIT_DEEP, *bleachbit.BLEACHBIT_FIREFOX,
                *bleachbit.BLEACHBIT_ROOT, *bleachbit.BLEACHBIT_THUNDERBIRD):
            assert feature in command

    def test_command_filters_unavailable(self) -> None:
        """Check that the options missing from the installed BleachBit are skipped."""
        available = {"firefox.cache", "openofficeorg.cache", "system.tmp"}
        with mock.patch.object(bleachbit, "BLEACHBIT_FEATURES", [
                "firefox.cache", "firefox.vacuum", "libreoffice.*", "openofficeorg.*", "system.tmp"]):
            command = bleachbit.bleachbit_command(
                deep=False, firefox=False, thunderbird=False, root=False, available=available)
        assert command == ["bleachbit", "--clean", "firefox.cache", "openofficeorg.*", "system.tmp"]

    def test_available_options(self) -> None:
        """Check that the cleaner list of BleachBit is parsed."""
        result = mock.Mock(stdout="adobe_reader.cache\nopenofficeorg.recent_documents\n\n")
        with mock.patch.object(bleachbit.sp, "run", return_value=result):
            assert bleachbit.available_options() == {"adobe_reader.cache", "openofficeorg.recent_documents"}
