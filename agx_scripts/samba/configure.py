#!/usr/bin/env python3
"""Configure this computer as a Samba Active Directory domain member.

Before running this script, add an entry like ``YOUR_LOCAL_IP hostname.fqdn hostname`` to ``/etc/hosts``.
https://wiki.samba.org/index.php/Setting_up_Samba_as_a_Domain_Member#Local_Host_Name_Resolution

The files ``krb5.conf``, ``smb.conf`` and ``user.map`` are copied from the ``samba`` directory of the given repository,
which is presumed to be next to this one. The original files are backed up with the suffix ``.bak``.
This script should be run as root.

Full instructions: https://wiki.samba.org/index.php/Setting_up_Samba_as_a_Domain_Member
"""

import argparse
from collections.abc import Sequence
import pathlib
import re
import shutil
import subprocess as sp
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import apt
from agx_scripts.samba.utils import print_acl_support
from agx_scripts.utils.files import edit_file, install_file
from agx_scripts.utils.misc import line_buffer_stdout, yes_or_no
from agx_scripts.utils.paths import REPO_DIR
from agx_scripts.utils.root import require_root
from agx_scripts.utils.run import run_interactive

#: Names of the config files and where they are installed
CONFIGS: dict[str, pathlib.Path] = {
    "krb5.conf": pathlib.Path("/etc/krb5.conf"),
    "smb.conf": pathlib.Path("/etc/samba/smb.conf"),
    # Mapping of the root user
    "user.map": pathlib.Path("/etc/samba/user.map"),
}
#: Databases that Samba complains about if they don't exist
LDB_PATHS: tuple[pathlib.Path, ...] = (
    pathlib.Path("/var/lib/samba/private/secrets.ldb"),
    pathlib.Path("/var/lib/samba/private/sam.ldb"),
)
LOGIN_PACKAGES: tuple[str, ...] = ("libpam-krb5", "libpam-winbind")
NSSWITCH_CONF: pathlib.Path = pathlib.Path("/etc/nsswitch.conf")
# https://wiki.samba.org/index.php/Distribution-specific_Package_Installation#Ubuntu
PACKAGES: tuple[str, ...] = (
    "acl", "attr", "krb5-config", "krb5-user", "ldb-tools",
    # This is necessary for group policy support.
    "libnss-winbind",
    "samba", "samba-dsdb-modules", "samba-vfs-modules", "winbind",
)


def add_winbind(text: str) -> str:
    """Edit the config of the Name Service Switch to get the users and groups also from Winbind.

    :param text: content of the config
    :return: new content of the config
    """
    return re.sub(r"^((?:passwd|group):(?!.*\bwinbind\b)[^#\n]*?)([ \t]*(?:#.*)?)$", r"\1 winbind\2", text, flags=re.M)


def back_up(path: pathlib.Path) -> None:
    """Back up the original version of a config file, unless it already has been backed up.

    :param path: path of the file
    """
    backup = path.with_name(f"{path.name}.bak")
    if backup.exists():
        print(f"Backup of {path} already exists.")
    elif path.exists():
        print(f"Backing up existing {path}")
        shutil.copy2(path, backup)


def create_databases(paths: Sequence[pathlib.Path] = LDB_PATHS) -> None:
    """Create empty databases to avoid error messages from Samba.

    https://bugzilla.samba.org/show_bug.cgi?id=14657

    :param paths: paths of the databases
    :raises CalledProcessError: if creating a database fails
    """
    for path in paths:
        if not path.exists():
            print(f"{path} does not exist. Creating an empty one to avoid Samba error messages.")
            sp.run(["ldbadd", "-H", str(path)], stdin=sp.DEVNULL, check=True)


def main(argv: Sequence[str] | None = None) -> None:
    """Install and configure Samba.

    :param argv: command-line arguments, or None to use sys.argv
    :raises SystemExit: if not run as root or if the configs are not found
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repo", help="name of the repository that contains the Samba configs in samba/")
    config_dir = REPO_DIR.parent / parser.parse_args(argv).repo / "samba"
    require_root()
    line_buffer_stdout()
    for name in CONFIGS:
        if not (config_dir / name).is_file():
            raise SystemExit(f"The config file was not found: {config_dir / name}")

    print("Are you going to have domain users log in to this machine?")
    login = yes_or_no()
    apt.install([*PACKAGES, *(LOGIN_PACKAGES if login else ())], update=True)

    print("Testing the Samba configuration before applying it. You may see a warning about weak crypto.")
    print("It is because of GnuTLS default settings and out of the scope of Samba itself.")
    # https://bugzilla.samba.org/show_bug.cgi?id=14583
    # https://bugzilla.redhat.com/show_bug.cgi?id=1840754
    # https://bugs.debian.org/cgi-bin/bugreport.cgi?bug=975882
    run_interactive(["testparm", "--suppress-prompt", str(config_dir / "smb.conf")])

    for name, target in CONFIGS.items():
        back_up(target)
        print(f"Configuring {target}")
        install_file(config_dir / name, target)

    back_up(NSSWITCH_CONF)
    print(f"Configuring {NSSWITCH_CONF}")
    edit_file(NSSWITCH_CONF, add_winbind)
    print(f"-----\n{NSSWITCH_CONF.read_text()}-----")

    create_databases()
    print_acl_support()
    run_interactive(["smbd", "--version"])
    print("Join the host to the domain with:")
    print("sudo samba-tool domain join your-domain.example.com MEMBER -U your-admin-username")
    print("Then reboot.")


if __name__ == "__main__":
    main()
