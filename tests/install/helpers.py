"""Shared test data for the tests of ./install."""

import dataclasses

from agx_scripts.install import utils as install_utils

HEADLESS_VM: install_utils.SystemInfo = install_utils.SystemInfo(
    arch="amd64",
    chassis="vm",
    desktop_env="",
    has_intel_cpu=False,
    has_nvidia_gpu=False,
    is_physical=False,
    os_release={"NAME": "Ubuntu", "VERSION_CODENAME": "resolute", "VERSION_ID": "26.04"},
)
KDE_LAPTOP: install_utils.SystemInfo = dataclasses.replace(
    HEADLESS_VM, chassis="laptop", desktop_env="KDE", has_intel_cpu=True, is_physical=True,
)
