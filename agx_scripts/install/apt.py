"""Install packages with apt."""

from collections.abc import Sequence
import logging
import os
import subprocess

from agx_scripts.install import utils
from agx_scripts.utils.misc import command_exists
from agx_scripts.utils.root import is_root

logger: logging.Logger = logging.getLogger(__name__)


def _run_apt(*args: str | os.PathLike[str]) -> None:
    """Run apt with sudo if not already root, letting it ask questions from the user.

    :param args: arguments for apt
    :raises SystemExit: if apt fails or the user declines the installation
    """
    try:
        utils.run([*([] if is_root() else ["sudo"]), "apt", *args])
    except subprocess.CalledProcessError as e:
        raise SystemExit(f"Running apt failed: {e}") from e


def ensure_command(command: str, package: str) -> None:
    """Install a package if the command that it provides is not available.

    :param command: name of the command
    :param package: name of the package
    :raises SystemExit: if the command is still not available
    """
    if command_exists(command):
        return
    print(f'The command "{command}" was not found. Installing the package "{package}".', flush=True)
    install([package], update=True)
    if not command_exists(command):
        raise SystemExit(f'The command "{command}" was not found.')


def install(packages: Sequence[str | os.PathLike[str]], update: bool = False, assume_yes: bool = False) -> None:
    """Install packages with apt, using sudo if not already root.

    Nothing is done on systems without apt.

    :param packages: package names or paths to .deb files
    :param update: whether to update the package lists first
    :param assume_yes: whether to skip the confirmations
    :raises SystemExit: if apt fails or the user declines the installation
    """
    # These are printed instead of logged, as the scripts that use this have different logging configurations.
    if not command_exists("apt"):
        print('The command "apt" was not found. Using only the tools that are already installed.', flush=True)
        return
    if update:
        update_lists()
    print("Installing packages with apt.", flush=True)
    _run_apt("install", *(["--yes"] if assume_yes else []), *packages)


def update_lists() -> None:
    """Update the package lists, using sudo if not already root.

    :raises SystemExit: if apt fails
    """
    print("Updating the package lists.", flush=True)
    _run_apt("update")
