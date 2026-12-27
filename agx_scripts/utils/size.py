"""Utilities for parsing and formatting data sizes.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

import re


def format_bytes(num: int) -> str:
    """Format a number of bytes with binary units.

    :param num: number of bytes
    :return: human-readable size
    """
    size = float(num)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":  # noqa: PLR2004
            return f"{size:.0f} {unit}" if size == int(size) else f"{size:.1f} {unit}"
        size /= 1024
    raise AssertionError("Unreachable")


def parse_size(text: str | None) -> int | None:
    """Parse a size such as "16 GB" or "16 GiB" to bytes. Both are interpreted as binary units.

    :param text: size text
    :return: number of bytes
    """
    if not text:
        return None
    match = re.match(r"^([\d.]+)\s*([KMGT]i?B|B)$", text.strip())
    if not match:
        return None
    factor = {"B": 1, "K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4}[match.group(2)[0]]
    return int(float(match.group(1)) * factor)
