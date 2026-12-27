#!/usr/bin/env python3
"""Test the real capacity and integrity of flash memory with f3.

Fills the free space of the given filesystem with test files and then validates them.
Existing files are not modified. The test files (``*.h2w``) are not removed after the test.

Usage: ``./agx_scripts/testing/f3.py PATH``, or ``python3 -m agx_scripts.testing.f3 PATH`` in the repository directory.
"""

import argparse
import logging
import pathlib
import shutil
import subprocess
import sys
import time

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import apt
from agx_scripts.utils.info import DiskInfo, MountInfo
from agx_scripts.utils.misc import line_buffer_stdout, print_info
from agx_scripts.utils.run import run_live

logger: logging.Logger = logging.getLogger(__name__)

LOG_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent / "logs"


def install_f3(update: bool = True) -> None:
    """Install f3 if necessary.

    :param update: whether to update the package lists first
    :raises SystemExit: if f3 is still not available
    """
    if shutil.which("f3write") and shutil.which("f3read"):
        return
    print_info("F3 seems not to be installed. Installing.")
    apt.install(["f3"], update=update)
    if shutil.which("f3write") is None or shutil.which("f3read") is None:
        raise SystemExit("F3 was not found.")


def print_device_info(path: pathlib.Path) -> None:
    """Print information about the device that contains the given path, if available.

    :param path: path within the mount
    """
    try:
        device_info = DiskInfo(MountInfo(str(path)).device)
        device_info.print()
        device_info.lsblk()
    except (IndexError, OSError, subprocess.CalledProcessError) as e:
        # E.g. SD cards and NVMe drives don't have all of the information.
        logger.warning("Getting the device information failed: %r", e)
        print("Some of the device information is not available.")


def setup_logging() -> None:
    """Configure logging to a timestamped file."""
    LOG_DIR.mkdir(exist_ok=True)
    logging.basicConfig(
        handlers=[logging.FileHandler(LOG_DIR / f"f3_{time.strftime('%Y-%m-%d_%H-%M-%S')}.txt")],
        level=logging.DEBUG,
        format="%(asctime)s %(levelname)-8s %(message)s",
    )


def main(argv: list[str] | None = None) -> None:
    """Write and verify test data on the given mount point with f3.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    :raises SystemExit: if the path is not a directory, or f3 is not available or fails
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", type=pathlib.Path, help="mount point path")
    args = parser.parse_args(argv)
    path: pathlib.Path = args.path.resolve()
    if not path.is_dir():
        parser.error(f"The path should be to a directory: {path}")

    setup_logging()
    line_buffer_stdout()
    install_f3()
    print_device_info(path)
    for command in ("f3write", "f3read"):
        # By default f3 shows its progress only if its output is a terminal.
        return_code = run_live([command, "--show-progress=1", str(path)])
        if return_code:
            raise SystemExit(f"{command} failed with code {return_code}.")


if __name__ == "__main__":
    main()
