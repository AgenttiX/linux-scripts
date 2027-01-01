"""Shared utilities for the installation scripts.

The scripts in this directory can be run directly (e.g. ``./agx_scripts/install/install.py``).
They add the repository directory to ``sys.path`` before importing this module as ``agx_scripts.install.utils``.
Only the Python standard library is used, as these scripts are run with the system Python, also as root.
"""

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
import logging
import os
import pathlib
import platform
import subprocess
import typing

from agx_scripts.sysinfo.chassis import detect_chassis
from agx_scripts.sysinfo.os import os_release
from agx_scripts.utils.misc import command_exists
from agx_scripts.utils.read import read_text

logger: logging.Logger = logging.getLogger(__name__)

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
REPO_DIR = SCRIPT_DIR.parent.parent
#: Mapping from kernel machine names to Debian architecture names
ARCHITECTURES = {
    "aarch64": "arm64",
    "armv7l": "armhf",
    "i386": "i386",
    "i686": "i386",
    "ppc64le": "ppc64el",
    "riscv64": "riscv64",
    "s390x": "s390x",
    "x86_64": "amd64",
}
CPUINFO_PATH: pathlib.Path = pathlib.Path("/proc/cpuinfo")
DMI_CHASSIS_TYPE_PATH: pathlib.Path = pathlib.Path("/sys/class/dmi/id/chassis_type")
MACHINE_INFO_PATH: pathlib.Path = pathlib.Path("/etc/machine-info")
OS_RELEASE_PATH: pathlib.Path = pathlib.Path("/etc/os-release")


@dataclass(frozen=True, slots=True)
class SystemInfo:
    """Information about the system that affects what software is installed."""

    arch: str
    chassis: str
    #: Value of ``XDG_CURRENT_DESKTOP``, or an empty string for headless systems
    desktop_env: str
    has_intel_cpu: bool
    has_nvidia_gpu: bool
    is_physical: bool
    os_release: dict[str, str]

    @property
    def is_desktop(self) -> bool:
        """Whether the system has a desktop environment."""
        return bool(self.desktop_env)

    @property
    def is_laptop(self) -> bool:
        """Whether the system is a laptop."""
        return self.chassis == "laptop"

    @classmethod
    def detect(cls, desktop_env: str | None = None) -> SystemInfo:
        """Detect the information of the current system.

        :param desktop_env: Desktop environment override.
            This is needed when running with sudo, as sudo does not preserve ``XDG_CURRENT_DESKTOP``.
        :return: system information
        """
        cpuinfo = read_text(CPUINFO_PATH) or ""
        is_physical = "hypervisor" not in cpuinfo
        if desktop_env is None:
            desktop_env = os.environ.get("XDG_CURRENT_DESKTOP", "")
        machine = platform.machine()
        return cls(
            arch=ARCHITECTURES.get(machine, machine),
            chassis=detect_chassis(
                machine_info=read_text(MACHINE_INFO_PATH) or "",
                dmi_chassis_type=read_text(DMI_CHASSIS_TYPE_PATH) or "",
                is_physical=is_physical,
            ),
            desktop_env=desktop_env,
            has_intel_cpu="GenuineIntel" in cpuinfo,
            has_nvidia_gpu=command_exists("nvidia-smi"),
            is_physical=is_physical,
            os_release=os_release(read_text(OS_RELEASE_PATH) or ""),
        )


def add_common_args(parser: argparse.ArgumentParser) -> None:
    """Add the arguments shared by all the installation scripts.

    :param parser: argument parser to add the arguments to
    """
    parser.add_argument(
        "--desktop-env",
        default=None,
        help="Desktop environment (XDG_CURRENT_DESKTOP). An empty string means a headless system. "
             "Defaults to the value of XDG_CURRENT_DESKTOP.",
    )
    parser.add_argument("-y", "--yes", action="store_true", help="Do not ask for confirmations")


def run(
        command: Sequence[str | os.PathLike[str]],
        capture: bool = False,
        check: bool = True,
        **kwargs: typing.Any) -> str:
    """Run a command.

    :param command: command and its arguments
    :param capture: whether to capture and return the standard output
    :param check: whether to raise an exception if the command fails
    :param kwargs: additional arguments for :func:`subprocess.run`
    :return: the standard output with surrounding whitespace removed if captured, otherwise an empty string
    """
    logger.debug("Running: %s", " ".join(str(part) for part in command))
    result = subprocess.run(command, capture_output=capture, check=check, text=True, **kwargs)
    return result.stdout.strip() if capture else ""
