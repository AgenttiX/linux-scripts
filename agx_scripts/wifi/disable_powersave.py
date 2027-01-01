#!/usr/bin/env python3
"""Disable Wi-Fi power saving for the given wireless interfaces, both for this boot and persistently.

Ubuntu enables Wi-Fi power saving for all NetworkManager connections by default
(``/etc/NetworkManager/conf.d/default-wifi-powersave-on.conf``).
With power saving, the adapter may sleep between the beacons of the access point,
which can cause packet loss and latency.

The script writes a NetworkManager config that disables power saving only for the given interfaces,
and disables power saving for the current connection with ``iw``, so that the connection is not interrupted.
The config is replaced on each run, so give all the interfaces at once.
The script re-runs itself with sudo when the changes require root privileges.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import logging
import pathlib
import shutil
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.files import write_if_changed
from agx_scripts.utils.misc import print_info
from agx_scripts.utils.root import rerun_as_root
from agx_scripts.utils.run import run
from agx_scripts.wifi.interfaces import WirelessInterface, list_wireless_interfaces

logger: logging.Logger = logging.getLogger(__name__)

# NetworkManager reads the files in alphabetical order, and the later files take precedence.
# This name and those given by other scripts have to sort after default-wifi-powersave-on.conf.
NM_CONF: pathlib.Path = pathlib.Path("/etc/NetworkManager/conf.d/wifi-powersave-off.conf")
# 2 = disable, 3 = enable
NM_POWERSAVE_DISABLE = 2
NM_POWERSAVE_ENABLE = 3
NM_POWERSAVE_NAMES: dict[str, int] = {"default": 0, "ignore": 1, "disable": 2, "enable": 3}


def disable_powersave(interfaces: Sequence[WirelessInterface], conf_path: pathlib.Path = NM_CONF) -> None:
    """Disable power saving both for the current connections and persistently. Must be run as root.

    :param interfaces: wireless interfaces
    :param conf_path: path to the NetworkManager config
    """
    # NetworkManager uses the config when it activates a connection.
    if write_nm_conf([iface.name for iface in interfaces], conf_path) and shutil.which("nmcli"):
        run(["nmcli", "general", "reload", "conf"])
    # Disable power saving for the current connection without reconnecting.
    for iface in interfaces:
        if get_power_save(iface.name):
            print_info(f"Disabling power saving for {iface.name} for the current connection.")
            run(["iw", "dev", iface.name, "set", "power_save", "off"])


def get_connection(iface: str) -> str | None:
    """Get the NetworkManager connection that is active on an interface.

    :param iface: interface name
    :return: connection name, or None if no connection is active
    """
    if not shutil.which("nmcli"):
        return None
    code, lines = run(
        ["nmcli", "-g", "GENERAL.CONNECTION", "device", "show", iface],
        check=False, get_output=True, print_output=False,
    )
    if code != 0 or not lines or not lines[0].strip():
        return None
    return lines[0].strip()


def get_connection_powersave(connection: str) -> int | None:
    """Get the power saving setting of a NetworkManager connection profile.

    :param connection: connection name
    :return: setting value (0 = default, 1 = ignore, 2 = disable, 3 = enable), or None if unknown
    """
    code, lines = run(
        ["nmcli", "-g", "802-11-wireless.powersave", "connection", "show", connection],
        check=False, get_output=True, print_output=False,
    )
    if code != 0 or not lines:
        return None
    return parse_nm_powersave(lines[0])


def get_power_save(iface: str) -> bool | None:
    """Get the current power saving state of an interface with ``iw``.

    :param iface: interface name
    :return: whether power saving is on, or None if it could not be read
    """
    code, lines = run(["iw", "dev", iface, "get", "power_save"], check=False, get_output=True, print_output=False)
    if code != 0:
        return None
    return parse_iw_power_save("\n".join(lines))


def nm_conf_content(iface_names: Sequence[str], name: str = NM_CONF.stem) -> str:
    """Get the content of the NetworkManager config that disables power saving for the given interfaces.

    :param iface_names: interface names
    :param name: name of the config, which has to be unique among the NetworkManager configs
    :return: file content
    """
    match_device = ",".join(f"interface-name:{name}" for name in sorted(iface_names))
    return (
        "# Disable Wi-Fi power saving, as it can cause packet loss and latency.\n"
        "# Created by linux-scripts/agx_scripts/wifi/disable_powersave.py\n"
        f"[connection-{name}]\n"
        f"match-device={match_device}\n"
        f"wifi.powersave={NM_POWERSAVE_DISABLE}\n"
    )


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse the command-line arguments.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :return: parsed arguments
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("interfaces", nargs="*", metavar="interface", help="Interface name, e.g. wlan0")
    parser.add_argument(
        "--status", action="store_true",
        help="Only print the current status without changing anything. Prints all the interfaces by default.")
    args = parser.parse_args(argv)
    if not args.interfaces and not args.status:
        parser.error("Give at least one interface. Run with --status to list them.")
    return args


def parse_iw_power_save(output: str) -> bool | None:
    """Parse the output of ``iw dev <iface> get power_save``.

    :param output: command output
    :return: whether power saving is on, or None if the output could not be parsed
    """
    for line in output.splitlines():
        if line.strip().lower().startswith("power save:"):
            value = line.split(":", 1)[1].strip().lower()
            if value in ("on", "off"):
                return value == "on"
    return None


def parse_nm_powersave(value: str) -> int | None:
    """Parse the value of ``802-11-wireless.powersave`` as printed by ``nmcli -g``.

    :param value: e.g. ``default``, ``3`` or ``3 (enable)``
    :return: numeric value, or None if it could not be parsed
    """
    first = value.strip().split(" ", 1)[0].lower()
    if first.isdigit():
        return int(first)
    return NM_POWERSAVE_NAMES.get(first)


def print_status(interfaces: Sequence[WirelessInterface], conf_path: pathlib.Path = NM_CONF) -> None:
    """Print the power saving configuration and state of the given interfaces.

    :param interfaces: wireless interfaces
    :param conf_path: path to the NetworkManager config
    """
    if conf_path.is_file():
        print_info(f"Config in {conf_path}:\n{conf_path.read_text().rstrip()}")
    else:
        print_info(f"Config {conf_path} does not exist.")
    for iface in interfaces:
        state = get_power_save(iface.name)
        state_text = "unknown" if state is None else ("on" if state else "off")
        print_info(f"\n{iface.name}: power saving is {state_text}.")
        connection = get_connection(iface.name)
        if connection is None:
            print_info("  No active connection.")
            continue
        profile_value = get_connection_powersave(connection)
        print_info(f"  Connection: {connection}, 802-11-wireless.powersave = {profile_value}")
        if profile_value == NM_POWERSAVE_ENABLE:
            print_info(
                "  Warning: the connection profile enables power saving explicitly, which overrides the config. "
                f"Fix it with: nmcli connection modify '{connection}' 802-11-wireless.powersave 0"
            )


def write_nm_conf(iface_names: Sequence[str], path: pathlib.Path = NM_CONF) -> bool:
    """Write the NetworkManager config that disables power saving for the given interfaces.

    :param iface_names: interface names
    :param path: path to the config file
    :return: whether the file was changed
    """
    return write_if_changed(path, nm_conf_content(iface_names, name=path.stem))


def main(argv: Sequence[str] | None = None) -> None:
    """Disable power saving and print the related information.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    """
    args = parse_args(argv)
    interfaces = list_wireless_interfaces()
    if args.interfaces:
        missing = set(args.interfaces) - {iface.name for iface in interfaces}
        if missing:
            print_info(f"Wireless interfaces were not found: {', '.join(sorted(missing))}")
            sys.exit(1)
        interfaces = [iface for iface in interfaces if iface.name in args.interfaces]
    if args.status:
        print_status(interfaces)
        return

    rerun_as_root(__file__, args.interfaces)
    disable_powersave(interfaces)
    print()
    print_status(interfaces)


if __name__ == "__main__":
    main()
