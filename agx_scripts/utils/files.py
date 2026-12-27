"""Utilities for working with files.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

import os
import pathlib
import tempfile

from agx_scripts.utils.run import run_interactive


def install_file(source: pathlib.Path, target: pathlib.Path, mode: int = 0o644) -> None:
    """Copy a file so that the copy is owned by root, using sudo if not already root.

    Missing parent directories of the target are created.

    :param source: file to copy
    :param target: path of the copy
    :param mode: file permissions
    :raises CalledProcessError: if copying fails
    """
    run_interactive(
        ["install", "-D", "-o", "root", "-g", "root", "-m", f"{mode:o}", str(source), str(target)], sudo=True)


def write_file(path: pathlib.Path, content: str | bytes, mode: int = 0o644) -> None:
    """Write a file atomically with the given permissions.

    :param path: path of the file
    :param content: content of the file
    :param mode: file permissions
    """
    data = content.encode() if isinstance(content, str) else content
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(data)
        os.chmod(temp_path, mode)
        os.replace(temp_path, path)
    except BaseException:
        pathlib.Path(temp_path).unlink(missing_ok=True)
        raise
