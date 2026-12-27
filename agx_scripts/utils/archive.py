"""Utilities for creating archives."""

import pathlib

from agx_scripts.utils.run import run_interactive


def create_archive(directory: pathlib.Path, timestamp: str) -> pathlib.Path:
    """Compress a directory to a .7z archive next to it. Requires the package "7zip".

    :param directory: directory to compress
    :param timestamp: timestamp for the file name
    :return: path of the archive
    """
    path = directory.with_name(f"{directory.name}_{timestamp}.7z")
    run_interactive(["7zr", "a", "-mx=9", str(path), str(directory)])
    return path
