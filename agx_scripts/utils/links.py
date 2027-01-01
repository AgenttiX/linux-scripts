"""Utilities for creating links to files and directories, also on Windows.

Only the Python standard library is used, as this is also run with the system Python.
"""

import datetime
import pathlib
import sys

if sys.platform == "win32":
    import _winapi


def backup_path(path: pathlib.Path) -> pathlib.Path:
    """Get a path for a backup of the given path.

    :param path: path to back up
    :return: path with a timestamp suffix in the same directory
    """
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return path.with_name(f"{path.name}.backup_{timestamp}")


def create_link(link: pathlib.Path, target: pathlib.Path) -> None:
    """Create a link to a file or directory.

    Links to directories don't require administrator privileges on Windows, but links to files do.

    :param link: path of the link to create
    :param target: existing file or directory that the link points to
    """
    target = target.resolve()
    if sys.platform == "win32" and target.is_dir():
        # Unlike symbolic links, directory junctions can be created without administrator privileges.
        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target)


def is_link(path: pathlib.Path) -> bool:
    """Check whether the path is a symbolic link or a directory junction.

    :param path: path to check
    :return: whether the path is a link
    """
    return path.is_symlink() or path.is_junction()


def link_path(link: pathlib.Path, target: pathlib.Path) -> pathlib.Path | None:
    """Link a path to the target, unless it already is.

    An existing link elsewhere is replaced, and an existing file or directory is moved to a backup.

    :param link: path of the link
    :param target: existing file or directory that the link points to
    :return: path of the backup, if one was created
    :raises FileNotFoundError: if the target does not exist
    """
    target = target.resolve(strict=True)
    backup = None
    if is_link(link):
        if link.resolve() == target:
            print(f"{link} already links to {target}.")
            return None
        print(f"Replacing the link {link} -> {link.resolve()}")
        remove_link(link)
    elif link.exists():
        backup = backup_path(link)
        link.rename(backup)
        print(f"Moved the existing {link} to {backup}")
    link.parent.mkdir(parents=True, exist_ok=True)
    create_link(link, target)
    print(f"Linked {link} -> {target}")
    return backup


def remove_link(path: pathlib.Path) -> None:
    """Remove a symbolic link or a directory junction without touching its target.

    :param path: link to remove
    """
    if path.is_junction():
        # A junction is removed like an empty directory.
        path.rmdir()
    else:
        path.unlink()
