#!/usr/bin/env python3
"""Reboot the computer if it's required by the installed updates.

This is copied to ``/usr/local/bin/`` by ``configure_updates.py`` and run by Cron as root,
and therefore this cannot import other modules of this repository.
"""

import datetime
import pathlib
import subprocess

RUN_DIR: pathlib.Path = pathlib.Path("/var/run")


def main(run_dir: pathlib.Path = RUN_DIR) -> None:
    """Reboot if necessary.

    :param run_dir: directory of the files that tell whether a reboot is required
    """
    if not (run_dir / "reboot-required").exists():
        return
    packages_path = run_dir / "reboot-required.pkgs"
    packages = ", ".join(packages_path.read_text().split()) if packages_path.exists() else "unknown packages"
    timestamp = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    # The output has to be written to the log file before rebooting.
    print(f"{timestamp} Rebooting, as system restart is required by: {packages}", flush=True)
    subprocess.run(["systemctl", "reboot"], check=True)


if __name__ == "__main__":
    main()
