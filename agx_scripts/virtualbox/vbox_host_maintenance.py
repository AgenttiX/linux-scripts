#!/usr/bin/env python3
"""Optimize all VirtualBox disk images on the host.

This requires that the free space in the guests has already been zeroed.
"""

from collections.abc import Iterable
import pathlib
import subprocess
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.misc import yes_or_no
from agx_scripts.utils.run import run, run_live, tool_exists


def optimize_image(path: str) -> None:
    """Compact a disk image.

    :param path: path to the image
    :raises CalledProcessError: if compacting fails
    """
    print(f"Optimizing {path}")
    command = ["vboxmanage", "modifymedium", "disk", path, "--compact"]
    return_code = run_live(command)
    if return_code:
        raise subprocess.CalledProcessError(return_code, command)


def parse_image_paths(lines: Iterable[str]) -> list[str]:
    """Parse the output of ``vboxmanage list hdds``.

    :param lines: output lines
    :return: paths to the disk images
    """
    prefix = "Location:"
    return [line.removeprefix(prefix).strip() for line in lines if line.startswith(prefix)]


def main() -> None:
    """Ask the user whether to optimize the disk images, and optimize them."""
    if not tool_exists("vboxmanage"):
        return
    _, lines = run(["vboxmanage", "list", "hdds"], get_output=True, print_output=False)
    paths = parse_image_paths(lines)
    if not paths:
        print("No VirtualBox disk images were found.")
        return
    print("Found the following images:")
    for path in paths:
        print(path)
    print("Do you want to optimize these?")
    if not yes_or_no():
        return
    print("Optimizing. Don't interrupt the procedure!")
    for path in paths:
        optimize_image(path)


if __name__ == "__main__":
    main()
