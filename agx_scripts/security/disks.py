"""Safety checks shared by the scripts that erase disks.

Only the Python standard library is used, as this is run with the system Python as root.
"""

import json
import pathlib
import re
import typing

from agx_scripts.utils.misc import yes_or_no
from agx_scripts.utils.run import run, run_cmd


def _get_mountpoints(device: dict[str, typing.Any]) -> list[str]:
    """Get the mount points of a device and those on top of it, e.g. partitions and LVM volumes.

    :param device: device in the JSON output of lsblk
    :return: mount points
    """
    mountpoints = [mountpoint for mountpoint in device["mountpoints"] if mountpoint]
    for child in device.get("children", []):
        mountpoints.extend(_get_mountpoints(child))
    return mountpoints


def check_disk(path: pathlib.Path) -> pathlib.Path:
    """Check that the path is a whole disk that is not in use.

    :param path: path to the disk, which may be a symbolic link, e.g. in ``/dev/disk/by-id/``
    :return: path to the disk without symbolic links
    :raises SystemExit: if the disk should not be erased
    """
    disk = path.resolve()
    if not disk.is_block_device():
        raise SystemExit(f"Not a block device: {path}")
    output = run_cmd(["lsblk", "--json", "--output", "NAME,TYPE,MOUNTPOINTS", str(disk)])
    if output is None:
        raise SystemExit(f"Could not get the information of {disk}")
    device = json.loads(output)["blockdevices"][0]
    if device["type"] != "disk":
        raise SystemExit(f"Provide a whole disk (e.g. /dev/sda) instead of a partition (e.g. /dev/sda1): {disk}")
    mountpoints = _get_mountpoints(device)
    if mountpoints:
        raise SystemExit(f"{disk} is in use. Unmount it first: {', '.join(mountpoints)}")
    return disk


def check_nvme(path: pathlib.Path, dev_dir: pathlib.Path = pathlib.Path("/dev")) -> pathlib.Path:
    """Check that the path is an NVMe drive that is not in use.

    Sanitizing affects all the namespaces of the drive, and therefore all of them are checked.

    :param path: path to the controller (e.g. ``/dev/nvme0``) or one of its namespaces (e.g. ``/dev/nvme0n1``)
    :param dev_dir: directory of the device files
    :return: path to the drive without symbolic links
    :raises SystemExit: if the drive should not be erased
    """
    disk = path.resolve()
    match = re.fullmatch(r"(nvme\d+)(n\d+)?", disk.name)
    if match is None or not disk.exists():
        raise SystemExit(f"Not an NVMe drive (e.g. /dev/nvme0n1): {path}")
    for namespace in sorted(dev_dir.glob(f"{match[1]}n*")):
        if re.fullmatch(r"nvme\d+n\d+", namespace.name):
            check_disk(namespace)
    return disk


def confirm_erase(disk: pathlib.Path) -> None:
    """Show the information of a disk and ask the user whether to erase it.

    :param disk: path to the disk
    :raises SystemExit: if the user does not want to erase the disk
    """
    # NVMe controllers are not block devices and don't have this information.
    if disk.is_block_device():
        run(["lsblk", "--nodeps", "--output", "NAME,SIZE,TRAN,RM,VENDOR,MODEL,SERIAL", str(disk)])
    print(f"ALL DATA ON {disk} WILL BE DESTROYED! Are you sure that this is the right disk?")
    if not yes_or_no():
        raise SystemExit("The operation was cancelled by the user.")
