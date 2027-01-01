#!/usr/bin/env python3
"""Print the total CPU, RAM, GPU and VRAM usage and the number of processes of each user.

The users are sorted by their CPU usage, and the total of all users is on the last line.
The GPU columns are shown if nvidia-smi is in PATH.
The RAM (MEM) is the sum of the resident set sizes, which counts the shared memory of each process separately.
Useful on shared servers with multiple users running processes over SSH.
"""

import argparse
from collections.abc import Collection, Iterable, Sequence
import dataclasses
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.misc import command_exists
from agx_scripts.utils.run import run_cmd

DEFAULT_KEEP: str = "root,gdm"
#: The UIDs of normal users start from this.
MIN_UID = 1000
NOBODY_UID = 65534


@dataclasses.dataclass(frozen=True, slots=True)
class Process:
    """Resource usage of a process.

    :param uid: user ID
    :param user: username
    :param pid: process ID
    :param rss_kib: resident set size in KiB
    :param cpu: CPU usage as a percentage of one core
    :param mem: percentage of the RAM
    """

    uid: int
    user: str
    pid: int
    rss_kib: int
    cpu: float
    mem: float


@dataclasses.dataclass(slots=True)
class Usage:
    """Total resource usage of a group of processes."""

    cpu: float = 0
    mem: float = 0
    rss_kib: int = 0
    gpu: float = 0
    vram_mib: float = 0
    processes: int = 0

    def add(self, other: Usage) -> None:
        """Add the usage of another group to this one.

        :param other: usage to add
        """
        self.cpu += other.cpu
        self.mem += other.mem
        self.rss_kib += other.rss_kib
        self.gpu += other.gpu
        self.vram_mib += other.vram_mib
        self.processes += other.processes


def format_row(name: str, usage: Usage, show_gpu: bool) -> str:
    """Format a line of the table.

    :param name: name of the user
    :param usage: resource usage
    :param show_gpu: whether to include the GPU columns
    :return: line of the table
    """
    gpu = f" {usage.gpu:8.1f} {usage.vram_mib / 1024:7.1f}G" if show_gpu else ""
    return (
        f"{name:<20} {usage.cpu:8.1f} {usage.mem:8.1f} {usage.rss_kib / 1024 ** 2:7.1f}G{gpu} {usage.processes:10d}")


def format_table(users: dict[str, Usage], others: Usage, show_gpu: bool, sort_by_name: bool) -> str:
    """Format the resource usage as a table.

    :param users: usage of each user
    :param others: total usage of the users that are not listed
    :param show_gpu: whether to include the GPU columns
    :param sort_by_name: whether to sort by the username instead of the CPU usage
    :return: table
    """
    gpu = f" {'%GPU':>8} {'VRAM':>8}" if show_gpu else ""
    lines = [f"{'USER':<20} {'%CPU':>8} {'%MEM':>8} {'MEM':>8}{gpu} {'PROCESSES':>10}"]
    total = Usage()
    for name, usage in sorted(users.items(), key=lambda item: (0 if sort_by_name else -item[1].cpu, item[0])):
        lines.append(format_row(name, usage, show_gpu))
        total.add(usage)
    if others.processes:
        lines.append(format_row("OTHERS", others, show_gpu))
        total.add(others)
    lines.append(format_row("TOTAL", total, show_gpu))
    return "\n".join(lines)


def parse_pmon(output: str) -> dict[int, tuple[float, float]]:
    """Parse the output of ``nvidia-smi pmon``.

    The columns are found by the header, since they vary between driver versions.

    :param output: output of the command
    :return: GPU usage percentage and VRAM in MiB for each process ID, summed over the GPUs
    """
    columns: list[str] = []
    usage: dict[int, tuple[float, float]] = {}
    for line in output.splitlines():
        fields = line.lstrip("#").split()
        if line.startswith("#"):
            if fields[:1] == ["gpu"]:
                columns = fields
            continue
        row = dict(zip(columns, fields, strict=False))
        # "-" means no data. The process ID is also "-" if no processes use the GPU.
        if not {"pid", "sm", "fb"} <= row.keys() or row["pid"] == "-":
            continue
        pid = int(row["pid"])
        gpu, vram = (0 if row[key] == "-" else float(row[key]) for key in ("sm", "fb"))
        old_gpu, old_vram = usage.get(pid, (0, 0))
        usage[pid] = (old_gpu + gpu, old_vram + vram)
    return usage


def parse_ps(output: str) -> list[Process]:
    """Parse the output of ps.

    :param output: output with the columns UID, user, PID, RSS, %CPU and %MEM
    :return: processes
    """
    processes: list[Process] = []
    for line in output.splitlines():
        uid, user, pid, rss, cpu, mem = line.split()
        processes.append(Process(int(uid), user, int(pid), int(rss), float(cpu), float(mem)))
    return processes


def sum_by_user(
        processes: Iterable[Process],
        gpu_usage: dict[int, tuple[float, float]],
        non_system: bool = False,
        keep: Collection[str] = ()) -> tuple[dict[str, Usage], Usage]:
    """Sum the resource usage of each user.

    :param processes: processes of all users
    :param gpu_usage: GPU usage percentage and VRAM in MiB for each process ID
    :param non_system: whether to list only the non-system users
    :param keep: system users to list even if non_system is True
    :return: usage of each listed user, and the total usage of the other users
    """
    users: dict[str, Usage] = {}
    others = Usage()
    for process in processes:
        is_normal = process.uid >= MIN_UID and process.uid != NOBODY_UID
        is_listed = not non_system or is_normal or process.user in keep
        gpu, vram = gpu_usage.get(process.pid, (0, 0))
        (users.setdefault(process.user, Usage()) if is_listed else others).add(
            Usage(process.cpu, process.mem, process.rss_kib, gpu, vram, 1))
    return users, others


def main(argv: Sequence[str] | None = None) -> None:
    """Print the resource usage of each user.

    :param argv: command-line arguments, or None to use sys.argv
    :raises SystemExit: if the processes could not be listed
    """
    parser = argparse.ArgumentParser(
        prog="per-user-usage", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--non-system", action="store_true",
        help=f"list only the users with a UID of {MIN_UID} or more, excluding nobody ({NOBODY_UID}), "
             "and the users of --keep. The rest are summed on the line OTHERS before the total.")
    parser.add_argument(
        "--keep", default=DEFAULT_KEEP, metavar="USERS",
        help="comma-separated system users that --non-system shows (default: %(default)s)")
    parser.add_argument("--sort-by-name", action="store_true", help="sort by the username instead of the CPU usage")
    args = parser.parse_args(argv)

    show_gpu = command_exists("nvidia-smi")
    gpu_usage = parse_pmon(run_cmd(["nvidia-smi", "pmon", "-c", "1", "-s", "um"]) or "") if show_gpu else {}
    # The user column is wide, since ps shows longer usernames as UIDs.
    output = run_cmd(["ps", "-eo", "uid=,user:32=,pid=,rss=,%cpu=,%mem="])
    if output is None:
        raise SystemExit("Could not list the processes with ps.")
    users, others = sum_by_user(parse_ps(output), gpu_usage, args.non_system, args.keep.split(","))
    print(format_table(users, others, show_gpu, args.sort_by_name))


if __name__ == "__main__":
    main()
