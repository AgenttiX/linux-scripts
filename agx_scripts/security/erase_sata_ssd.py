#!/usr/bin/env python3
"""Erase a SATA SSD with the ATA Secure Erase command.

ALL DATA ON THE DRIVE WILL BE DESTROYED! This script should be run as root.

https://wiki.archlinux.org/title/Solid_state_drive/Memory_cell_clearing
"""

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
import pathlib
import subprocess
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import apt
from agx_scripts.install.utils import require_root
from agx_scripts.maintenance.common import setup_logging
from agx_scripts.security.disks import check_disk, confirm_erase
from agx_scripts.utils.misc import line_buffer_stdout, print_info
from agx_scripts.utils.run import run, run_live

# This password will be removed by the erasure, so it doesn't have to be secret.
SSD_PASSWORD: str = "uKdPVuSNyq7q"


@dataclass(frozen=True, slots=True)
class SecurityStatus:
    """ATA security status of a drive. The values are None if they are not known."""

    enabled: bool | None
    enhanced_erase: bool
    frozen: bool | None


def erase(disk: pathlib.Path, enhanced: bool) -> None:
    """Set a password for a drive, which is required for erasing, and erase the drive.

    :param disk: path to the drive
    :param enhanced: whether to use enhanced erase
    :raises SystemExit: if erasing fails
    """
    print_info("Setting SSD password to unlock erasing.")
    print_info(
        "DO NOT REBOOT THE COMPUTER! Some laptop BIOS versions, especially Lenovo, "
        "may mess with this password resulting in a bricked SSD!")
    print_info("https://jbeekman.nl/blog/2015/03/lenovo-thinkpad-hdd-password/")
    print_info("https://github.com/jethrogb/lenovo-password")
    hdparm = ["hdparm", "--user-master", "u"]
    try:
        run([*hdparm, "--security-set-pass", SSD_PASSWORD, str(disk)])
        print_info(f"Erasing the drive with {'enhanced' if enhanced else 'basic'} erase.")
        option = "--security-erase-enhanced" if enhanced else "--security-erase"
        run_live([*hdparm, option, SSD_PASSWORD, str(disk)], check=True)
    except subprocess.CalledProcessError as e:
        raise SystemExit(
            f"Erasing failed: {e}\nThe drive may still be locked with a password. Before rebooting, remove it with: "
            f"sudo hdparm --user-master u --security-disable {SSD_PASSWORD} {disk}") from e


def get_status(disk: pathlib.Path, print_output: bool = False) -> SecurityStatus:
    """Get the security status of a drive.

    :param disk: path to the drive
    :param print_output: whether to print all the information of the drive
    :return: security status
    """
    _, lines = run(["hdparm", "-I", str(disk)], get_output=True, print_output=print_output)
    return parse_status(lines)


def parse_status(lines: Sequence[str]) -> SecurityStatus:
    """Parse the security status from the output of ``hdparm -I``.

    :param lines: output lines
    :return: security status
    """
    # The lines are e.g. "\tnot\tfrozen" and "\t\tfrozen".
    words = [" ".join(line.split()) for line in lines]

    def get_flag(name: str) -> bool | None:
        if f"not {name}" in words:
            return False
        return True if name in words else None

    return SecurityStatus(
        enabled=get_flag("enabled"),
        enhanced_erase="supported: enhanced erase" in words,
        frozen=get_flag("frozen"),
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Erase the given drive.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :raises SystemExit: if the drive cannot be erased or erasing fails
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disk", type=pathlib.Path, help="path to the drive, e.g. /dev/sda")
    args = parser.parse_args(argv)
    require_root()
    line_buffer_stdout()
    disk = check_disk(args.disk)
    apt.ensure_command("hdparm", "hdparm")

    log_path = setup_logging("erase_sata_ssd")
    status = get_status(disk)
    if status.frozen is None:
        raise SystemExit("The disk security status could not be determined.")
    if status.frozen:
        raise SystemExit(
            "The disk security seems to be frozen.\n"
            "This is probably caused by the BIOS, and suspending to S3 may fix this.\n"
            "If this is a Lenovo laptop, you may have to use their proprietary tool "
            "that you can find from the driver downloads.\n"
            "Note that you may have to burn the utility to a physical CD, as a USB drive may not work.\n"
            "https://superuser.com/a/763740/")
    if status.enabled:
        print_info("The disk security seems to be already enabled. The operation may not work.")
    confirm_erase(disk)
    print_info(f"Erasing {disk}. Logging to {log_path}")

    erase(disk, enhanced=status.enhanced_erase)
    print_info("Erasing is ready. The drive status is:")
    if get_status(disk, print_output=True).enabled is not False:
        raise SystemExit("WARNING! The drive security was not reset. The drive may still be locked with a password.")


if __name__ == "__main__":
    main()
