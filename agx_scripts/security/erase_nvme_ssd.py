#!/usr/bin/env python3
"""Erase an NVMe SSD by sanitizing it, or with its PSID.

ALL DATA ON THE DRIVE WILL BE DESTROYED! This script should be run as root.

If you encounter any issues, check your UEFI/BIOS settings and disable the "Block SID Authentication" setting.
If sanitizing does not work, run this script again with the PSID, which is printed on the label of the drive.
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
from agx_scripts.maintenance.common import setup_logging
from agx_scripts.security.disks import check_nvme, confirm_erase
from agx_scripts.utils.misc import line_buffer_stdout, print_info, yes_or_no
from agx_scripts.utils.run import run, run_cmd

ALLOW_TPM_PATH: pathlib.Path = pathlib.Path("/sys/module/libata/parameters/allow_tpm")


def erase_with_psid(disk: pathlib.Path, psid: str | None) -> None:
    """Erase a self-encrypting drive with its PSID.

    :param disk: path to the drive
    :param psid: PSID of the drive, or None to only print the information of the drive
    :raises SystemExit: if the drive was not erased
    """
    if "SecureBoot enabled" in (run_cmd(["mokutil", "--sb-state"]) or ""):
        raise SystemExit("Secure Boot seems to be enabled. You need to disable it to use sedutil.")
    apt.ensure_command("sedutil-cli", "sedutil")
    if ALLOW_TPM_PATH.is_file() and ALLOW_TPM_PATH.read_text().strip() != "1":
        print_info("libata.allow_tpm was not set. Setting it now.")
        ALLOW_TPM_PATH.write_text("1")

    run(["sedutil-cli", "--scan"])
    run(["sedutil-cli", "--isValidSED", str(disk)])
    run(["sedutil-cli", "--printDefaultPassword", str(disk)], check=False)
    if psid is None:
        raise SystemExit(
            "The drive was not erased. Please run this script again and provide the PSID of the drive "
            "as the second argument.")
    _, output = run(
        ["sedutil-cli", "--yesIreallywanttoERASEALLmydatausingthePSID", psid, str(disk)],
        check=False, get_output=True)
    if not any("revertTper completed successfully" in line for line in output):
        raise SystemExit("Erasing the SSD using the PSID failed.")
    print_info("Erasing the SSD using the PSID was completed successfully.")


def sanitize(disk: pathlib.Path) -> bool:
    """Start sanitizing a drive.

    :param disk: path to the drive
    :return: whether sanitizing was started, or False if the drive is locked
    :raises SystemExit: if sanitizing fails for another reason than the drive being locked
    """
    return_code, output = run(
        ["nvme", "sanitize", str(disk), "--sanact=start-block-erase"], check=False, get_output=True)
    if any("access denied" in line.lower() for line in output):
        return False
    if return_code:
        raise SystemExit(f"Sanitizing failed with code {return_code}.")
    run(["nvme", "sanitize-log", str(disk)])
    print_info(f'Sanitizing started. Check the progress with "sudo nvme sanitize-log {disk}".')
    return True


def sanitize_with_suspend(disk: pathlib.Path) -> bool:
    """Start sanitizing a drive, suspending the computer to unlock the drive if necessary.

    :param disk: path to the drive
    :return: whether sanitizing was started
    :raises SystemExit: if the computer did not suspend
    """
    run(["nvme", "sanitize-log", str(disk)], check=False)
    if sanitize(disk):
        return True
    print_info("Could not sanitize the drive. Suspending the computer to fix this.")
    print("Start the computer again to continue.")
    time.sleep(2)
    # https://pcpartpicker.com/forums/topic/460000-an-ssd-that-cant-be-formatted-leads-to-solving-an-8-year-old-bug
    # https://superuser.com/a/1574593
    run(["systemctl", "suspend"])
    print("Did the computer suspend?")
    if not yes_or_no():
        raise SystemExit("The drive was not erased.")
    return sanitize(disk)


def main(argv: Sequence[str] | None = None) -> None:
    """Erase the given drive.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("disk", type=pathlib.Path, help="path to the drive, e.g. /dev/nvme0n1")
    parser.add_argument("psid", nargs="?", help="PSID of the drive for erasing it with sedutil instead of sanitizing")
    args = parser.parse_args(argv)
    require_root()
    line_buffer_stdout()
    disk = check_nvme(args.disk)
    apt.ensure_command("nvme", "nvme-cli")

    log_path = setup_logging("erase_nvme_ssd")
    run(["nvme", "--version"])
    run(["nvme", "list"])
    run(["nvme", "id-ctrl", str(disk), "--human-readable"], print_output=False)
    confirm_erase(disk)
    print_info(f"Erasing {disk}. Logging to {log_path}")

    if args.psid is None:
        if sanitize_with_suspend(disk):
            return
        print_info("Suspending did not unlock the disk. Unlocking the disk requires sedutil.")
    else:
        print_info("PSID was provided. Using sedutil to erase the drive.")
    erase_with_psid(disk, args.psid)


if __name__ == "__main__":
    main()
