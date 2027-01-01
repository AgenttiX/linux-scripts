"""Utilities for getting information about the operating system.

Only the Python standard library is used, as this is also run with the system Python as root.
"""


def os_release(text: str) -> dict[str, str]:
    """Parse the contents of ``/etc/os-release``.

    :param text: contents of the file
    :return: the key-value pairs of the file
    """
    values = {}
    for line in text.splitlines():
        line = line.strip()  # noqa: PLW2901
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":  # noqa: PLR2004
            value = value[1:-1]
        values[key] = value
    return values
