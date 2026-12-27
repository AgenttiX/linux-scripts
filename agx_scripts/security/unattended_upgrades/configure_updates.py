#!/usr/bin/env python3
"""Configure unattended upgrades, and install a script for rebooting when necessary.

This script should be run as root.

Based on:
https://askubuntu.com/a/1009096/
"""

import pathlib
import shutil
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent.parent))
from agx_scripts.install.utils import require_root
from agx_scripts.utils.files import install_file

SCRIPT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent
CONFIG_SOURCE: pathlib.Path = SCRIPT_DIR / "50unattended-upgrades"
CONFIG_BACKUP: pathlib.Path = SCRIPT_DIR / "50unattended-upgrades.bak"
CONFIG_TARGET: pathlib.Path = pathlib.Path("/etc/apt/apt.conf.d/50unattended-upgrades")
SCRIPT_SOURCE: pathlib.Path = SCRIPT_DIR / "reboot_if_needed.py"
SCRIPT_TARGET: pathlib.Path = pathlib.Path("/usr/local/bin/reboot_if_needed.py")


def backup_config(config: pathlib.Path = CONFIG_TARGET, backup: pathlib.Path = CONFIG_BACKUP) -> None:
    """Back up the original config. An existing backup is not overwritten.

    :param config: path to the config
    :param backup: path to the backup
    """
    if not config.is_file():
        print("No previous config file was found. No need to backup.")
    elif backup.exists():
        print("Backup already exists.")
    else:
        print("Backing up old configuration to .bak")
        shutil.copyfile(config, backup)


def main() -> None:
    """Install the config and the script."""
    require_root()
    backup_config()
    print("Installing config.")
    install_file(CONFIG_SOURCE, CONFIG_TARGET)
    print("Installing script.")
    install_file(SCRIPT_SOURCE, SCRIPT_TARGET, mode=0o755)
    print('Ready. Please add something like this to "sudo crontab -e":')
    print(f"0 03 * * 7 {SCRIPT_TARGET} >> /var/log/reboot_history.log")


if __name__ == "__main__":
    main()
