"""Utilities for reading values from files that may not exist, e.g. in /proc and /sys.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

from pathlib import Path


def parse_int(text: str | None) -> int | None:
    """Parse an integer in decimal or hexadecimal format.

    :param text: text
    :return: integer, or None if the text is not an integer
    """
    if text is None:
        return None
    try:
        return int(text.strip(), 0)
    except ValueError:
        return None


def read_int(path: str | Path) -> int | None:
    """Read an integer from a file.

    :param path: file path
    :return: integer, or None if the file cannot be read or does not contain an integer
    """
    return parse_int(read_text(path))


def read_text(path: str | Path) -> str | None:
    """Read a text file.

    :param path: file path
    :return: stripped contents, or None if the file cannot be read
    """
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            return file.read().strip()
    except OSError:
        return None
