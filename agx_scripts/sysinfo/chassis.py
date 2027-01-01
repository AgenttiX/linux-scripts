"""Utilities for detecting the chassis type of the computer.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

from agx_scripts.sysinfo.os import os_release

#: Mapping from SMBIOS chassis types to the chassis names used by hostnamectl
CHASSIS_TYPES = {
    3: "desktop", 4: "desktop", 6: "desktop", 7: "desktop", 13: "desktop", 35: "desktop", 36: "desktop",
    8: "laptop", 9: "laptop", 10: "laptop", 14: "laptop",
    11: "handset",
    17: "server", 28: "server", 29: "server",
    30: "tablet",
    31: "convertible", 32: "convertible",
}


def detect_chassis(machine_info: str, dmi_chassis_type: str, is_physical: bool) -> str:
    """Detect the chassis type similarly to ``hostnamectl chassis``.

    :param machine_info: contents of ``/etc/machine-info``
    :param dmi_chassis_type: contents of ``/sys/class/dmi/id/chassis_type``
    :param is_physical: whether the system is running on physical hardware
    :return: chassis type, or an empty string if it could not be detected
    """
    chassis = os_release(machine_info).get("CHASSIS")
    if chassis:
        return chassis
    if not is_physical:
        return "vm"
    try:
        return CHASSIS_TYPES.get(int(dmi_chassis_type), "")
    except ValueError:
        return ""
