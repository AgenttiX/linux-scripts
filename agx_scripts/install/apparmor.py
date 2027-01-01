#!/usr/bin/env python3
"""Configure AppArmor profiles."""

from inspect import cleandoc
import logging
import os
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import utils
from agx_scripts.utils.files import write_file
from agx_scripts.utils.logging import setup_console_logging
from agx_scripts.utils.root import require_root

logger: logging.Logger = logging.getLogger(__name__)

APPARMOR_D_PATH: pathlib.Path = pathlib.Path("/etc/apparmor.d")
#: Apps that need to create user namespaces: profile name -> executable path (may contain AppArmor globs)
APPARMOR_USERNS_APPS: dict[str, str] = {
    "antigravity": "/snap/antigravity/*/opt/antigravity/antigravity",
    "bwrap": "/usr/bin/bwrap",
}
APPARMOR_USERNS_SYSCTL: pathlib.Path = pathlib.Path("/proc/sys/kernel/apparmor_restrict_unprivileged_userns")


def apparmor_userns_profile(name: str, path: str | os.PathLike[str]) -> str:
    """Create an AppArmor profile that allows an app to create user namespaces.

    :param name: name of the profile
    :param path: path of the executable
    :return: content of the profile
    """
    return cleandoc(f"""abi <abi/4.0>,
    include <tunables/global>

    profile {name} {path} flags=(unconfined) {{
      userns,
      include if exists <local/{name}>
    }}
    """) + "\n"


def fix_unprivileged_userns() -> None:
    """Allow the creation of user namespaces for the apps that require it.

    https://antigravity.google/docs/sandbox/
    https://code.claude.com/docs/en/sandboxing#ubuntu-24-04-and-later-allow-bubblewrap-to-create-user-namespaces
    """
    if not APPARMOR_USERNS_SYSCTL.exists() or APPARMOR_USERNS_SYSCTL.read_text().strip() == "0":
        return
    changed = False
    for name, app_path in APPARMOR_USERNS_APPS.items():
        profile = apparmor_userns_profile(name, app_path)
        profile_path = APPARMOR_D_PATH / name
        if profile_path.is_file() and profile_path.read_text() == profile:
            continue
        logger.info("Allowing %s to create user namespaces.", name)
        write_file(profile_path, profile)
        changed = True
    if changed:
        utils.run(["systemctl", "reload", "apparmor"])


def main() -> None:
    """Configure the AppArmor profiles."""
    setup_console_logging()
    require_root()
    fix_unprivileged_userns()


if __name__ == "__main__":
    main()
