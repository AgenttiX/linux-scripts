#!/usr/bin/env python3
"""Download or update the Lynis and LinPEAS security scanners, run them and save their output.

This is run as a part of ``report.py``, but it can also be run separately.
Should be run as a normal user. Uses sudo for Lynis.

Usage: ``./testing/security.py [output_directory]``, or ``python3 -m testing.security [output_directory]``
in the repository directory.
"""

import argparse
import io
import logging
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from git import pull
from utils.download import download_file
from utils.misc_utils import alert_if_root, print_info, run_interactive, run_tee

logger: logging.Logger = logging.getLogger(__name__)

SCRIPT_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent
LINPEAS_PATH: pathlib.Path = SCRIPT_DIR / "linpeas.sh"
LINPEAS_URL: str = "https://github.com/peass-ng/PEASS-ng/releases/latest/download/linpeas.sh"
#: Lynis is cloned next to this repository.
LYNIS_DIR: pathlib.Path = SCRIPT_DIR.parent.parent / "lynis"
LYNIS_URL: str = "https://github.com/CISOfy/lynis"
REPORT_DIR: pathlib.Path = SCRIPT_DIR / "report"


def install_linpeas() -> None:
    """Download the latest version of LinPEAS."""
    print_info("Downloading LinPEAS.")
    try:
        download_file(LINPEAS_URL, LINPEAS_PATH, mode=0o755)
    except OSError as e:
        print_info(f"Downloading LinPEAS failed: {e}")


def install_lynis() -> None:
    """Clone or update Lynis."""
    if LYNIS_DIR.is_dir():
        print_info("Lynis was found. Updating.")
        pull.print_result(pull.pull(LYNIS_DIR), color=False)
        return
    print_info("Lynis was not found. Downloading.")
    if run_interactive(["git", "clone", LYNIS_URL, str(LYNIS_DIR)], check=False):
        print_info("Downloading Lynis failed.")


def install_scanners() -> None:
    """Download or update the security scanners."""
    install_linpeas()
    install_lynis()


def run_scanners(directory: pathlib.Path) -> None:
    """Run the security scanners that are available.

    :param directory: output directory
    """
    print_info("Running security scanners.")
    # This can take quite a while and should therefore be the last command to be run with sudo.
    lynis = LYNIS_DIR / "lynis"
    if lynis.is_file():
        print_info("Starting Lynis as root. If you see a warning about file permissions, press enter to continue.")
        # Lynis searches for its include files in the working directory.
        run_tee([str(lynis), "audit", "system"], directory / "lynis.txt", cwd=LYNIS_DIR, sudo=True)
    else:
        print_info("Lynis is not available. Skipping.")

    if LINPEAS_PATH.is_file():
        print_info("Starting LinPEAS security scanner.")
        run_tee([str(LINPEAS_PATH)], directory / "linpeas.txt")
    else:
        print_info("LinPEAS is not available. Skipping.")


def main(argv: list[str] | None = None) -> None:
    """Install and run the security scanners.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "output", nargs="?", type=pathlib.Path, default=REPORT_DIR,
        help="directory for lynis.txt and linpeas.txt (default: %(default)s). Its other contents are kept.")
    args = parser.parse_args(argv)
    alert_if_root(fail=True)
    if isinstance(sys.stdout, io.TextIOWrapper):
        # Keep the messages in order with the output of the commands when the output is piped.
        sys.stdout.reconfigure(line_buffering=True)
    # Lynis is run in a different working directory.
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    install_scanners()
    run_scanners(directory)
    print_info(f"The results are in {directory}")


if __name__ == "__main__":
    main()
