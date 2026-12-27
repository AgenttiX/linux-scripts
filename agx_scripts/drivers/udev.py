"""Utilities for installing and checking udev rules.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

from collections.abc import Iterable
import pathlib

from agx_scripts.utils.files import install_file
from agx_scripts.utils.run import run_interactive

RULES_DIR: pathlib.Path = pathlib.Path("/etc/udev/rules.d")


def install_rules(paths: Iterable[pathlib.Path], rules_dir: pathlib.Path = RULES_DIR) -> None:
    """Install udev rules and reload the rules, using sudo if not already root.

    :param paths: rule files to install
    :param rules_dir: directory to install the rules to
    :raises CalledProcessError: if installing or reloading the rules fails
    """
    print("Installing udev rules.", flush=True)
    for path in paths:
        install_file(path, rules_dir / path.name)
    reload_rules()


def print_status(rules_dir: pathlib.Path = RULES_DIR) -> None:
    """Print the names of the installed rule files and verify all the udev rules of the system.

    :param rules_dir: directory of the installed rules
    """
    print(f'Currently set up udev rules at "{rules_dir}":', flush=True)
    for path in sorted(rules_dir.iterdir()):
        print(path.name)
    print("Status of udev rules:", flush=True)
    # This fails also if there are issues in the rules of other software.
    run_interactive(["udevadm", "verify"], check=False)


def reload_rules() -> None:
    """Reload the udev rules, using sudo if not already root.

    :raises CalledProcessError: if reloading the rules fails
    """
    print("Reloading udev rules.", flush=True)
    run_interactive(["udevadm", "control", "--reload-rules"], sudo=True)
