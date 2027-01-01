"""Tests for ./agx_scripts/frame/__main__.py."""

import contextlib
import io
import unittest
from unittest import mock

import pytest

from agx_scripts.frame import __main__ as frame_main
from agx_scripts.frame.utils import POWERSAVE_CONF
from agx_scripts.wifi.interfaces import WirelessInterface

FRAME = WirelessInterface(name="wlx1", phy="phy1", driver="rtw89_8852cu", usb_id="28de:2432")
INTEL = WirelessInterface(name="wlp1", phy="phy0", driver="iwlwifi", usb_id=None)


class FrameMainTestCase(unittest.TestCase):
    """Tests for configuring the Steam Frame adapter. Nothing is changed on the system."""

    def setUp(self) -> None:
        """Mock everything that reads or changes the system."""
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.interfaces: mock.MagicMock = self.enterContext(
            mock.patch.object(frame_main, "list_wireless_interfaces", return_value=[INTEL, FRAME]))
        self.rerun: mock.MagicMock = self.enterContext(mock.patch.object(frame_main, "rerun_as_root"))
        self.print_status: mock.MagicMock = self.enterContext(mock.patch.object(frame_main, "print_status"))
        self.select_country: mock.MagicMock = self.enterContext(
            mock.patch.object(frame_main.set_regdomain, "select_country", return_value="FI"))
        self.set_regdomain: mock.MagicMock = self.enterContext(
            mock.patch.object(frame_main.set_regdomain, "set_regdomain"))
        self.disable_powersave: mock.MagicMock = self.enterContext(
            mock.patch.object(frame_main.disable_powersave, "disable_powersave"))

    def test_main(self) -> None:
        """Check that the power saving is disabled only for the Steam Frame adapter."""
        frame_main.main(["--country", "FI"])
        self.rerun.assert_called_once_with(frame_main.__file__, ["--country", "FI"])
        self.set_regdomain.assert_called_once_with("FI")
        self.disable_powersave.assert_called_once_with([FRAME], POWERSAVE_CONF)

    def test_no_adapter(self) -> None:
        """Check that the regulatory domain is set even if the adapter is not plugged in."""
        self.interfaces.return_value = [INTEL]
        with pytest.raises(SystemExit):
            frame_main.main([])
        self.set_regdomain.assert_called_once_with("FI")
        self.disable_powersave.assert_not_called()

    def test_no_country(self) -> None:
        """Check that power saving is disabled even if the country cannot be detected."""
        self.select_country.side_effect = SystemExit(1)
        with pytest.raises(SystemExit):
            frame_main.main([])
        self.set_regdomain.assert_not_called()
        self.disable_powersave.assert_called_once()

    def test_status(self) -> None:
        """Check that nothing is changed when printing the status."""
        frame_main.main(["--status"])
        self.print_status.assert_called_once_with([INTEL, FRAME], [FRAME])
        self.rerun.assert_not_called()
        self.set_regdomain.assert_not_called()
        self.disable_powersave.assert_not_called()
