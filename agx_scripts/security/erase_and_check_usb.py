#!/usr/bin/env python3
"""Erase a USB drive or a memory card, and test its real capacity and integrity with f3.

The drive is formatted as FAT32.
ALL DATA ON THE DRIVE WILL BE DESTROYED! This script should be run as root.
"""

import argparse
from collections.abc import Generator, Sequence
import contextlib
import os
import pathlib
import subprocess
import sys
import tempfile

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import apt
from agx_scripts.install.utils import require_root
from agx_scripts.maintenance.common import setup_logging
from agx_scripts.security.disks import check_disk, confirm_erase
from agx_scripts.utils.misc import line_buffer_stdout, print_info
from agx_scripts.utils.read import read_text
from agx_scripts.utils.run import run, run_live

# type=c = FAT32
# type=83 = Linux filesystem, e.g. ext4
# 1 sector = 512 bytes -> 2048 sectors = 1 MB -> correctly aligned for modern drives
PARTITION_TABLE: str = """label: dos
unit: sectors

1 : start=2048, type=c, bootable
"""


def discard(disk: pathlib.Path) -> None:
    """Discard all the blocks of a disk, if it supports this.

    TRIM is unlikely to be supported by USB flash drives, but there's no harm in trying.

    :param disk: path to the disk
    """
    run(["blkdiscard", "-f", str(disk)], check=False)


def format_disk(disk: pathlib.Path) -> pathlib.Path:
    """Create a FAT32 partition on a disk.

    :param disk: path to the disk
    :return: path to the partition
    """
    subprocess.run(
        ["sfdisk", "--wipe", "always", "--wipe-partitions", "always", str(disk)],
        check=True, input=PARTITION_TABLE, text=True)
    # Wait for the device file of the partition.
    run(["udevadm", "settle"])
    partition = partition_path(disk)
    run(["mkfs.vfat", "-F", "32", "-n", "USB-TEST", str(partition)])
    return partition


@contextlib.contextmanager
def mounted(partition: pathlib.Path) -> Generator[pathlib.Path]:
    """Mount a partition in a temporary directory.

    :param partition: path to the partition
    :return: context manager that gives the mount point
    """
    mountpoint = pathlib.Path(tempfile.mkdtemp(dir="/mnt", prefix="test-"))
    try:
        run(["mount", str(partition), str(mountpoint)])
        try:
            yield mountpoint
        finally:
            os.sync()
            run(["umount", str(mountpoint)])
    finally:
        # This removes only empty directories, so it's safe even if unmounting failed.
        with contextlib.suppress(OSError):
            mountpoint.rmdir()


def partition_path(disk: pathlib.Path) -> pathlib.Path:
    """Get the path to the first partition of a disk.

    :param disk: path to the disk, e.g. ``/dev/sda`` or ``/dev/mmcblk0``
    :return: path to the partition, e.g. ``/dev/sda1`` or ``/dev/mmcblk0p1``
    """
    separator = "p" if disk.name[-1].isdigit() else ""
    return disk.with_name(f"{disk.name}{separator}1")


def warn_if_not_removable(disk: pathlib.Path, sys_block: pathlib.Path = pathlib.Path("/sys/block")) -> None:
    """Warn if the disk is not reported as removable. USB drives usually are, but not always.

    :param disk: path to the disk
    :param sys_block: directory of the block devices in sysfs
    """
    if (read_text(sys_block / disk.name / "removable") or "").strip() != "1":
        print_info("WARNING! This disk is not reported as removable. If this is your system disk, STOP NOW.")


def main(argv: Sequence[str] | None = None) -> None:
    """Erase and test the given drive.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disk", type=pathlib.Path, help="path to the drive, e.g. /dev/sda")
    args = parser.parse_args(argv)
    require_root()
    line_buffer_stdout()
    disk = check_disk(args.disk)
    apt.ensure_command("f3probe", "f3")
    apt.ensure_command("mkfs.vfat", "dosfstools")

    log_path = setup_logging("usb")
    warn_if_not_removable(disk)
    confirm_erase(disk)
    print_info(f"Erasing and testing {disk}. Logging to {log_path}")

    discard(disk)
    # Documentation for the --reset-type argument:
    # https://github.com/AltraMayor/f3/issues/79
    run_live(["f3probe", "--destructive", "--time-ops", str(disk)], check=True)
    discard(disk)

    with mounted(format_disk(disk)) as mountpoint:
        for command in ("f3write", "f3read"):
            # By default f3 shows its progress only if its output is a terminal.
            run_live([command, "--show-progress=1", str(mountpoint)], check=True)
        run(["fstrim", str(mountpoint)], check=False)
    print_info("USB drive erased and tested. You can now safely remove the drive.")


if __name__ == "__main__":
    main()
