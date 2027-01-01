#!/usr/bin/env python3

"""Configure Git to use the shared config of this directory and a private config.

Links ``~/.config/git`` to this directory:
a symbolic link on Linux and a directory junction on Windows,
neither of which requires administrator privileges.
An existing ``~/.config/git`` directory is moved to a backup next to it.

The shared config includes ``~/.config/git/config_private``,
so the private config is made available as ``config_private`` in this directory.
On Linux it is a symbolic link to the private config.
On Windows it is a copy, since a symbolic link to a file requires administrator privileges or Developer Mode,
so rerun this script after editing the private config.
``config_private`` is in ``.gitignore``.

Usage: ``python3 -m agx_scripts.git <private Git config>`` in the repository directory.
The private config is either an absolute path or a filename in ``private-scripts/git/``,
which is presumed to be next to this repository, e.g. ``python3 -m agx_scripts.git config_personal``.
"""

import argparse
from collections.abc import Sequence
import pathlib
import shutil
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.links import link_path

GIT_DIR = pathlib.Path(__file__).resolve().parent
CONFIG_DIR = pathlib.Path.home() / ".config" / "git"
PRIVATE_CONFIG_NAME = "config_private"
PRIVATE_GIT_DIR = GIT_DIR.parent.parent.parent / "private-scripts" / "git"


def install_private_config(
        source: pathlib.Path,
        target_dir: pathlib.Path = GIT_DIR,
        copy: bool = sys.platform == "win32") -> pathlib.Path:
    """Make the private config available as ``config_private`` in the target directory.

    :param source: private config file
    :param target_dir: directory of the shared config
    :param copy: copy the file instead of creating a symbolic link
    :return: path of the installed private config
    :raises FileNotFoundError: if the private config does not exist
    :raises ValueError: if the private config is the installed file itself
    """
    source = source.resolve(strict=True)
    if not source.is_file():
        msg = f"The private Git config is not a file: {source}"
        raise FileNotFoundError(msg)
    dest = target_dir / PRIVATE_CONFIG_NAME
    if dest.exists() and not dest.is_symlink() and dest.samefile(source):
        msg = f"The private Git config must be outside of {target_dir}: {source}"
        raise ValueError(msg)
    # Remove the old file or link first, so that copying cannot write through a link to the private config.
    dest.unlink(missing_ok=True)
    if copy:
        shutil.copyfile(source, dest)
    else:
        dest.symlink_to(source)
    return dest


def resolve_private_config(path: pathlib.Path, private_dir: pathlib.Path = PRIVATE_GIT_DIR) -> pathlib.Path:
    """Get the path of the private config, presuming non-absolute paths to be in the private config directory.

    :param path: absolute path, or a filename in the private config directory
    :param private_dir: directory of the private configs
    :return: path of the private config, which may not exist
    """
    # Joining with an absolute path results in the absolute path itself.
    return private_dir / path


def main(argv: Sequence[str] | None = None) -> int:
    """Configure Git with the shared config and the given private config.

    :param argv: command-line arguments, or None to use sys.argv
    :return: exit code
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "private_config", type=pathlib.Path,
        help=f"private Git config: an absolute path or a filename in {PRIVATE_GIT_DIR}")
    args = parser.parse_args(argv)

    private_config = resolve_private_config(args.private_config)
    if not private_config.is_file():
        print(f"The private Git config does not exist: {private_config}", file=sys.stderr)
        return 1
    try:
        install_private_config(private_config)
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    action = "Copied" if sys.platform == "win32" else "Linked"
    print(f"{action} the private config {private_config.resolve()} to {GIT_DIR / PRIVATE_CONFIG_NAME}")
    backup = link_path(CONFIG_DIR, GIT_DIR)
    if backup is not None:
        print(f"Check {backup} for files that should be moved to the new config directory.")

    gitconfig = pathlib.Path.home() / ".gitconfig"
    if gitconfig.exists():
        print(f"Note: {gitconfig} exists, and its settings override the ones in {CONFIG_DIR}.")
    print("Git configured.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
