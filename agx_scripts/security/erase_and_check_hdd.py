#!/usr/bin/env -S uv run
"""Erase a hard disk drive by checking it for bad blocks, and start a long SMART test.

ALL DATA ON THE DISK WILL BE DESTROYED!

This script should be run as a normal user. It re-runs itself with sudo.
The results are saved to ``hdparm/``, ``smartctl/`` and ``badblocks/`` in ``reports/hdd/`` in the repository root.
The files are named after the disk and the time. The SMART data is saved both at the start and at the end.

Usage: ``./agx_scripts/security/erase_and_check_hdd.py DISK``,
or ``uv run -m agx_scripts.security.erase_and_check_hdd DISK`` in the repository directory.
"""

import argparse
from collections.abc import Sequence
import pathlib
import sys
import time
import typing

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from diskinfo import Disk

from agx_scripts.install import apt
from agx_scripts.security.disks import check_disk, confirm_erase
from agx_scripts.sysinfo.storage import hdparm_info, persistent_path, smartctl_info
from agx_scripts.utils.misc import line_buffer_stdout, yes_or_no
from agx_scripts.utils.paths import HDD_REPORT_DIR
from agx_scripts.utils.root import rerun_as_root
from agx_scripts.utils.run import run_interactive

# The return code of smartctl is a bit mask. See "man smartctl" for details.
SMARTCTL_NOT_READ = 0b00000011
SMARTCTL_ERRORS = 0b11111000


def check_smart(data: dict[str, typing.Any]) -> None:
    """Ask the user whether to continue if there are issues with the health of the disk.

    :param data: JSON output of smartctl, which is empty if smartctl could not be run
    :raises SystemExit: if the user does not want to continue
    """
    return_code: int = data["smartctl"]["exit_status"] if data else SMARTCTL_NOT_READ
    if return_code & SMARTCTL_NOT_READ:
        print("The SMART data of this disk could not be read. Do you want to continue?")
    elif return_code & SMARTCTL_ERRORS:
        print("This disk seems to have errors. Do you want to continue?")
    else:
        return
    if not yes_or_no():
        raise SystemExit("The operation was cancelled by the user.")


def get_timestamp() -> str:
    """Get the current time for the file names.

    :return: timestamp
    """
    return time.strftime("%Y-%m-%d_%H-%M-%S")


def main(argv: Sequence[str] | None = None, report_dir: pathlib.Path = HDD_REPORT_DIR) -> None:
    """Erase and check the given disk.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :param report_dir: directory to save the results to
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disk", type=pathlib.Path, help="path to the disk, e.g. /dev/sda")
    args = parser.parse_args(argv)
    disk = check_disk(args.disk)

    badblocks_dir, hdparm_dir, smartctl_dir = (report_dir / name for name in ("badblocks", "hdparm", "smartctl"))
    # These are created before switching to root, so that the user can remove their contents later.
    for directory in (badblocks_dir, hdparm_dir, smartctl_dir):
        directory.mkdir(parents=True, exist_ok=True)
    rerun_as_root(__file__, [str(args.disk)])

    line_buffer_stdout()
    apt.ensure_command("smartctl", "smartmontools")
    apt.ensure_command("hdparm", "hdparm")

    # Path in /dev/disk/by-id/, if available
    disk_id = persistent_path(Disk(disk.name))
    disk_name = pathlib.Path(disk_id).name
    start_name = f"{disk_name}_{get_timestamp()}"
    (hdparm_dir / f"{start_name}.txt").write_text(hdparm_info(disk_id), encoding="utf-8")
    data, text = smartctl_info(disk_id, output_dir=smartctl_dir, name=start_name)
    print(text)
    check_smart(data)
    print(f"Disk: {disk_id}")
    confirm_erase(disk)

    # The larger blocksize is necessary for larger drives
    # https://askubuntu.com/questions/548945/how-to-check-badsector-on-ext4-6tb
    run_interactive(["badblocks", "-b", "8192", "-wsv", "-o", str(badblocks_dir / f"{start_name}.txt"), str(disk)])
    run_interactive(["smartctl", "--test=long", str(disk)])
    _, text = smartctl_info(disk_id, output_dir=smartctl_dir, name=f"{disk_name}_{get_timestamp()}")
    print(text)
    print(f"The results are in {report_dir}")
    print(f'View the results of the long SMART test later with "sudo smartctl --all {disk_id}".')


if __name__ == "__main__":
    main()
