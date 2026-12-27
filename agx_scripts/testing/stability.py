#!/usr/bin/env python3
"""Test the stability of the CPU and RAM with stress-ng and memtester.

Should be run as a normal user. Uses sudo for the steps that require root privileges.

Usage: ``./agx_scripts/testing/stability.py``, or ``python3 -m agx_scripts.testing.stability``
in the repository directory.
"""

# TODO: Work in progress
# - Fix memtester
# - Add CPU stress testing
# - Add GPU stress testing: flatpak install flathub com.geeks3d.furmark

import argparse
import logging
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import apt
from agx_scripts.sysinfo.memory import read_meminfo
from agx_scripts.utils.misc import line_buffer_stdout, print_info
from agx_scripts.utils.root import alert_if_root
from agx_scripts.utils.run import run_interactive

logger: logging.Logger = logging.getLogger(__name__)

DEPENDENCIES: tuple[str, ...] = ("memtester", "stress-ng")
MEMTESTER_ITERATIONS: int = 10


def run_memtester() -> bool:
    """Test half of the free RAM with memtester.

    http://pyropus.ca/software/memtester/

    :return: whether the test succeeded
    """
    free = read_meminfo()["MemFree"] // 1024**2
    tested = free // 2
    print_info(f"Free RAM: {free} MiB, using for memtester: {tested} MiB")
    print_info("Running memtester.")
    # Memtester should be run as root so that it can mlock the memory it tests.
    return run_interactive(["memtester", f"{tested}M", str(MEMTESTER_ITERATIONS)], check=False, sudo=True) == 0


def run_stress_ng() -> bool:
    """Stress the CPU with stress-ng.

    :return: whether the test succeeded
    """
    print_info("Running stress-ng.")
    # Running as root enables e.g. process memory priority in low memory situations.
    return run_interactive(
        ["stress-ng", "--matrix", "-1", "--timeout", "1m", "--metrics", "--perf", "--times", "--tz"],
        check=False, sudo=True) == 0


def main(argv: list[str] | None = None) -> None:
    """Run the stability tests.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :raises SystemExit: if any of the tests fails
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args(argv)
    alert_if_root(fail=True)
    line_buffer_stdout()
    apt.install(DEPENDENCIES, update=True)
    # Run all the tests even if the first one fails.
    results = {"stress-ng": run_stress_ng(), "memtester": run_memtester()}
    failed = [name for name, success in results.items() if not success]
    if failed:
        raise SystemExit(f"Failed tests: {', '.join(failed)}")
    print_info("All tests succeeded.")


if __name__ == "__main__":
    main()
