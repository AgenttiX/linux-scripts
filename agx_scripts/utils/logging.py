"""Utilities for configuring logging.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

import logging
import pathlib
import time

from agx_scripts.utils.paths import LOG_DIR


def setup_console_logging() -> None:
    """Configure logging to the console, showing only the messages."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")


def setup_logging(name: str) -> pathlib.Path:
    """Configure logging to a timestamped file in the log directory.

    :param name: prefix of the log file name
    :return: path of the log file
    """
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"{name}_{time.strftime('%Y-%m-%d_%H-%M-%S')}.txt"
    logging.basicConfig(
        handlers=[logging.FileHandler(path)],
        level=logging.DEBUG,
        format="%(asctime)s %(levelname)-8s %(message)s",
    )
    return path
