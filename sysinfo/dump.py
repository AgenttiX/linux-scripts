"""Save the raw output of system information tools to a directory.

Failures are printed and do not prevent collecting the rest of the information,
as many of the tools and files are available only on some systems.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import logging
from pathlib import Path
import platform
import shlex
import shutil

from sysinfo.common import run_cmd, run_to_file

logger: logging.Logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Dump:
    """Commands of a single tool, the output of which is saved to a file."""

    #: Command lines, optionally starting with "sudo"
    commands: tuple[str, ...]
    #: Name of the output file. Defaults to the name of the tool with the .txt extension.
    output: str | None = None
    #: Whether to write the command lines to the output file
    headers: bool = False
    #: Return codes that do not indicate a failure
    ok_codes: frozenset[int] = frozenset({0})
    #: Whether to save also stderr. This should be False for output that has to be valid e.g. HTML.
    stderr: bool = True

    @property
    def filename(self) -> str:
        """Name of the output file."""
        return self.output or f"{self.tool}.txt"

    @property
    def tool(self) -> str:
        """Name of the tool that the commands use."""
        return self.commands[0].removeprefix("sudo ").split()[0]


#: Files to copy: path -> name of the output file
FILES: dict[str, str] = {
    "/proc/acpi/wakeup": "wakeup.txt",
    "/proc/cpuinfo": "cpuinfo.txt",
    "/proc/mdstat": "mdstat.txt",
    "/sys/power/mem_sleep": "mem_sleep.txt",
    "/var/log/syslog": "syslog.txt",
}
ROOT_DUMPS: tuple[Dump, ...] = (
    Dump(("sudo dmesg",)),
    Dump(("sudo dmidecode",)),
    Dump(("sudo fdisk -l",)),
    Dump(("sudo intel_gpu_top -L",)),
    Dump(("sudo docker -v", "sudo docker system info", "sudo docker image ls", "sudo docker container ls")),
    Dump(("sudo lshw -html",), output="lshw.html", stderr=False),
    Dump((
        "sudo cpupower info",
        "cpupower frequency-info",
        "cpupower idle-info",
        "sudo cpupower powercap-info",
        "sudo cpupower monitor",
    )),
)
SAMBA_LOG_DIR: Path = Path("/var/log/samba")
USER_DUMPS: tuple[Dump, ...] = (
    Dump(("asdf info", "asdf list")),
    Dump(("acpi --everything --details",)),
    Dump(("arp",)),
    Dump(("clinfo",)),
    Dump(("decode-dimms",)),
    Dump(("df --human-readable",)),
    Dump(("dpkg --list",)),
    Dump(("fastfetch",)),
    Dump(("glxinfo -t",)),
    Dump(("lsblk",)),
    Dump(("lsb_release -a",)),
    Dump(("lscpu",)),
    Dump(("lsmod",)),
    Dump(("lspci",)),
    Dump(("lsscsi",)),
    # lsusb seems to return 1 on virtual servers.
    Dump(("lsusb",), ok_codes=frozenset({0, 1})),
    Dump(("numba --sysinfo",)),
    Dump(("nvidia-smi",)),
    Dump(("rocminfo",)),
    Dump(("rocm-smi --showallinfo",)),
    Dump(("sensors",)),
    Dump(("vainfo",)),
    Dump(("vdpauinfo",)),
    Dump(("vulkaninfo",)),
    Dump(("xinput list",)),
    Dump(("xrandr",)),
    Dump(("zpool status",)),
    Dump(("fwupdmgr get-devices",), output="fwupdmgr_devices.txt", stderr=False),
    # fwupdmgr returns exit code 2 when no updates are found.
    Dump(("fwupdmgr get-updates",), output="fwupdmgr_updates.txt", ok_codes=frozenset({0, 2}), stderr=False),
    Dump(("systemd-analyze plot",), output="systemd-analyze-plot.svg", stderr=False),
    Dump((
        "systemd-analyze has-tpm2",
        "systemd-analyze critical-chain",
        "systemd-analyze blame",
        "systemd-analyze architectures",
        "systemd-analyze security",
        "systemd-analyze unit-paths",
        "systemd-analyze unit-files",
        # This is long and therefore the last.
        "systemd-analyze dump",
    ), headers=True),
    Dump(("pip -V", "pip list")),
    Dump(("pip3 -V", "pip3 list")),
    Dump(("ras-mc-ctl --print-labels", "ras-mc-ctl --error-count")),
    # "upower --wakeups" no longer works on Kubuntu 25.04.
    Dump(("upower --enumerate", "upower --dump")),
)


def copy_files(directory: Path, files: dict[str, str] | None = None) -> None:
    """Copy system information files, such as those in /proc.

    :param directory: output directory
    :param files: path -> name of the output file, defaults to :data:`FILES`
    """
    for path, name in (FILES if files is None else files).items():
        try:
            # The files in /proc have a reported size of zero, and therefore they have to be read until the end.
            with open(path, "rb") as source, open(directory / name, "wb") as target:
                shutil.copyfileobj(source, target)
        except OSError as e:
            print(f'Copying "{path}" failed: {e}')


def copy_samba_logs(directory: Path, log_dir: Path = SAMBA_LOG_DIR) -> None:
    """Copy the Samba logs that are readable by the current user.

    :param directory: output directory
    :param log_dir: Samba log directory
    """
    if not log_dir.is_dir():
        return
    print("Copying Samba logs.")
    try:
        # The cores folder would require root access, so let's skip it.
        shutil.copytree(
            log_dir, directory / log_dir.name,
            symlinks=True, ignore=shutil.ignore_patterns("cores"), dirs_exist_ok=True)
    except OSError as e:
        # The files that could be read have been copied nevertheless.
        print(f"Some of the Samba logs could not be copied: {e}")


def dump_raid(directory: Path) -> None:
    """Save the details of the software RAID devices with mdadm.

    :param directory: output directory
    """
    if not tool_exists("mdadm"):
        return
    print("Scanning RAID devices with mdadm.")
    scan = run_cmd(["sudo", "mdadm", "--detail", "--scan"], timeout=120) or ""
    print(scan, end="")
    devices = parse_mdadm_scan(scan)
    if devices:
        run_dump(Dump(tuple(f"sudo mdadm --detail {shlex.quote(device)}" for device in devices)), directory)


def dump_root_info(directory: Path) -> None:
    """Save the information that requires root access, using sudo.

    :param directory: output directory
    """
    run_dumps(ROOT_DUMPS, directory)
    dump_storage(directory)
    # This should be after the regular HDD/SSD checks
    # so that the individual drives are checked before the higher-level features.
    dump_raid(directory)


def dump_storage(directory: Path) -> None:
    """Save the details of the storage devices with hdparm and smartctl.

    :param directory: output directory
    """
    if not tool_exists("smartctl"):
        return
    print("Scanning storage devices with hdparm and smartctl.")
    hdparm = tool_exists("hdparm")
    for name in ("hdparm", "smartctl"):
        (directory / name).mkdir(exist_ok=True)
    for disk in parse_smartctl_scan(run_cmd(["smartctl", "--scan"]) or ""):
        name = f"{Path(disk).name}.txt"
        if hdparm:
            with open(directory / "hdparm" / name, "wb") as file:
                # This fails for e.g. NVMe drives.
                run_to_file(["sudo", "hdparm", "-I", disk], file)
        with open(directory / "smartctl" / name, "wb") as file:
            if run_to_file(["sudo", "smartctl", "--all", disk], file):
                print(
                    f"Checking smartctl data for {disk} failed. "
                    "Either the drive does not support smartctl or it's failing.")


def dump_user_info(directory: Path) -> None:
    """Save the information that does not require root access.

    :param directory: output directory
    """
    copy_files(directory)
    run_dumps(USER_DUMPS, directory)
    copy_samba_logs(directory)


def parse_mdadm_scan(text: str) -> list[str]:
    """Parse the RAID devices from the output of ``mdadm --detail --scan``.

    :param text: output, e.g. "ARRAY /dev/md0 metadata=1.2 UUID=..."
    :return: device paths
    """
    rows = (line.split() for line in text.splitlines())
    return [row[1] for row in rows if len(row) > 1 and row[0] == "ARRAY"]


def parse_smartctl_scan(text: str) -> list[str]:
    """Parse the storage devices from the output of ``smartctl --scan``.

    :param text: output, e.g. "/dev/nvme0 -d nvme # /dev/nvme0, NVMe device"
    :return: device paths without duplicates
    """
    return list(dict.fromkeys(line.split()[0] for line in text.splitlines() if line.startswith("/dev/")))


def run_dump(dump: Dump, directory: Path) -> None:
    """Run the commands of a tool and save their output to a file.

    :param dump: commands to run
    :param directory: output directory
    """
    if not tool_exists(dump.tool):
        return
    with open(directory / dump.filename, "wb") as file:
        for i, command in enumerate(dump.commands):
            print(f'Running the command "{command}".', flush=True)
            if dump.headers:
                separator = "\n" if i else ""
                file.write(f"{separator}$ {command}\n".encode())
            return_code = run_to_file(shlex.split(command), file, stderr=dump.stderr)
            if return_code not in dump.ok_codes:
                print(f'Running the command "{command}" failed with code {return_code}.')


def run_dumps(dumps: Iterable[Dump], directory: Path) -> None:
    """Run the commands of several tools and save their outputs to files.

    :param dumps: tools and their commands
    :param directory: output directory
    """
    for dump in dumps:
        run_dump(dump, directory)


def tool_exists(name: str) -> bool:
    """Check whether a tool is available, and tell the user if it's not.

    :param name: name of the tool
    :return: whether the tool is in PATH
    """
    if shutil.which(name) is None:
        print(f'The command "{name}" was not found.')
        return False
    return True


def write_basic_info(directory: Path) -> None:
    """Print the host name, kernel version and storage devices and save them to a file.

    :param directory: output directory
    """
    lines = [platform.node(), (run_cmd(["uname", "-a"]) or "").strip(), "HDDs"]
    if tool_exists("smartctl"):
        lines.append((run_cmd(["smartctl", "--scan"]) or "").strip())
    text = "\n".join(lines) + "\n"
    print("Basic info:")
    print(text, end="")
    (directory / "basic.txt").write_text(text, encoding="utf-8")
