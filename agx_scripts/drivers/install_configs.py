#!/usr/bin/env python3
"""Install the X.Org and refresh rate configs of this directory.

This script should be run as root.
"""

import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install.utils import require_root
from agx_scripts.utils.files import write_file

ENVIRONMENT_DIR: pathlib.Path = pathlib.Path("/etc/environment.d")
SCRIPT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent
XORG_CONF_DIR: pathlib.Path = pathlib.Path("/etc/X11/xorg.conf.d")


def install_configs(environment_dir: pathlib.Path = ENVIRONMENT_DIR, xorg_dir: pathlib.Path = XORG_CONF_DIR) -> None:
    """Copy the configs to the system directories.

    :param environment_dir: directory for the environment variable configs
    :param xorg_dir: directory for the X.Org configs
    """
    for path in sorted((SCRIPT_DIR / "xorg.conf.d").glob("*.conf")):
        write_file(xorg_dir / path.name, path.read_bytes())
    refresh_rate = SCRIPT_DIR / "50-refresh-rate.conf"
    write_file(environment_dir / refresh_rate.name, refresh_rate.read_bytes())


def main() -> None:
    """Install the configs."""
    require_root()
    print("Installing configs.")
    install_configs()
    print("Configs installed.")


if __name__ == "__main__":
    main()
