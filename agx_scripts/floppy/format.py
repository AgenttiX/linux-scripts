#!/usr/bin/env python3
"""Format a floppy disk, test it for bad blocks, and create a FAT file system on it.

Both USB floppy drives (e.g. ``/dev/sdb``) and those connected to a floppy controller (e.g. ``/dev/fd0``) are supported.
ALL DATA ON THE FLOPPY WILL BE DESTROYED!

The commands that access the drive are run with sudo, if this script is run as a normal user.
"""

import argparse
from collections.abc import Sequence
import dataclasses
import pathlib
import re
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import apt
from agx_scripts.install.utils import command_exists
from agx_scripts.security.disks import check_disk, confirm_erase
from agx_scripts.utils.misc import line_buffer_stdout
from agx_scripts.utils.run import run, run_interactive

#: Capacity of the largest standard floppies (ED) in bytes. Anything larger is some other kind of a disk.
MAX_CAPACITY: int = 2880 * 1024


@dataclasses.dataclass(frozen=True, slots=True)
class Medium:
    """Properties of the floppy in a drive."""

    #: Capacity in bytes
    size: int
    #: Sector size in bytes
    sector_size: int


def check_floppy_drive(path: pathlib.Path) -> pathlib.Path:
    """Check that the path is a floppy drive or a USB drive that is not in use.

    :param path: path to the drive, which may be a symbolic link
    :return: path to the drive without symbolic links
    :raises SystemExit: if the drive is not suitable
    """
    device = check_disk(path)
    if not is_usb(device) and re.fullmatch(r"fd\d+", device.name) is None:
        raise SystemExit(f"Not a floppy drive (e.g. /dev/sdb or /dev/fd0): {device}")
    return device


def ensure_tools(device: pathlib.Path) -> None:
    """Install the tools for formatting the floppies of the given drive, if they are not available.

    :param device: path to the drive
    """
    if is_usb(device):
        apt.ensure_command("ufiformat", "ufiformat")
    elif not command_exists("fdformat"):
        # Some Ubuntu releases don't have fdformat, even though it's a part of util-linux.
        apt.ensure_command("superformat", "fdutils")
    apt.ensure_command("badblocks", "e2fsprogs")
    apt.ensure_command("mkfs.vfat", "dosfstools")


def format_floppy(path: pathlib.Path) -> int:
    """Format and test a floppy without asking for a confirmation.

    :param path: path to the drive
    :return: number of bad blocks (1 KiB) found on the formatted floppy
    :raises SystemExit: if the drive is not suitable
    :raises CalledProcessError: if formatting fails
    """
    device = check_floppy_drive(path)
    # This exits if the disk is too large to be a floppy.
    # An unformatted floppy may look like a missing one, and therefore that is left for the formatting tool to check.
    read_medium(device)

    print(f"Formatting {device}")
    if is_usb(device):
        # ufiformat requires the /dev/sg* devices.
        run_interactive(["modprobe", "sg"], check=False, sudo=True)
        run_interactive(["ufiformat", "--inquire", str(device)], sudo=True)
        run_interactive(["ufiformat", "--verify", str(device)], sudo=True)
    elif command_exists("fdformat"):
        run_interactive(["fdformat", "--repair", "10", str(device)], sudo=True)
    else:
        run_interactive(["superformat", str(device)], sudo=True)

    print(f"Testing {device}")
    # The bad blocks are printed to stdout and the progress to stderr. The return code does not tell about bad blocks.
    _, bad_blocks = run(["badblocks", "-wsv", str(device)], get_output=True, stderr=False, sudo=True)

    print("Creating file system")
    # -c marks the bad blocks in the file system, so that they are not used.
    # -I skips the check for partitions, which could be detected from the old contents. The disk is already empty.
    run_interactive(["mkfs.vfat", "-c", "-I", "-v", str(device)], sudo=True)
    return len(bad_blocks)


def is_usb(device: pathlib.Path) -> bool:
    """Check whether the name of a drive is that of a USB drive. SATA disks have similar names.

    :param device: path to the drive without symbolic links
    :return: whether the name is of the form ``/dev/sda``
    """
    return re.fullmatch(r"sd[a-z]+", device.name) is not None


def read_medium(device: pathlib.Path) -> Medium | None:
    """Get the properties of the floppy in a drive.

    :param device: path to the drive
    :return: properties of the floppy, or None if there is no readable floppy in the drive
    :raises SystemExit: if the disk is too large to be a floppy
    """
    # Opening the device fails if there is no disk. The error message is shown on the terminal.
    code, lines = run(
        ["blockdev", "--getsize64", "--getss", str(device)],
        check=False, get_output=True, print_output=False, stderr=False, sudo=True)
    if code or len(lines) != 2:  # noqa: PLR2004
        return None
    medium = Medium(size=int(lines[0]), sector_size=int(lines[1]))
    if medium.size > MAX_CAPACITY:
        raise SystemExit(f"{device} is too large to be a floppy: {medium.size} bytes")
    return medium if medium.size else None


def main(argv: Sequence[str] | None = None) -> None:
    """Format the floppy in the given drive.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("device", type=pathlib.Path, help="path to the floppy drive, e.g. /dev/sdb or /dev/fd0")
    args = parser.parse_args(argv)
    line_buffer_stdout()
    device = check_floppy_drive(args.device)
    ensure_tools(device)
    confirm_erase(device)
    bad_blocks = format_floppy(device)
    print(f"The floppy was formatted. Bad blocks: {bad_blocks}")


if __name__ == "__main__":
    main()
