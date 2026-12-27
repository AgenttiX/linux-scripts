#!/usr/bin/env python3
"""Erase a hard disk drive by checking it for bad blocks, and start a long SMART test.

ALL DATA ON THE DISK WILL BE DESTROYED! This script should be run as root.
"""

import argparse
from collections.abc import Sequence
import pathlib
import sys
import time

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import apt
from agx_scripts.install.utils import require_root
from agx_scripts.maintenance.common import LOG_DIR
from agx_scripts.security.disks import check_disk, confirm_erase
from agx_scripts.utils.misc import line_buffer_stdout, yes_or_no
from agx_scripts.utils.run import run_interactive, run_tee

# The return code of smartctl is a bit mask. See "man smartctl" for details.
SMARTCTL_NOT_READ = 0b00000011
SMARTCTL_ERRORS = 0b11111000


def check_smart(return_code: int) -> None:
    """Ask the user whether to continue if there are issues with the health of the disk.

    :param return_code: return code of smartctl
    :raises SystemExit: if the user does not want to continue
    """
    if return_code & SMARTCTL_NOT_READ:
        print("The SMART data of this disk could not be read. Do you want to continue?")
    elif return_code & SMARTCTL_ERRORS:
        print("This disk seems to have errors. Do you want to continue?")
    else:
        return
    if not yes_or_no():
        raise SystemExit("The operation was cancelled by the user.")


def main(argv: Sequence[str] | None = None) -> None:
    """Erase and check the given disk.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disk", type=pathlib.Path, help="path to the disk, e.g. /dev/sda")
    args = parser.parse_args(argv)
    require_root()
    line_buffer_stdout()
    disk = check_disk(args.disk)
    apt.ensure_command("smartctl", "smartmontools")
    apt.ensure_command("hdparm", "hdparm")

    LOG_DIR.mkdir(exist_ok=True)
    timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
    run_tee(["hdparm", "-I", str(disk)], LOG_DIR / f"hdparm_{timestamp}.txt")
    check_smart(run_tee(["smartctl", "--all", str(disk)], LOG_DIR / f"smartctl_{timestamp}_before.txt"))
    confirm_erase(disk)

    # The larger blocksize is necessary for larger drives
    # https://askubuntu.com/questions/548945/how-to-check-badsector-on-ext4-6tb
    run_interactive(["badblocks", "-b", "8192", "-wsv", "-o", str(LOG_DIR / f"badblocks_{timestamp}.txt"), str(disk)])
    run_interactive(["smartctl", "--test=long", str(disk)])
    run_tee(["smartctl", "--all", str(disk)], LOG_DIR / f"smartctl_{timestamp}_after.txt")


if __name__ == "__main__":
    main()
