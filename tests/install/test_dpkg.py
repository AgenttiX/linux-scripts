"""Tests for ./agx_scripts/install/dpkg.py."""

import dataclasses
import textwrap
import unittest
from unittest import mock

from agx_scripts.install import dpkg
from tests.install.helpers import HEADLESS_VM


class DpkgTestCase(unittest.TestCase):
    """Tests for the dpkg helpers."""

    def test_installed_packages(self) -> None:
        """Check that only fully installed packages are parsed from a dpkg status file."""
        status = textwrap.dedent("""\
            Package: foo
            Status: install ok installed
            Description: Foo
             Status: install ok installed

            Package: bar
            Status: deinstall ok config-files

            Package: baz
            Architecture: i386
            Status: install ok installed
            """)
        assert dpkg.get_installed_packages(status) == {"foo", "baz"}

    def test_installed_packages_system(self) -> None:
        """Check that the installed packages of the running system include dpkg."""
        if not dpkg.STATUS_PATH.exists():
            self.skipTest("dpkg is not installed")
        assert "dpkg" in dpkg.get_installed_packages()

    def test_enable_i386(self) -> None:
        """Check that the i386 architecture is added only on amd64 when it is missing."""
        with (
            mock.patch.object(dpkg, "get_foreign_architectures", return_value=[]),
            mock.patch.object(dpkg, "add_architecture") as add_architecture,
        ):
            dpkg.enable_i386(dataclasses.replace(HEADLESS_VM, arch="arm64"))
            add_architecture.assert_not_called()
            dpkg.enable_i386(HEADLESS_VM)
            add_architecture.assert_called_once_with("i386")
        with (
            mock.patch.object(dpkg, "get_foreign_architectures", return_value=["i386"]),
            mock.patch.object(dpkg, "add_architecture") as add_architecture,
        ):
            dpkg.enable_i386(HEADLESS_VM)
            add_architecture.assert_not_called()
