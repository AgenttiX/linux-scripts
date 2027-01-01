"""Utilities for the Steam Frame wireless adapter."""

from collections.abc import Iterable
import pathlib

from agx_scripts.wifi.interfaces import WirelessInterface

#: Name of the NetworkManager connection to the headset
CONNECTION_NAME = "Steam Frame Wireless Adapter"
#: This name has to sort after default-wifi-powersave-on.conf, as the later files take precedence.
POWERSAVE_CONF: pathlib.Path = pathlib.Path("/etc/NetworkManager/conf.d/steam-frame-wifi-powersave.conf")
VALVE_USB_VENDOR = "28de"


def find_frame_adapters(interfaces: Iterable[WirelessInterface]) -> list[WirelessInterface]:
    """Find the Steam Frame wireless adapters, i.e. the USB Wi-Fi adapters by Valve.

    :param interfaces: wireless interfaces
    :return: Steam Frame adapters
    """
    return [iface for iface in interfaces if iface.usb_id and iface.usb_id.startswith(f"{VALVE_USB_VENDOR}:")]
