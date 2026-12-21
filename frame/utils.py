"""Shared code for the Steam Frame scripts."""

from __future__ import annotations

import dataclasses
import logging
import pathlib

logger: logging.Logger = logging.getLogger(__name__)

SYSFS_NET: pathlib.Path = pathlib.Path("/sys/class/net")
VALVE_USB_VENDOR = "28de"


@dataclasses.dataclass(frozen=True, slots=True)
class WirelessInterface:
    """A wireless network interface."""

    name: str
    phy: str
    driver: str | None
    usb_id: str | None

    @property
    def is_steam_frame_adapter(self) -> bool:
        """Whether this is a Valve USB adapter, i.e. the Steam Frame wireless adapter."""
        return self.usb_id is not None and self.usb_id.startswith(f"{VALVE_USB_VENDOR}:")


def find_frame_adapters(interfaces: list[WirelessInterface]) -> list[WirelessInterface]:
    """Find the Steam Frame wireless adapters.

    :param interfaces: wireless interfaces
    :return: Steam Frame adapters
    """
    return [iface for iface in interfaces if iface.is_steam_frame_adapter]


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
