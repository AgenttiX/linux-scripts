#!/usr/bin/env python3
"""Start a long SMART test on all storage devices.

The tests run in the background within the devices.
The results can be viewed later with ``sudo smartctl --all /dev/DEVICE``.

Should be run as a normal user. Uses sudo for the steps that require root privileges.

Usage: ``./testing/disk_test.py``, or ``python3 -m testing.disk_test`` in the repository directory.
"""

import argparse
import logging
import pathlib
import shutil
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from install import apt
from sysinfo.common import run_cmd
from sysinfo.dump import parse_smartctl_scan
from utils.misc_utils import line_buffer_stdout, print_info
from utils.root import alert_if_root
from utils.run import run_interactive

logger: logging.Logger = logging.getLogger(__name__)


def start_tests(disks: list[str]) -> list[str]:
    """Start a long SMART test on the given disks.

    :param disks: device paths
    :return: the disks for which starting the test failed
    """
    failed: list[str] = []
    for disk in disks:
        print_info(f"#####\n# Starting long SMART test on {pathlib.Path(disk).name}\n#####")
        if run_interactive(["smartctl", "--test=long", disk], check=False, sudo=True):
            failed.append(disk)
        print()
    return failed


def main(argv: list[str] | None = None) -> None:
    """Start the tests.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :raises SystemExit: if smartctl or disks are not found, or starting some of the tests fails
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args(argv)
    alert_if_root(fail=True)
    line_buffer_stdout()

    if shutil.which("smartctl") is None:
        print_info("smartmontools seems not to be installed. Installing.")
        apt.install(["smartmontools"])
        if shutil.which("smartctl") is None:
            raise SystemExit('The command "smartctl" was not found.')
    disks = parse_smartctl_scan(run_cmd(["smartctl", "--scan"]) or "")
    if not disks:
        raise SystemExit("No storage devices were found.")
    failed = start_tests(disks)
    if failed:
        raise SystemExit(f"Starting the test failed for: {', '.join(failed)}")


if __name__ == "__main__":
    main()
