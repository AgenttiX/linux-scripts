"""PCI device addresses and names."""

from __future__ import annotations

import re

from agx_scripts.utils.run import run_cmd

#: PCI device address format
PCI_ADDRESS: re.Pattern[str] = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")


def normalize_pci_address(address: str) -> str:
    """Convert a PCI address such as "00000000:01:00.0" to the sysfs format "0000:01:00.0".

    :param address: PCI address
    :return: normalized address
    """
    address = address.strip().lower()
    if match := re.match(r"^([0-9a-f]+):([0-9a-f]{2}):([0-9a-f]{2})\.([0-7])$", address):
        return f"{int(match.group(1), 16):04x}:{match.group(2)}:{match.group(3)}.{match.group(4)}"
    return address


def parse_lspci(address: str) -> dict[str, str]:
    """Get the lspci fields of a PCI device.

    :param address: PCI address
    :return: fields, e.g. {"Vendor": "NVIDIA Corporation", "Device": "GA102 [GeForce RTX 3090]"}
    """
    output = run_cmd(["lspci", "-vmm", "-D", "-s", address])
    if not output:
        return {}
    fields: dict[str, str] = {}
    for line in output.splitlines():
        key, sep, value = line.partition(":")
        if sep and key not in fields:
            fields[key.strip()] = value.strip()
    return fields


def split_pci_name(device: str | None) -> tuple[str | None, str | None]:
    """Split an lspci device name into the codename and the product name.

    :param device: e.g. "GA102 [GeForce RTX 3090]"
    :return: e.g. ("GA102", "GeForce RTX 3090")
    """
    if not device:
        return None, None
    device = re.sub(r"\s*\[[0-9a-f]{4}\]$", "", device)
    if match := re.match(r"^(.*?)\s*\[(.+)\]$", device):
        return match.group(1) or None, match.group(2)
    return None, device
