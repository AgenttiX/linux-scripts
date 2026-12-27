#!/usr/bin/env python3
"""Configure the tablet configuration script to be run when plugging in the tablet.

This script should be run as a normal user. Uses sudo for the steps that require root privileges.
"""

import getpass
import pathlib
import sys
import tempfile

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.drivers import udev
from agx_scripts.install import apt
from agx_scripts.install.utils import require_not_root
from agx_scripts.utils.files import install_file
from agx_scripts.utils.run import run_interactive

LAUNCHER_PATH: pathlib.Path = pathlib.Path("/usr/local/bin/wacom.sh")
SCRIPT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent


def get_launcher(user: str, script_dir: pathlib.Path = SCRIPT_DIR) -> str:
    """Get the launcher script with its placeholders replaced.

    :param user: name of the user to run the configuration script as
    :param script_dir: directory of the configuration script
    :return: content of the launcher script
    """
    template = (SCRIPT_DIR / "wacom.sh").read_text()
    return template.replace("USERNAME", user).replace("SCRIPT_DIR", str(script_dir))


def main() -> None:
    """Install the dependencies, the launcher and the udev rules, and run the launcher."""
    require_not_root()
    apt.install(["python3-xlib"])

    print("Installing the launcher.")
    with tempfile.TemporaryDirectory() as temp_dir:
        launcher = pathlib.Path(temp_dir) / LAUNCHER_PATH.name
        launcher.write_text(get_launcher(getpass.getuser()))
        install_file(launcher, LAUNCHER_PATH, mode=0o755)
    udev.install_rules(sorted(SCRIPT_DIR.glob("99-wacom-tablet*.rules")))
    run_interactive([str(LAUNCHER_PATH)])
    print("Launcher installed.")


if __name__ == "__main__":
    main()
