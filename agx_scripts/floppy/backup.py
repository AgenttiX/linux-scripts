#!/usr/bin/env python3
"""Back up floppy disks one after another, and format those that were backed up successfully.

For each floppy, the following are saved to ``~/floppy-backup/``:

- ``NAME.img``: disk image
- ``NAME.map``: ddrescue map file, which tells the unreadable areas
- ``NAME/``: files extracted from the image
- ``floppy-backup.csv``: a row with the information of the floppy and the results

THE FLOPPY IS FORMATTED WITHOUT ASKING, IF ALL OF ITS SECTORS WERE READ.
This applies even if the files could not be extracted, e.g. due to an unusual file system, as the image is complete.
If there are unreadable sectors, the user is asked whether to format the floppy.
If ddrescue fails altogether, the floppy is left as it is.

This script should be run as a normal user. The commands that access the drive are run with sudo.
"""

import argparse
from collections.abc import Sequence
import contextlib
import csv
import dataclasses
import datetime
import os
import pathlib
import readline  # noqa: F401  # Enables line editing in input()
import subprocess
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.floppy.format import Medium, check_floppy_drive, ensure_tools, format_floppy, read_medium
from agx_scripts.install import apt
from agx_scripts.install.utils import require_not_root
from agx_scripts.utils.misc import line_buffer_stdout, yes_or_no
from agx_scripts.utils.run import run_interactive

BACKUP_DIR: pathlib.Path = pathlib.Path.home() / "floppy-backup"
CSV_NAME: str = "floppy-backup.csv"
IMAGE_SUFFIX: str = ".img"
MAP_SUFFIX: str = ".map"
RETRY_PASSES: int = 3


@dataclasses.dataclass(slots=True)
class BackupRecord:
    """Row of the CSV file. The results are filled in as the backup proceeds, and None means that a step was not run."""

    timestamp: str
    name: str
    description: str
    #: Whether all the sectors were read
    backup_successful: bool = False
    total_sectors: int | None = None
    unreadable_sectors: int | None = None
    extracted: bool | None = None
    format_run: bool = False
    format_successful: bool | None = None
    #: Bad blocks (1 KiB) found when testing the formatted floppy
    format_bad_blocks: int | None = None


def append_record(path: pathlib.Path, record: BackupRecord) -> None:
    """Append a row to the CSV file, and create the file if it does not exist.

    :param path: path to the CSV file
    :param record: information on the floppy
    """
    with open(path, "a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, [field.name for field in dataclasses.fields(BackupRecord)])
        if file.tell() == 0:
            writer.writeheader()
        writer.writerow(dataclasses.asdict(record))


def ask_name(directory: pathlib.Path) -> str:
    """Ask the user for the name of a floppy, until it's valid and not in use.

    :param directory: backup directory
    :return: name
    """
    while True:
        name = input("Name of the floppy: ").strip()
        error = check_name(name, directory)
        if error is None:
            return name
        print(error)


def backup_floppy(
        device: pathlib.Path, medium: Medium, name: str, description: str, directory: pathlib.Path) -> BackupRecord:
    """Back up a floppy, format it if the backup was successful or the user wants to, and save the results.

    :param device: path to the drive
    :param medium: properties of the floppy
    :param name: name of the floppy, which must not have an existing backup
    :param description: description of the floppy
    :param directory: backup directory
    :return: information on the backup
    """
    record = BackupRecord(
        timestamp=datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        name=name, description=description, total_sectors=medium.size // medium.sector_size)
    image = directory / f"{name}{IMAGE_SUFFIX}"
    # The row is saved also if the user interrupts the script, as the floppy may already have been erased.
    try:
        record.unreadable_sectors = create_image(device, medium, image)
        record.backup_successful = record.unreadable_sectors == 0
        record.extracted = extract_image(image, directory / name)
        if should_format(record.unreadable_sectors):
            record.format_run = True
            record.format_successful = False
            try:
                record.format_bad_blocks = format_floppy(device)
                record.format_successful = True
            except (OSError, subprocess.SubprocessError, SystemExit) as e:
                print(f"Formatting failed: {e}")
        else:
            print("The floppy was not formatted.")
    finally:
        append_record(directory / CSV_NAME, record)
    return record


def check_name(name: str, directory: pathlib.Path) -> str | None:
    """Check whether the name of a floppy can be used for the backup files.

    Existing files must not be reused. Otherwise ddrescue would consider the new floppy as already copied.

    :param name: name of the floppy
    :param directory: backup directory
    :return: error message, or None if the name is valid
    """
    if not name:
        return "The name must not be empty."
    if "/" in name or name.startswith(".") or not name.isprintable():
        return 'The name must not contain "/" or control characters, or start with a dot.'
    if name == CSV_NAME:
        return "This name is reserved."
    for path in (directory / name, directory / f"{name}{IMAGE_SUFFIX}", directory / f"{name}{MAP_SUFFIX}"):
        if os.path.lexists(path):
            return f"This name is already in use: {path}"
    return None


def count_unreadable_sectors(map_text: str, medium: Medium) -> int:
    """Count the sectors that ddrescue has not copied.

    :param map_text: contents of the ddrescue map file
    :param medium: properties of the floppy
    :return: number of sectors
    """
    lines = [line.split() for line in map_text.splitlines() if line.strip() and not line.startswith("#")]
    # The first line is the status of ddrescue, and the others are the position, size and status of each area.
    rescued = sum(int(size, 0) for _, size, status in lines[1:] if status == "+")
    # Round up
    return -((rescued - medium.size) // medium.sector_size)


def create_image(device: pathlib.Path, medium: Medium, image: pathlib.Path) -> int | None:
    """Create an image of a floppy with ddrescue.

    :param device: path to the drive
    :param medium: properties of the floppy
    :param image: path for the image, which must not exist
    :return: number of unreadable sectors, or None if ddrescue failed
    """
    map_path = image.with_name(f"{image.name.removesuffix(IMAGE_SUFFIX)}{MAP_SUFFIX}")
    # ddrescue is run as root. Creating the files first keeps them owned by the user.
    image.touch(exist_ok=False)
    map_path.touch(exist_ok=False)
    # -d bypasses the cache of the kernel, which could contain data from another floppy.
    code = run_interactive(
        ["ddrescue", "-d", "-b", str(medium.sector_size), "-r", str(RETRY_PASSES),
         str(device), str(image), str(map_path)],
        check=False, sudo=True)
    if code:
        print(f"ddrescue failed with the return code {code}.")
        return None
    # ddrescue succeeds even if there are unreadable sectors.
    unreadable = count_unreadable_sectors(map_path.read_text(encoding="utf-8"), medium)
    if unreadable <= 0 and image.stat().st_size != medium.size:
        print("The size of the image does not match the floppy.")
        return None
    # Ensure that the image is on the disk before the floppy is formatted.
    with open(image, "rb") as file:
        os.fsync(file.fileno())
    print(f"Unreadable sectors: {unreadable}")
    return unreadable


def extract_image(image: pathlib.Path, directory: pathlib.Path) -> bool:
    """Extract the files of a disk image.

    :param image: path to the image
    :param directory: directory for the files, which must not exist
    :return: whether all the files were extracted
    """
    directory.mkdir()
    code = run_interactive(["7z", "x", "-y", f"-o{directory}", str(image)], check=False)
    if code:
        print("The files could not be extracted properly from the image.")
        # This removes only an empty directory.
        with contextlib.suppress(OSError):
            directory.rmdir()
    return code == 0


def should_format(unreadable_sectors: int | None) -> bool:
    """Check whether to format a floppy after its backup, and ask the user if the backup is not complete.

    :param unreadable_sectors: number of unreadable sectors, or None if creating the image failed
    :return: whether to format the floppy
    """
    if unreadable_sectors is None:
        return False
    if unreadable_sectors == 0:
        return True
    print(
        f"The floppy has {unreadable_sectors} unreadable sectors, which are missing from the backup. "
        "Formatting makes recovering them impossible. Do you want to format the floppy?")
    return yes_or_no()


def wait_for_floppy(device: pathlib.Path) -> Medium:
    """Ask the user to insert a floppy until there is one in the drive.

    :param device: path to the drive
    :return: properties of the floppy
    :raises SystemExit: if the drive is not suitable, e.g. if the floppy is mounted
    """
    while True:
        # The device name may have been given to another disk, if the drive has been disconnected.
        check_floppy_drive(device)
        medium = read_medium(device)
        if medium is not None:
            return medium
        input(f"There is no readable floppy in {device}. Insert one and press Enter.")


def main(argv: Sequence[str] | None = None, directory: pathlib.Path = BACKUP_DIR) -> None:
    """Back up floppies until the user quits.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :param directory: backup directory
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("device", type=pathlib.Path, help="path to the floppy drive, e.g. /dev/sdb or /dev/fd0")
    args = parser.parse_args(argv)
    require_not_root()
    line_buffer_stdout()
    device = check_floppy_drive(args.device)
    apt.ensure_command("ddrescue", "gddrescue")
    apt.ensure_command("7z", "7zip")
    ensure_tools(device)
    directory.mkdir(parents=True, exist_ok=True)

    print("Floppies are formatted automatically, if all of their sectors were read. Quit with Ctrl+C.")
    try:
        while True:
            wait_for_floppy(device)
            name = ask_name(directory)
            description = input("Notes: ").strip()
            # The floppy may have been changed while writing.
            record = backup_floppy(device, wait_for_floppy(device), name, description, directory)
            print(f"Backup of {name}: {'successful' if record.backup_successful else 'FAILED'}")
            if record.format_run:
                print(f"Formatting: {'successful' if record.format_successful else 'FAILED'}")
            if record.format_bad_blocks:
                print(f"WARNING! The formatted floppy has bad blocks: {record.format_bad_blocks}")
            input("Insert the next floppy and press Enter, or quit with Ctrl+C.")
    except (EOFError, KeyboardInterrupt):
        print(f"\nQuitting. The backups are in {directory}")


if __name__ == "__main__":
    main()
