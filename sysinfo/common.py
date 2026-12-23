"""Shared helpers for parsing and formatting system information."""

from __future__ import annotations

from collections.abc import Iterable
import logging
import os
from pathlib import Path

logger: logging.Logger = logging.getLogger(__name__)


#: Placeholder values that some manufacturers leave in the DMI tables
DMI_RUBBISH: frozenset[str] = frozenset({
    "", "default string", "none", "not applicable", "not specified", "o.e.m.", "oem", "sku",
    "system manufacturer", "system product name", "system serial number", "system version",
    "to be filled by o.e.m.", "unknown",
})


def compress_ranges(numbers: Iterable[int]) -> str:
    """Format a list of integers as ranges, e.g. "0-3,8-11".

    :param numbers: integers
    :return: compressed representation
    """
    nums = sorted(set(numbers))
    parts: list[str] = []
    i = 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        parts.append(str(nums[i]) if i == j else f"{nums[i]}-{nums[j]}")
        i = j + 1
    return ",".join(parts)


def dmi_value(value: str | None) -> str | None:
    """Filter out placeholder values from DMI fields.

    :param value: raw value
    :return: the value, or None if it's a placeholder
    """
    if value is None:
        return None
    value = value.strip()
    if value.lower() in DMI_RUBBISH:
        return None
    return value


def driver_name(dev: Path) -> str | None:
    """Get the name of the kernel driver bound to a device.

    :param dev: sysfs device directory
    :return: driver name
    """
    driver = dev / "driver"
    if not driver.exists():
        return None
    return Path(os.readlink(driver)).name


def parse_cpu_list(text: str) -> list[int]:
    """Parse a CPU list such as "0-3,8-11".

    :param text: CPU list
    :return: CPU numbers
    """
    cpus: list[int] = []
    for part in text.strip().split(","):
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-")
            cpus.extend(range(int(start), int(end) + 1))
        else:
            cpus.append(int(part))
    return cpus
