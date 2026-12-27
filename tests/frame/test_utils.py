"""Tests for ./agx_scripts/frame/utils.py."""

import pathlib
import tempfile
import types
import unittest

from tests.helpers import REPO_PATH, load_module

frame_utils: types.ModuleType = load_module("frame_utils", REPO_PATH / "agx_scripts" / "frame" / "utils.py")


class FrameUtilsTestCase(unittest.TestCase):
    """Tests for the shared Steam Frame helper functions."""

    def test_find_frame_adapters(self) -> None:
        """Check that only the Valve USB adapters are selected."""
        iface_cls = frame_utils.WirelessInterface
        frame = iface_cls(name="wlxb8d08fa7d250", phy="phy1", driver="rtw89_8852cu", usb_id="28de:2432")
        intel = iface_cls(name="wlp72s0", phy="phy0", driver="iwlwifi", usb_id=None)
        assert frame_utils.find_frame_adapters([intel, frame]) == [frame]

    def test_list_wireless_interfaces(self) -> None:
        """Check that the USB IDs and drivers are read from a fake sysfs tree."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            net = root / "net"
            # USB adapter: the device symlink points to the USB interface below the USB device.
            usb_dev = root / "usb" / "2-2"
            usb_iface = usb_dev / "2-2:1.0"
            usb_iface.mkdir(parents=True)
            (usb_dev / "idVendor").write_text("28de\n")
            (usb_dev / "idProduct").write_text("2432\n")
            driver = root / "drivers" / "rtw89_8852cu"
            driver.mkdir(parents=True)
            (usb_iface / "driver").symlink_to(driver)
            wlx = net / "wlx0"
            (wlx / "phy80211").mkdir(parents=True)
            (wlx / "phy80211" / "name").write_text("phy1\n")
            (wlx / "device").symlink_to(usb_iface)
            # PCI adapter without USB IDs.
            pci_dev = root / "pci" / "0000:48:00.0"
            pci_dev.mkdir(parents=True)
            wlp = net / "wlp0"
            (wlp / "phy80211").mkdir(parents=True)
            (wlp / "phy80211" / "name").write_text("phy0\n")
            (wlp / "device").symlink_to(pci_dev)
            # Wired interface.
            (net / "enp0").mkdir()

            interfaces = frame_utils.list_wireless_interfaces(net)

        assert interfaces == [
            frame_utils.WirelessInterface(name="wlp0", phy="phy0", driver=None, usb_id=None),
            frame_utils.WirelessInterface(name="wlx0", phy="phy1", driver="rtw89_8852cu", usb_id="28de:2432"),
        ]
        assert not interfaces[0].is_steam_frame_adapter
        assert interfaces[1].is_steam_frame_adapter
