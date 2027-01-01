#!/usr/bin/env python3
"""Configure the Steam Frame wireless adapter: set the Wi-Fi regulatory domain and disable power saving.

The driver of the adapter (rtw89) does not set a country by itself, so most of its 5 and 6 GHz channels are restricted.
As the network of the headset is hidden, the adapter has to actively probe for it,
and therefore it cannot connect if the headset happens to pick one of those channels.
With power saving, the adapter may sleep between the beacons of the headset,
which causes packet loss and stutter in the video stream.

Usage: ``./agx_scripts/frame/__main__.py [--country FI]``, or ``python3 -m agx_scripts.frame [--country FI]``
in the repository directory.
See ``set_regdomain.py`` and ``disable_powersave.py`` in ``agx_scripts/wifi/`` for details.
The script re-runs itself with sudo when the changes require root privileges.
"""

import argparse
from collections.abc import Sequence
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.frame.utils import CONNECTION_NAME, POWERSAVE_CONF, find_frame_adapters
from agx_scripts.utils.misc import print_info
from agx_scripts.utils.root import rerun_as_root
from agx_scripts.wifi import disable_powersave, set_regdomain
from agx_scripts.wifi.interfaces import WirelessInterface, list_wireless_interfaces


def print_status(interfaces: Sequence[WirelessInterface], adapters: Sequence[WirelessInterface]) -> None:
    """Print the status of the regulatory domains and power saving.

    :param interfaces: all wireless interfaces
    :param adapters: Steam Frame adapters
    """
    print_info("\n=== Wi-Fi regulatory domain ===")
    set_regdomain.print_status(interfaces)
    print_info("\n=== Wi-Fi power saving ===")
    disable_powersave.print_status(adapters, POWERSAVE_CONF)
    print()
    if adapters:
        print_info(f"Steam Frame wireless adapter: {', '.join(iface.name for iface in adapters)}")
    else:
        print_info("The Steam Frame wireless adapter was not found. Is it plugged in?")


def main(argv: Sequence[str] | None = None) -> None:
    """Configure the Steam Frame wireless adapter and print the related information.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :raises SystemExit: if the country could not be detected or the adapter was not found
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--country",
        help="ISO 3166-1 alpha-2 country code, e.g. FI. Detected from the other Wi-Fi adapters by default.",
    )
    parser.add_argument("--status", help="Only print the current status without changing anything", action="store_true")
    args = parser.parse_args(argv)

    interfaces = list_wireless_interfaces()
    adapters = find_frame_adapters(interfaces)
    if args.status:
        print_status(interfaces, adapters)
        return

    rerun_as_root(__file__, ["--country", args.country] if args.country else [])

    failed = not adapters
    # Disable power saving even if the country cannot be detected.
    try:
        set_regdomain.set_regdomain(set_regdomain.select_country(args.country))
    except SystemExit:
        failed = True
    if adapters:
        disable_powersave.disable_powersave(adapters, POWERSAVE_CONF)

    print_status(interfaces, adapters)
    if failed:
        sys.exit(1)
    print_info("\nIf the adapter is still not connected, reconnect the headset or run:")
    print_info(f"nmcli connection up '{CONNECTION_NAME}'")


if __name__ == "__main__":
    main()
