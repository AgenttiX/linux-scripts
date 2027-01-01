"""Utilities for checking and obtaining root privileges.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

from collections.abc import Sequence
import logging
import os
import sys

from agx_scripts.utils.misc import print_info

logger: logging.Logger = logging.getLogger(__name__)


def alert_if_not_root(fail: bool = True) -> None:
    """Warn if the script is not run as root.

    :param fail: whether to raise an error instead of only warning
    :raises PermissionError: if not run as root and fail is True
    """
    if os.geteuid() != 0:
        text = "This script should be run as root."
        if fail:
            logger.error(text)
            raise PermissionError(text)
        print(text)
        logger.warning(text)


def alert_if_root(fail: bool = False) -> None:
    """Warn if the script is run as root.

    :param fail: whether to raise an error instead of only warning
    :raises RuntimeError: if run as root and fail is True
    """
    if os.geteuid() == 0:
        text = "Warning! This script should not be run as root for security reasons!"
        if fail:
            logger.error(text)
            raise RuntimeError(text)
        print(text)
        logger.warning(text)


def is_root() -> bool:
    """Check whether the script is run as root.

    :return: whether the effective user is root
    """
    return os.geteuid() == 0


def require_not_root() -> None:
    """Exit if the script is run as root."""
    if is_root():
        raise SystemExit("This script should not be run as root.")


def require_root() -> None:
    """Exit if the script is not run as root."""
    if not is_root():
        raise SystemExit("This script should be run as root.")


def rerun_as_root(script: str, args: Sequence[str] = ()) -> None:
    """Replace this process with the given Python script run as root with sudo, if not already root.

    :param script: path to the script
    :param args: arguments for the script
    """
    if os.geteuid() == 0:
        return
    print_info("Root privileges are required. Re-running with sudo.")
    os.execvp("sudo", ["sudo", sys.executable, os.path.abspath(script), *args])
