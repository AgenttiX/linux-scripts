#!/usr/bin/env python3

"""Install and configure the SSH server with the configs in ``sshd_config.d/``, and allow SSH in the firewall.

This script should be run as root.
The configs disable password login, so ensure first that you can log in with an SSH key.

Only the Python standard library is used, as this is run with the system Python as root.
"""

import argparse
import pathlib
import re
import sys
import tempfile

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import apt
from agx_scripts.utils.files import edit_file, install_file
from agx_scripts.utils.misc import command_exists
from agx_scripts.utils.root import require_root
from agx_scripts.utils.run import run_cmd, run_interactive

CONFIG_SOURCE_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent / "sshd_config.d"
#: The SSH server refuses to check its config without this directory, which is created when the service starts.
PRIVILEGE_SEPARATION_DIR: pathlib.Path = pathlib.Path("/run/sshd")
SSHD_CONFIG: pathlib.Path = pathlib.Path("/etc/ssh/sshd_config")
SSHD_CONFIG_DIR: pathlib.Path = pathlib.Path("/etc/ssh/sshd_config.d")


def check_config(source_dir: pathlib.Path = CONFIG_SOURCE_DIR, path: pathlib.Path = SSHD_CONFIG) -> None:
    """Check that the SSH server accepts the new config files together with its current config.

    This is done before installing the files, as the SSH server would not start with an invalid config,
    e.g. if its version does not support one of the algorithms.

    :param source_dir: directory of the new config files
    :param path: path to the current config
    :raises SystemExit: if the config is not valid
    """
    PRIVILEGE_SEPARATION_DIR.mkdir(mode=0o755, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", prefix="sshd_config.") as file:
        file.write(f'Include "{source_dir}/*.conf"\n{path.read_text()}')
        file.flush()
        if run_interactive(["sshd", "-t", "-f", file.name], check=False):
            raise SystemExit("The SSH server does not accept the new configuration, so it was not installed.")


def configure_firewall() -> None:
    """Allow SSH in the UFW firewall and enable it."""
    if not command_exists("ufw"):
        print("UFW was not found.")
        return
    print("Creating UFW firewall rule and enabling UFW.")
    run_interactive(["ufw", "allow", "ssh", "comment", "SSH"])
    run_interactive(["ufw", "enable"])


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


def install_configs(source_dir: pathlib.Path = CONFIG_SOURCE_DIR, target_dir: pathlib.Path = SSHD_CONFIG_DIR) -> None:
    """Copy the config files for the SSH server.

    :param source_dir: directory of the new config files
    :param target_dir: directory to copy the files to
    """
    print("Copying configuration files.")
    for source in sorted(source_dir.glob("*.conf")):
        install_file(source, target_dir / source.name)


def restart() -> None:
    """Restart the SSH server."""
    print("Restarting the SSH server.")
    if not command_exists("systemctl"):
        # For distributions without systemd, e.g. OpenWRT
        run_interactive(["/etc/init.d/sshd", "restart"])
        return
    # The service is called "ssh" on Debian-based distributions, where the alias "sshd" does not always exist.
    service = "sshd.service" if run_cmd(["systemctl", "cat", "ssh.service"]) is None else "ssh.service"
    run_interactive(["systemctl", "restart", service])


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


def main() -> None:
    """Install and configure the SSH server."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args()
    require_root()
    apt.install(["openssh-server"], update=True)
    check_config()
    install_configs()
    restart()
    configure_firewall()
    print("SSH server configured. Check that you can log in with an SSH key before closing your current session.")


if __name__ == "__main__":
    main()
