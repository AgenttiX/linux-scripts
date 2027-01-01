"""Tests for ./agx_scripts/frame/utils.py."""

import unittest

from agx_scripts.frame import utils
from agx_scripts.wifi.interfaces import WirelessInterface


class FrameUtilsTestCase(unittest.TestCase):
    """Tests for the Steam Frame utilities."""

    def test_conf_sorts_after_ubuntu_default(self) -> None:
        """Check that the config overrides Ubuntu's default, as NetworkManager reads the files alphabetically."""
        assert utils.POWERSAVE_CONF.name > "default-wifi-powersave-on.conf"

    def test_find_frame_adapters(self) -> None:
        """Check that only the Valve USB adapters are selected."""
        frame = WirelessInterface(name="wlxb8d08fa7d250", phy="phy1", driver="rtw89_8852cu", usb_id="28de:2432")
        intel = WirelessInterface(name="wlp72s0", phy="phy0", driver="iwlwifi", usb_id=None)
        other = WirelessInterface(name="wlan0", phy="phy2", driver="mt7921u", usb_id="0e8d:7961")
        assert utils.find_frame_adapters([intel, frame, other]) == [frame]
