"""Paths to the directories of this repository."""

import pathlib

REPO_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent.parent
LOG_DIR: pathlib.Path = REPO_DIR / "logs"
#: Reports of the computer, which contain e.g. serial numbers and should not be published
REPORTS_DIR: pathlib.Path = REPO_DIR / "reports"
#: Results of testing hard disk drives
HDD_REPORT_DIR: pathlib.Path = REPORTS_DIR / "hdd"
#: Results of the reporting and performance testing scripts, which remove its old contents
REPORT_DIR: pathlib.Path = REPORTS_DIR / "report"
