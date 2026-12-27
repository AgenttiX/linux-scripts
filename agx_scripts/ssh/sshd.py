"""Utilities for configuring the SSH server.

Only the Python standard library is used, as this is run with the system Python as root.
"""

import pathlib
import re

from agx_scripts.utils.files import edit_file
from agx_scripts.utils.run import run_cmd

SSHD_CONFIG: pathlib.Path = pathlib.Path("/etc/ssh/sshd_config")


def edit_config(text: str, option: str, value: str) -> str:
    """Set a global option in the content of an SSH server config.

    The SSH server uses the first value of each option.
    The options after the first Match line are not global, and therefore they are not changed.

    :param text: content of the config
    :param option: name of the option
    :param value: value of the option
    :return: new content of the config
    """
    new_line = f"{option} {value}"
    lines = text.splitlines()
    end = next((i for i, line in enumerate(lines) if re.match(r"\s*Match\s", line, re.IGNORECASE)), len(lines))
    active = [i for i in range(end) if re.match(rf"\s*{option}[\s=]", lines[i], re.IGNORECASE)]
    commented = [i for i in range(end) if re.match(rf"#{option}\s", lines[i], re.IGNORECASE)]
    if active:
        lines[active[0]] = new_line
    elif commented:
        # The commented line shows the default value, so keep it.
        lines.insert(commented[0] + 1, new_line)
    else:
        lines.insert(end, new_line)
    return "\n".join(lines) + "\n"


def set_option(option: str, value: str, path: pathlib.Path = SSHD_CONFIG) -> None:
    """Set a global option in the SSH server config and check that it is effective.

    :param option: name of the option
    :param value: value of the option
    :param path: path to the config
    :raises SystemExit: if the option is overridden, e.g. by a file in ``/etc/ssh/sshd_config.d/``
    """
    edit_file(path, lambda text: edit_config(text, option, value))
    # This prints the effective configuration with the names of the options in lower case.
    output = run_cmd(["sshd", "-T", "-f", str(path)])
    if output is None:
        print(f"Warning: could not check whether the option {option} is effective.")
    elif f"{option.lower()} {value}" not in output.splitlines():
        raise SystemExit(
            f'"{option} {value}" was set in {path}, but it is not effective. '
            "It may be overridden by a file in /etc/ssh/sshd_config.d/.")
