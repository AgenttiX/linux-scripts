"""Utilities for working with files.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

import os
import pathlib
import tempfile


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
