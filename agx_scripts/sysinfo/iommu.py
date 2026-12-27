#!/usr/bin/env python3
"""List the IOMMU groups and their devices.

This is useful for checking which devices can be passed through to virtual machines.
Based on
https://wiki.archlinux.org/title/PCI_passthrough_via_OVMF#Ensuring_that_the_groups_are_valid

Usage: ``./agx_scripts/sysinfo/iommu.py``, or ``python3 -m agx_scripts.sysinfo.iommu`` in the repository directory.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from agx_scripts.sysinfo.pci import PCI_ADDRESS
from agx_scripts.utils.run import run_cmd

IOMMU_GROUPS_DIR: Path = Path("/sys/kernel/iommu_groups")


def describe_device(address: str) -> str:
    """Describe a device with lspci.

    :param address: name of the device in sysfs, which is the PCI address for PCI devices
    :return: lspci output, or the name if the device is not a PCI device or lspci is not available
    """
    if not PCI_ADDRESS.match(address):
        return address
    return (run_cmd(["lspci", "-nns", address]) or "").strip() or address


def format_iommu_groups(groups: dict[int, list[str]]) -> str:
    """Format the IOMMU groups as text.

    :param groups: group number -> names of the devices
    :return: text with the descriptions of the devices
    """
    lines: list[str] = []
    for group, devices in groups.items():
        lines.append(f"IOMMU Group {group}:")
        lines.extend(f"\t{describe_device(device)}" for device in devices)
    return "\n".join(lines)


def get_iommu_groups(directory: Path = IOMMU_GROUPS_DIR) -> dict[int, list[str]]:
    """Get the IOMMU groups in numerical order.

    :param directory: sysfs directory of the groups
    :return: group number -> names of the devices. Empty if the IOMMU is not enabled.
    """
    if not directory.is_dir():
        return {}
    return {
        int(group.name): sorted(device.name for device in (group / "devices").iterdir())
        for group in sorted(directory.iterdir(), key=lambda path: int(path.name))
    }


def main(argv: list[str] | None = None) -> None:
    """Print the IOMMU groups.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :raises SystemExit: if there are no IOMMU groups
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args(argv)
    groups = get_iommu_groups()
    if not groups:
        raise SystemExit("No IOMMU groups were found. The IOMMU may be disabled in the BIOS or the kernel parameters.")
    print(format_iommu_groups(groups))


if __name__ == "__main__":
    main()
