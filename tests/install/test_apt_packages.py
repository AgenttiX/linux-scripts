"""Tests for ./install/apt_packages.py."""

import dataclasses
import unittest

from install import apt_packages
from tests.install.helpers import HEADLESS_VM, KDE_LAPTOP


class AptPackagesTestCase(unittest.TestCase):
    """Tests for selecting the apt packages to install."""

    def test_headless_vm(self) -> None:
        """Check that a headless VM gets base packages without desktop, laptop or debug packages."""
        packages = apt_packages.get_packages(HEADLESS_VM, installed={"kwin-wayland"})
        assert "git" in packages
        assert "vlc" not in packages
        assert "tlp" not in packages
        assert "lm-sensors" not in packages
        assert "intel-microcode" not in packages
        assert not any(package.endswith("-dbgsym") for package in packages)

    def test_kde_laptop(self) -> None:
        """Check that a KDE laptop gets its packages, only installed debug symbols and no duplicates."""
        packages = apt_packages.get_packages(KDE_LAPTOP, installed={"kwin-wayland"})
        for package in ("vlc", "kde-config-flatpak", "tlp", "touchegg", "obs-studio", "intel-microcode"):
            assert package in packages
        assert "kwin-wayland-dbgsym" in packages
        assert "kscreen-dbgsym" not in packages
        assert "boinc-client-nvidia-cuda" not in packages
        assert len(packages) == len(set(packages)), "Duplicate packages"

    def test_nvidia(self) -> None:
        """Check that an Nvidia GPU adds the CUDA BOINC client."""
        info = dataclasses.replace(HEADLESS_VM, has_nvidia_gpu=True)
        assert "boinc-client-nvidia-cuda" in apt_packages.get_packages(info, installed=set())

    def test_external_debs(self) -> None:
        """Check that external .deb packages are desktop-only, amd64-only and use HTTPS."""
        assert apt_packages.get_external_debs(HEADLESS_VM, installed=set()) == []
        debs = apt_packages.get_external_debs(KDE_LAPTOP, installed={"zoom"})
        assert [package for package, _ in debs] == ["google-chrome-stable"]
        assert all(url.startswith("https://") for _, url in debs)
        arm = dataclasses.replace(KDE_LAPTOP, arch="arm64")
        assert apt_packages.get_external_debs(arm, installed=set()) == []
