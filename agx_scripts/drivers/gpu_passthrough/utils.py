"""Configuration and shared code for GPU passthrough.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

from collections.abc import Sequence
import pathlib
import re

from agx_scripts.utils.misc import command_exists
from agx_scripts.utils.read import read_int, read_text
from agx_scripts.utils.run import run

# --- Configuration, which has to be changed to correspond to your computer ---
ALL_CPUS = "0-63"
#: CPUs that remain available for the host when the virtual machine is running.
#: The rest (24-31,56-63) are pinned to the virtual machine in its libvirt config.
HOST_CPUS = "0-23,32-55"
#: Memory of the virtual machine
MEMORY_MIB = 16384
#: PCIe addresses of the devices to pass through. These can be found with ``agx_scripts/sysinfo/iommu.py``.
#: These have to correspond to ``40-passthrough.rules``.
PCI_DEVICES: tuple[str, ...] = (
    # Nvidia GTX Titan
    "0000:4c:00.0",
    "0000:4c:00.1",
    # USB controller
    "0000:24:00.3",
)

# --- System paths and settings ---
COMPACT_MEMORY_PATH: pathlib.Path = pathlib.Path("/proc/sys/vm/compact_memory")
CPU_DIR: pathlib.Path = pathlib.Path("/sys/devices/system/cpu")
#: Governors for normal use in the order of preference.
#: The available ones depend on the scaling driver, e.g. amd-pstate-epp has only performance and powersave.
DEFAULT_GOVERNORS: tuple[str, ...] = ("ondemand", "schedutil", "powersave")
HUGEPAGES_MAX_TRIES = 1000
HUGEPAGES_PATH: pathlib.Path = pathlib.Path("/proc/sys/vm/nr_hugepages")
HUGEPAGE_SIZE_PATTERN: re.Pattern[str] = re.compile(r"^Hugepagesize:\s+(\d+) kB$", re.MULTILINE)
MEMINFO_PATH: pathlib.Path = pathlib.Path("/proc/meminfo")
SLICES: tuple[str, ...] = ("user.slice", "system.slice", "init.slice")


def allocate_hugepages(memory_mib: int = MEMORY_MIB) -> None:
    """Allocate huge pages for the virtual machine.

    :param memory_mib: amount of memory to allocate
    :raises SystemExit: if all the pages could not be allocated. The allocated pages are then freed.
    """
    pages = hugepage_count(memory_mib, read_text(MEMINFO_PATH) or "")
    print(f"Allocating {pages} huge pages.")
    HUGEPAGES_PATH.write_text(f"{pages}\n")
    for _ in range(HUGEPAGES_MAX_TRIES):
        if read_int(HUGEPAGES_PATH) == pages:
            break
        # Defragment the memory and try again.
        COMPACT_MEMORY_PATH.write_text("1\n")
        HUGEPAGES_PATH.write_text(f"{pages}\n")
    allocated = read_int(HUGEPAGES_PATH)
    if allocated != pages:
        free_hugepages()
        raise SystemExit(f"Only {allocated} / {pages} huge pages could be allocated. Reverted the allocation.")


def default_cpu_governor() -> str:
    """Get the frequency scaling governor for normal use.

    :return: the first of the default governors that is available
    """
    available = (read_text(CPU_DIR / "cpu0" / "cpufreq" / "scaling_available_governors") or "").split()
    return next((governor for governor in DEFAULT_GOVERNORS if governor in available), DEFAULT_GOVERNORS[0])


def free_hugepages() -> None:
    """Free all huge pages."""
    HUGEPAGES_PATH.write_text("0\n")


def hugepage_count(memory_mib: int, meminfo: str) -> int:
    """Get the number of huge pages that corresponds to the given amount of memory.

    :param memory_mib: amount of memory
    :param meminfo: contents of ``/proc/meminfo``
    :return: number of huge pages
    :raises SystemExit: if the size of the huge pages is not available
    """
    match = HUGEPAGE_SIZE_PATTERN.search(meminfo)
    if match is None:
        raise SystemExit("The kernel does not support huge pages.")
    return memory_mib * 1024 // int(match.group(1))


def nodedev_name(address: str) -> str:
    """Get the libvirt node device name of a PCIe device.

    :param address: PCIe address, e.g. ``0000:4c:00.0``
    :return: node device name, e.g. ``pci_0000_4c_00_0``
    """
    return "pci_" + re.sub(r"[:.]", "_", address)


def require_virsh() -> None:
    """Exit before anything has been changed, if libvirt is not installed.

    :raises SystemExit: if virsh is not available
    """
    if not command_exists("virsh"):
        raise SystemExit('The command "virsh" was not found. Please install libvirt.')


def set_allowed_cpus(cpus: str, slices: Sequence[str] = SLICES) -> None:
    """Set the CPUs that the processes of the host can use, until the next boot.

    :param cpus: CPU list, e.g. ``0-23,32-55``
    :param slices: systemd slices to configure
    """
    for name in slices:
        run(["systemctl", "set-property", "--runtime", "--", name, f"AllowedCPUs={cpus}"])


def set_cpu_governor(governor: str) -> None:
    """Set the frequency scaling governor of all CPUs.

    :param governor: name of the governor
    """
    print(f'Setting CPU governor to "{governor}".')
    for path in sorted(CPU_DIR.glob("cpu*/cpufreq/scaling_governor")):
        path.write_text(f"{governor}\n")
