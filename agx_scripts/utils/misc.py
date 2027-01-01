"""Utility methods for scripts.

Import this as ``from agx_scripts.utils import misc``.
Scripts that are run directly have to add the repository directory to the beginning of ``sys.path`` first.
Only the Python standard library is used, as this is also run with the system Python as root.
"""

import getpass
import io
import logging
import os
import pwd
import shutil
import sys

logger: logging.Logger = logging.getLogger(__name__)


def apply_backspaces(text: str) -> str:
    """Remove the characters that have been erased with backspaces, e.g. in progress indicators.

    :param text: text with backspaces
    :return: text as it is shown on a terminal
    """
    chars: list[str] = []
    for char in text:
        if char != "\b":
            chars.append(char)
        elif chars:
            chars.pop()
    return "".join(chars)


def command_exists(command: str) -> bool:
    """Check whether a command is available in PATH.

    :param command: name of the command
    :return: whether the command exists
    """
    return shutil.which(command) is not None


def get_user() -> str:
    """Get the name of the user that executed this process, even if sudo was used.

    Based on https://unix.stackexchange.com/a/626389/
    """
    try:
        return os.getlogin()
    except OSError:
        # Some Ubuntu installations and systemd services don't support os.getlogin()
        pass

    if "USER" not in os.environ:
        # Possibly a systemd service, but no sudo was used.
        return getpass.getuser()
    user = os.environ["USER"]

    if user == "root":
        if "SUDO_USER" in os.environ:
            return os.environ["SUDO_USER"]

        if "PKEXEC_UID" in os.environ:
            pkexec_uid = int(os.environ["PKEXEC_UID"])
            return pwd.getpwuid(pkexec_uid).pw_name

    return user


def is_virtual() -> bool:
    """Check whether the system is a virtual machine."""
    with open("/proc/cpuinfo") as file:
        return "hypervisor" in file.read()


def line_buffer_stdout() -> None:
    """Keep the printed messages in order with the output of subprocesses, also when the output is piped."""
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(line_buffering=True)


def print_info(text: str) -> None:
    """Print the text and log it at the info level."""
    print(text)
    logger.info(text)


def yes_or_no() -> bool:
    """Ask the user a yes/no question.

    :return: whether the user answered yes
    """
    return choice(["y", "n"]) == "y"


def choice(choices: list[str]) -> str:
    """Ask the user to select one of the given choices.

    :param choices: the allowed answers in lower case
    :return: the selected choice
    """
    while True:
        reply = input(f"({'/'.join(choices)})").lower().strip()
        if reply in choices:
            return reply
        print("Invalid answer. Did you make a typo?")
