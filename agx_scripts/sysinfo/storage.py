#!/usr/bin/env -S uv run
"""Print the details of the storage and RAID devices.

Uses sudo for the commands that require root privileges.
The output contains serial numbers and should not be published as such.

Usage: ``./agx_scripts/sysinfo/storage.py [path ...]``, or ``uv run -m agx_scripts.sysinfo.storage [path ...]``
in the repository directory.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import contextlib
import json
import logging
from pathlib import Path
import subprocess as sp
import sys
from typing import Any

# Allow running this file directly as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from diskinfo import Disk, DiskInfo

from agx_scripts.utils.run import run_cmd, tool_exists

logger: logging.Logger = logging.getLogger(__name__)

#: Prefixes of the names in /dev/disk/by-id/ that don't contain the model of the disk
OPAQUE_ID_PREFIXES: tuple[str, ...] = ("lvm-", "nvme-eui.", "nvme-nguid.", "nvme-uuid.", "scsi-3", "wwn-")
#: Prefixes of the kernel names of optical and floppy drives
REMOVABLE_MEDIA_PREFIXES: tuple[str, ...] = ("fd", "sr")
SYS_BLOCK_DIR: Path = Path("/sys/block")


def _get_output(command: Sequence[str], stderr: bool = True) -> tuple[int, str]:
    """Run a command as root and get its output even if it fails.

    :param command: command and its arguments
    :param stderr: whether to include stderr in the output instead of showing it on the terminal
    :return: return code and output
    """
    # The sudo password prompt uses the terminal directly and is therefore not captured.
    result = sp.run(
        ["sudo", *command], stdout=sp.PIPE, stderr=sp.STDOUT if stderr else None,
        encoding="utf-8", errors="replace", check=False)
    return result.returncode, result.stdout


def dump_raid(directory: Path) -> None:
    """Save the details of the software RAID devices with mdadm.

    :param directory: output directory
    """
    if not tool_exists("mdadm"):
        return
    print("Scanning RAID devices with mdadm.")
    paths = list_raid_devices()
    if paths:
        print(f"Found RAID devices: {', '.join(paths)}")
        (directory / "mdadm.txt").write_text("".join(mdadm_info(path) for path in paths), encoding="utf-8")


def dump_smartctl(directory: Path) -> None:
    """Save the details of each disk with smartctl.

    :param directory: output directory, which is created if it doesn't exist
    """
    directory.mkdir(exist_ok=True)
    for path in list_disks():
        smartctl_info(path, output_dir=directory)


def dump_storage(directory: Path) -> None:
    """Save the details of the storage devices with hdparm and smartctl.

    :param directory: output directory
    """
    if not tool_exists("smartctl"):
        return
    print("Scanning storage devices with hdparm and smartctl.")
    if tool_exists("hdparm"):
        hdparm_dir = directory / "hdparm"
        hdparm_dir.mkdir(exist_ok=True)
        for path in list_disks():
            (hdparm_dir / f"{Path(path).name}.txt").write_text(hdparm_info(path), encoding="utf-8")
    dump_smartctl(directory / "smartctl")


def hdparm_info(path: str) -> str:
    """Get the details of a disk with hdparm. This is not supported by e.g. NVMe drives.

    :param path: path of the disk, e.g. "/dev/disk/by-id/ata-..." or "/dev/sda"
    :return: output of hdparm, including possible error messages
    """
    return _get_output(["hdparm", "-I", path])[1]


def is_physical_disk(disk: Disk) -> bool:
    """Check whether a block device is a disk instead of e.g. a loop, device mapper, RAID or optical device.

    :param disk: block device
    :return: whether the device is a disk with a non-zero size
    """
    name = disk.get_name()
    return (
        # Virtual block devices don't have a parent device.
        (SYS_BLOCK_DIR / name / "device").exists()
        and not name.startswith(REMOVABLE_MEDIA_PREFIXES)
        # Card readers without a card have a size of zero.
        and disk.get_size() > 0
    )


def list_disks() -> list[str]:
    """List the disks of the computer.

    :return: a persistent path in /dev/disk/by-id/ for each disk, or e.g. "/dev/vda" for the disks that don't have one
    """
    disks = DiskInfo().get_disk_list(sorting=True)
    return [persistent_path(disk) for disk in disks if is_physical_disk(disk)]


def list_raid_devices() -> list[str]:
    """List the software RAID devices found by mdadm.

    :return: device paths
    """
    return parse_mdadm_scan(run_cmd(["sudo", "mdadm", "--detail", "--scan"], timeout=120) or "")


def mdadm_info(path: str) -> str:
    """Get the details of a software RAID device with mdadm.

    :param path: path of the RAID device, e.g. "/dev/md0"
    :return: output of mdadm, including possible error messages
    """
    return_code, output = _get_output(["mdadm", "--detail", path])
    if return_code:
        print(f"Checking mdadm data for {path} failed with code {return_code}.", file=sys.stderr)
    return output


def parse_mdadm_scan(text: str) -> list[str]:
    """Parse the RAID devices from the output of ``mdadm --detail --scan``.

    :param text: output, e.g. "ARRAY /dev/md0 metadata=1.2 UUID=..."
    :return: device paths
    """
    rows = (line.split() for line in text.splitlines())
    return [row[1] for row in rows if len(row) > 1 and row[0] == "ARRAY"]


def persistent_path(disk: Disk) -> str:
    """Select one of the persistent paths of a disk, preferring the shortest name that contains the model of the disk.

    :param disk: disk
    :return: path in /dev/disk/by-id/, or the regular device path if the disk doesn't have persistent paths
    """
    return min(
        disk.get_byid_path(),
        key=lambda path: (Path(path).name.startswith(OPAQUE_ID_PREFIXES), len(path), path),
        default=disk.get_path(),
    )


def smartctl_info(
        disk_path: str, output_dir: Path | None = None, name: str | None = None) -> tuple[dict[str, Any], str]:
    """Get the details of a disk with smartctl, and print a warning if it reports a failure.

    :param disk_path: path of the disk, e.g. "/dev/disk/by-id/ata-..." or "/dev/sda"
    :param output_dir: existing directory in which to save the outputs as .json and .txt files.
        If not given, the outputs are not saved.
    :param name: name of the output files without the suffix (default: name of the disk)
    :return: JSON output and text output of smartctl, both including its possible error messages.
        If smartctl could not be run, the JSON output is empty and not saved.
    """
    # With "o", the JSON output includes the text output. Error messages of e.g. sudo would make the JSON invalid.
    return_code, output = _get_output(["smartctl", "--all", "--json=o", disk_path], stderr=False)
    if return_code:
        print(
            f"Checking smartctl data for {disk_path} failed. "
            "Either the drive does not support smartctl or it's failing.",
            file=sys.stderr)
    data: dict[str, Any] = {}
    text = output
    # The output is not JSON if smartctl did not run, e.g. because sudo failed.
    with contextlib.suppress(json.JSONDecodeError):
        data = json.loads(output)
        text = "\n".join(data["smartctl"]["output"])
    if output_dir is not None:
        name = name or Path(disk_path).name
        if data:
            # The original output is saved, as converting the parsed data back to JSON could alter e.g. large numbers.
            (output_dir / f"{name}.json").write_text(output, encoding="utf-8")
        (output_dir / f"{name}.txt").write_text(text, encoding="utf-8")
    return data, text


def main(argv: list[str] | None = None) -> None:
    """Print the details of the storage devices.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :raises SystemExit: if smartctl or disks are not found
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", nargs="*", help="paths of the disks (default: all disks and RAID devices)")
    args = parser.parse_args(argv)
    if not tool_exists("smartctl"):
        raise SystemExit(1)
    disks: list[str] = args.path or list_disks()
    if not disks:
        raise SystemExit("No storage devices were found.")
    hdparm = tool_exists("hdparm")
    for disk in disks:
        if hdparm:
            print(f"# hdparm: {disk}\n{hdparm_info(disk)}")
        print(f"# smartctl: {disk}\n{smartctl_info(disk)[1]}")
    if not args.path and tool_exists("mdadm"):
        for device in list_raid_devices():
            print(f"# mdadm: {device}\n{mdadm_info(device)}")


if __name__ == "__main__":
    main()
