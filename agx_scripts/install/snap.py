"""Install Snap packages."""

import logging

from agx_scripts.install import utils
from agx_scripts.utils.misc import command_exists

logger: logging.Logger = logging.getLogger(__name__)

#: (name, --classic)
SNAP_PACKAGES: tuple[tuple[str, bool], ...] = (
    ("antigravity", True),
    # ("lua-language-server", True),
    ("pycharm-professional", True),
    # Telegram snap does not work on Kubuntu 25.04
    # https://github.com/telegramdesktop/tdesktop/issues/29437#issuecomment-3131627645
    # ("telegram-desktop", False),
)


def install_snaps(info: utils.SystemInfo) -> None:
    """Install the Snap packages.

    :param info: system information
    """
    if not info.is_desktop:
        return
    if not command_exists("snap"):
        logger.warning("Snap was not found. Skipping the installation of Snap packages.")
        return
    logger.info("Installing Snap packages.")
    for package, classic in SNAP_PACKAGES:
        utils.run(["snap", "install", package, *(["--classic"] if classic else [])])
