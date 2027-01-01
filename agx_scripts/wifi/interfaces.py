"""Utilities for the wireless network interfaces."""

from __future__ import annotations

import dataclasses
import pathlib

SYSFS_NET: pathlib.Path = pathlib.Path("/sys/class/net")


@dataclasses.dataclass(frozen=True, slots=True)
class WirelessInterface:
    """A wireless network interface."""

    name: str
    phy: str
    driver: str | None
    #: Vendor and product IDs for USB adapters, e.g. ``28de:2432``
    usb_id: str | None


def list_wireless_interfaces(sysfs_net: pathlib.Path = SYSFS_NET) -> list[WirelessInterface]:
    """List the wireless network interfaces.

    :param sysfs_net: path to ``/sys/class/net``
    :return: wireless interfaces sorted by name
    """
    interfaces: list[WirelessInterface] = []
    for phy_name_path in sorted(sysfs_net.glob("*/phy80211/name")):
        iface = phy_name_path.parent.parent
        device = iface / "device"
        driver_path = device / "driver"
        driver = driver_path.resolve().name if driver_path.exists() else None
        # For USB devices, the device symlink points to the USB interface,
        # and the vendor and product IDs are in the parent USB device.
        vendor_path = device / ".." / "idVendor"
        product_path = device / ".." / "idProduct"
        usb_id = None
        if vendor_path.is_file() and product_path.is_file():
            usb_id = f"{vendor_path.read_text().strip()}:{product_path.read_text().strip()}"
        interfaces.append(WirelessInterface(
            name=iface.name,
            phy=phy_name_path.read_text().strip(),
            driver=driver,
            usb_id=usb_id,
        ))
    return interfaces
