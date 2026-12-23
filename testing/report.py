#!/usr/bin/env python3
"""Mika's reporting script, which collects system information and security scan results to an archive.

https://github.com/AgenttiX/linux-scripts

Should be run as a normal user. Uses sudo for the steps that require root privileges.
The report contains e.g. serial numbers and system logs, and should therefore not be published.

Usage: ``./testing/report.py [arguments]``, or ``python3 -m testing.report [arguments]`` in the repository directory.
"""

import argparse
import logging
import pathlib
import platform
import shutil
import subprocess
import sys
import time

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from git.commit import get_commit_hash
from install import apt
from sysinfo import dump
from testing import security
from utils.misc_utils import line_buffer_stdout, print_info
from utils.root import alert_if_root
from utils.run import run_interactive

logger: logging.Logger = logging.getLogger(__name__)

DEPENDENCIES: tuple[str, ...] = (
    "7zip", "acpi", "clinfo", "dmidecode", "git", "i2c-tools", "lm-sensors", "lshw", "lsscsi",
    "vainfo", "vdpauinfo", "vulkan-tools",
)
#: Kernel modules for decode-dimms
#: https://superuser.com/a/1499521/
#: Some of these are not present on all systems.
#: https://bbs.archlinux.org/viewtopic.php?id=292830
DIMM_MODULES: tuple[str, ...] = ("at24", "ee1004", "i2c-i801", "i2c-amd-mp2-pci", "eeprom")
SCRIPT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent


def configure_sensors(already_installed: bool) -> None:
    """Load the kernel modules for decode-dimms, and configure lm-sensors if it was just installed.

    :param already_installed: whether lm-sensors was installed already before running this script
    """
    if shutil.which("decode-dimms"):
        print_info("Loading kernel modules for decode-dimms.")
        for module in DIMM_MODULES:
            run_interactive(["modprobe", module], check=False, sudo=True)

    # It's not clear whether this should be before or after loading the kernel modules.
    # As this is after loading them, it could detect more devices, but on the other hand
    # it might access some devices that it shouldn't.
    # TODO: test that this works
    if not already_installed and shutil.which("sensors"):
        print_info("lm-sensors was installed with this run of the script.")
        print_info("Therefore the sensors haven't been configured yet and should be configured now.")
        run_interactive(["sensors-detect"], check=False, sudo=True)


def create_archive(directory: pathlib.Path, timestamp: str) -> pathlib.Path:
    """Compress the report.

    :param directory: report directory
    :param timestamp: timestamp for the file name
    :return: path of the archive
    """
    path = directory.with_name(f"{directory.name}_{timestamp}.7z")
    run_interactive(["7zr", "a", "-mx=9", str(path), str(directory)])
    return path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command-line arguments.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :return: parsed arguments
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-report", help="Do not create an archive of the results", action="store_true")
    parser.add_argument("--no-security", help="Do not run the security scanners", action="store_true")
    return parser.parse_args(argv)


def prepare_directory(directory: pathlib.Path, timestamp: str) -> None:
    """Create the report directory, remove old results and add the readme.

    :param directory: report directory
    :param timestamp: timestamp for the readme
    """
    directory.mkdir(parents=True, exist_ok=True)
    old_results = list(directory.iterdir())
    if old_results:
        print_info("Cleaning the report directory.")
    for path in old_results:
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink()
    try:
        commit = get_commit_hash(SCRIPT_DIR)
    except (OSError, subprocess.CalledProcessError) as e:
        print_info(f"Getting the current commit failed. Linking to the master branch in the readme instead: {e}")
        commit = "master"
    (directory / "README.txt").write_text(
        f"This report was created on {platform.node()} at {timestamp} using Mika's reporting script:\n"
        f"https://github.com/AgenttiX/linux-scripts/blob/{commit}/testing/report.py\n",
        encoding="utf-8")


def main(argv: list[str] | None = None, directory: pathlib.Path = security.REPORT_DIR) -> None:
    """Create the report.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :param directory: report directory. Its old contents are removed.
    :raises SystemExit: if installing the dependencies or creating the archive fails
    """
    args = parse_args(argv)
    alert_if_root(fail=True)
    line_buffer_stdout()
    timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")

    # This has to be checked before installing the dependencies.
    sensors_installed = shutil.which("sensors") is not None
    apt.install(DEPENDENCIES, update=True)
    if not args.no_security:
        security.install_scanners()
    configure_sensors(already_installed=sensors_installed)

    prepare_directory(directory, timestamp)
    dump.write_basic_info(directory)

    # These should be first so that the probability of having to ask sudo password again is minimized.
    print_info("Running the reporting commands that require sudo access.")
    print_info("If these take a while, then you may be asked to input your sudo password again.")
    dump.dump_root_info(directory)
    if not args.no_security:
        security.run_scanners(directory)

    print_info("Running the reporting commands that do not require sudo access.")
    print_info("You should no longer be asked for your sudo password.")
    dump.dump_user_info(directory)

    if not args.no_report:
        try:
            path = create_archive(directory, timestamp)
        except (OSError, subprocess.CalledProcessError) as e:
            raise SystemExit(f"Creating the archive failed: {e}") from e
        print_info(f"The report is ready: {path}")


if __name__ == "__main__":
    main()
