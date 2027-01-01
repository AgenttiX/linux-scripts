#!/usr/bin/env python3

"""Configure the SSH client with the configs of this directory and a private config.

Links ``~/.ssh`` to the ``ssh`` directory of the given private repository, which is presumed to be next to this one,
and links the shared configs of this directory there. Existing files and directories are moved to backups next to them.
If you have sudo access, some optional packages and Guardian Agent are also installed.

Run this again if the shared configs have been moved, or if OpenSSH has been upgraded to version 10 or newer.

Usage: ``./agx_scripts/ssh/configure_ssh.py <name of the private repository>``,
e.g. ``./agx_scripts/ssh/configure_ssh.py private-scripts``.
"""

import argparse
from collections.abc import Sequence
import hashlib
import io
import pathlib
import platform
import re
import subprocess as sp
import sys
import tarfile
import tempfile

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import apt
from agx_scripts.utils.download import download
from agx_scripts.utils.files import install_file
from agx_scripts.utils.links import link_path
from agx_scripts.utils.misc import command_exists
from agx_scripts.utils.paths import REPO_DIR
from agx_scripts.utils.root import require_not_root
from agx_scripts.utils.run import run_cmd, run_interactive

BIN_DIR: pathlib.Path = pathlib.Path("/usr/local/bin")
# This is the latest release. The project has not been updated since 2017.
GUARDIAN_AGENT_URL: str = \
    "https://github.com/StanfordSNR/guardian-agent/releases/download/v0.7.2-beta/sga_linux_amd64.tar.gz"
#: SHA-256 checksums of the files in the release, as it is not signed and the files are installed as root
GUARDIAN_AGENT_FILES: dict[str, str] = {
    "sga-env.sh": "180536dfe02a8792690684e640964a82bd6fbb5bff27fb909654a04bb6c15ac4",
    "sga-guard": "defa3353def3937769c21e1ed722a5ace48a116996399315848e3d87b992933e",
    "sga-guard-bin": "a7b7f21c29c53fb272676d3b1efb1febf1542d002cf918097569611a5ac1eb43",
    "sga-ssh": "d539483fe7fff89d6da2ea49c805bbcd58372134965633d5f0e6a8becedfdaf6",
    "sga-stub": "d935ade7b65e7431cc3b2df28ba819e1ad45236f5190d7118af4da25959fe3b8",
}
#: Configs that older versions of OpenSSH refuse
OPENSSH10_CONFIGS: tuple[str, ...] = ("openssh10.conf", "openssh10-crypto.conf")
OPENSSH10_VERSION = 10
PACKAGES: tuple[str, ...] = ("autossh", "curl", "mosh", "openssh-client", "ssh-askpass", "tar")
SCRIPT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent


def disable_gcr_agent() -> None:
    """Disable the gcr SSH agent, as it does not support FIDO2 keys with ``-O verify-required``.

    This issue would lead to errors such as::

        sign_and_send_pubkey: signing failed for ED25519-SK "/home/USER/.ssh/id_ed25519_sk" from agent:
        agent refused operation
        USER@HOST: Permission denied (publickey).

    https://wiki.archlinux.org/title/SSH_keys#agent_refused_operation
    https://bugzilla.mindrot.org/show_bug.cgi?id=3572
    """
    units = ["gcr-ssh-agent.service", "gcr-ssh-agent.socket"]
    if run_cmd(["systemctl", "--user", "list-unit-files", units[0]]) is None:
        return
    print("Disabling the gcr SSH agent, as it does not support all FIDO2 keys.")
    run_interactive(["systemctl", "--user", "disable", "--now", *units])
    run_interactive(["systemctl", "--user", "mask", *units])


def extract_guardian_agent(archive: bytes) -> dict[str, bytes]:
    """Extract the files of Guardian Agent and verify their checksums.

    :param archive: content of the .tar.gz archive
    :return: names and contents of the files
    :raises SystemExit: if a file is missing or its checksum does not match
    """
    files: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar:
            name = pathlib.PurePosixPath(member.name).name
            file = tar.extractfile(member) if name in GUARDIAN_AGENT_FILES else None
            if file is not None:
                files[name] = file.read()
    for name, checksum in GUARDIAN_AGENT_FILES.items():
        if name not in files or hashlib.sha256(files[name]).hexdigest() != checksum:
            raise SystemExit(f"The file {name} of Guardian Agent is missing or its checksum does not match.")
    return files


def has_sudo() -> bool:
    """Check whether the user has sudo access. This may ask for the password.

    :return: whether the user can use sudo
    """
    return command_exists("sudo") and sp.run(
        ["sudo", "-l"], stdout=sp.DEVNULL, stderr=sp.DEVNULL, check=False).returncode == 0


def install_guardian_agent() -> None:
    """Install SSH Guardian Agent, if it is available for the CPU architecture."""
    arch = platform.machine()
    if arch != "x86_64":
        print(f"Non-x86_64 CPU architecture ({arch}) detected. Skipping Guardian Agent installation.")
        return
    print("x86_64 CPU architecture detected. Installing Guardian Agent.")
    files = extract_guardian_agent(download(GUARDIAN_AGENT_URL))
    with tempfile.TemporaryDirectory() as temp_dir:
        for name, content in files.items():
            path = pathlib.Path(temp_dir) / name
            path.write_bytes(content)
            install_file(path, BIN_DIR / name, mode=0o755)


def link_configs(config_dir: pathlib.Path, ssh_dir: pathlib.Path, version: int | None) -> None:
    """Link the SSH directory to the private configs, and the shared configs there.

    :param config_dir: directory of the private configs
    :param ssh_dir: path of the SSH directory, usually ``~/.ssh``
    :param version: major version of OpenSSH, or None if not known
    """
    link_path(ssh_dir, config_dir)
    link_path(ssh_dir / "config.d", SCRIPT_DIR / "config.d")
    for name in OPENSSH10_CONFIGS:
        link = ssh_dir / name
        if version is not None and version >= OPENSSH10_VERSION:
            link_path(link, SCRIPT_DIR / name)
        elif link.is_symlink():
            print(f"Removing {link}, since it requires OpenSSH 10.0 or newer.")
            link.unlink()
    (ssh_dir / "controlmasters").mkdir(mode=0o700, exist_ok=True)


def openssh_version() -> int | None:
    """Get the major version of the OpenSSH client.

    :return: major version, or None if it could not be found
    """
    if not command_exists("ssh"):
        return None
    # The version is printed to stderr.
    output = sp.run(["ssh", "-V"], capture_output=True, text=True, check=False).stderr
    match = re.match(r"OpenSSH_(\d+)", output)
    return int(match[1]) if match else None


def set_permissions(config_dir: pathlib.Path) -> None:
    """Allow only the current user to access the private configs.

    :param config_dir: directory of the private configs
    """
    config_dir.chmod(0o700)
    for name in ("authorized_keys", "config"):
        path = config_dir / name
        if path.is_file():
            path.chmod(0o600)


def main(argv: Sequence[str] | None = None) -> None:
    """Configure the SSH client.

    :param argv: command-line arguments, or None to use sys.argv
    :raises SystemExit: if the private configs are not found
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repo", help="name of the repository that contains the private SSH configs in ssh/")
    args = parser.parse_args(argv)
    require_not_root()
    config_dir = REPO_DIR.parent / args.repo / "ssh"
    if not config_dir.is_dir():
        raise SystemExit(f"Config directory was not found: {config_dir}")

    print("Configuring SSH. Testing whether you have sudo access.", flush=True)
    if has_sudo():
        print("You seem to have sudo access. Installing optional packages.")
        apt.install(PACKAGES, update=True)
        install_guardian_agent()
    else:
        print("You don't seem to have sudo access. Skipping installation of optional packages.")

    set_permissions(config_dir)
    link_configs(config_dir, pathlib.Path.home() / ".ssh", openssh_version())

    # To configure SSH_ASKPASS for systemd services such as ssh-agent,
    # link 10-ssh-askpass.conf to ~/.config/environment.d/10-ssh-askpass.conf.

    disable_gcr_agent()

    # If Mosh has issues with locales, comment out "SendEnv LANG LC_*" in /etc/ssh/ssh_config.
    # https://github.com/mobile-shell/mosh/issues/102#issuecomment-5111502

    print("SSH configured.")


if __name__ == "__main__":
    main()
