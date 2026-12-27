#!/usr/bin/env python3
"""Install the custom PipeWire config and restart PipeWire.

This script should be run as a normal user. Uses sudo for copying the config.

PipeWire merges the files in ``pipewire.conf.d/`` with its default config.
https://docs.pipewire.org/page_man_pipewire_conf_5.html
"""

import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent.parent))
from agx_scripts.install.utils import require_not_root
from agx_scripts.utils.files import install_file
from agx_scripts.utils.run import run

CONFIG_PATH: pathlib.Path = pathlib.Path(__file__).resolve().parent / "agx-custom.conf"
#: Directory of the default configs of PipeWire. This exists only if PipeWire is installed.
DEFAULT_CONF_DIR: pathlib.Path = pathlib.Path("/usr/share/pipewire")
TARGET_PATH: pathlib.Path = pathlib.Path("/etc/pipewire/pipewire.conf.d") / CONFIG_PATH.name


def main(default_conf_dir: pathlib.Path = DEFAULT_CONF_DIR) -> None:
    """Install the config and restart PipeWire.

    :param default_conf_dir: directory of the default configs of PipeWire
    :raises SystemExit: if run as root or if PipeWire is not installed
    """
    require_not_root()
    if not default_conf_dir.is_dir():
        raise SystemExit(f'PipeWire configuration directory was not found at "{default_conf_dir}".')
    install_file(CONFIG_PATH, TARGET_PATH)
    run(["systemctl", "--user", "restart", "pipewire.service", "pipewire-pulse.service"])


if __name__ == "__main__":
    main()
