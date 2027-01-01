"""Tests for ./agx_scripts/wifi/interfaces.py."""

import pathlib
import tempfile
import unittest

from agx_scripts.wifi import interfaces as wifi_interfaces


class InterfacesTestCase(unittest.TestCase):
    """Tests for the wireless interface utilities."""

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

            interfaces = wifi_interfaces.list_wireless_interfaces(net)

        assert interfaces == [
            wifi_interfaces.WirelessInterface(name="wlp0", phy="phy0", driver=None, usb_id=None),
            wifi_interfaces.WirelessInterface(name="wlx0", phy="phy1", driver="rtw89_8852cu", usb_id="28de:2432"),
        ]
