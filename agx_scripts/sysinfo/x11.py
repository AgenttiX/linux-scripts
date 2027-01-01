"""Utilities for X11 displays."""

from collections.abc import Iterable
import logging
import os

from Xlib import display
from Xlib.ext import randr
from Xlib.protocol.rq import DictWrapper

logger: logging.Logger = logging.getLogger(__name__)


def find_mode(mode_id: int, modes: Iterable[DictWrapper]) -> tuple[int, int] | None:
    """Find the resolution of an XRandR mode.

    Adapted from
    https://stackoverflow.com/a/64502961/

    :param mode_id: XRandR mode ID
    :param modes: XRandR mode infos
    :return: width and height of the mode, or None if not found
    """
    for mode in modes:
        if mode_id == mode.id:
            return mode.width, mode.height
    return None


def get_display_info(name: str = ":0") -> dict[str, tuple[int, int]]:
    """Get the names and resolutions of the active monitors.

    Adapted from
    https://stackoverflow.com/a/64502961/

    :param name: X11 display name
    :return: dictionary of monitor names and their resolutions
    """
    d = display.Display(name)
    # screen_count = d.screen_count()
    default_screen = d.get_default_screen()
    monitors: dict[str, tuple[int, int]] = {}
    info = d.screen(default_screen)
    window = info.root

    res = randr.get_screen_resources(window)
    # print(res)
    for output in res.outputs:
        params = d.xrandr_get_output_info(output, res.config_timestamp)
        # print(params)
        if not params.crtc:
            continue
        crtc = d.xrandr_get_crtc_info(params.crtc, res.config_timestamp)
        # Available modes
        # modes = {find_mode(mode, res.modes) for mode in params.modes}
        monitors[params.name] = (crtc.width, crtc.height)

    return monitors


def set_x11_environment_variables() -> None:
    """Configure the X11 session for a script started by an udev rule or Cron."""
    if "DISPLAY" not in os.environ:
        os.environ["DISPLAY"] = ":0"
    if "XAUTHORITY" not in os.environ:
        os.environ["XAUTHORITY"] = f"{os.environ['HOME']}/.Xauthority"
    logger.debug("DISPLAY=%s", os.environ["DISPLAY"])
    logger.debug("XAUTHORITY=%s", os.environ["XAUTHORITY"])
