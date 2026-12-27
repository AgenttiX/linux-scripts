"""Tests for ./agx_scripts/install/apt_sources.py."""

import dataclasses
import pathlib
import tempfile
import unittest
from unittest import mock

from agx_scripts.install import apt_sources
from tests.install.helpers import HEADLESS_VM, KDE_LAPTOP


class AptSourcesTestCase(unittest.TestCase):
    """Tests for the apt source definitions."""

    def test_render(self) -> None:
        """Check that a source is rendered in the deb822 format to the correct path."""
        source = apt_sources.AptSource(
            name="test",
            uris="https://example.com/apt",
            suites="stable",
            components="main",
            signed_by=pathlib.Path("/etc/apt/keyrings/test.gpg"),
            architectures="amd64",
        )
        assert source.render() == (
            "Types: deb\n"
            "URIs: https://example.com/apt\n"
            "Suites: stable\n"
            "Components: main\n"
            "Signed-By: /etc/apt/keyrings/test.gpg\n"
            "Architectures: amd64\n"
        )
        assert source.path == pathlib.Path("/etc/apt/sources.list.d/test.sources")

    def test_setup_sources(self) -> None:
        """Check that the package lists are updated both before and after configuring the repositories."""
        info = dataclasses.replace(HEADLESS_VM, os_release={"VERSION_ID": "26.04"})
        deb = pathlib.Path("/nonexistent/test.deb")
        steps = mock.Mock()
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch.object(apt_sources, "APT_KEYRINGS_DIR", pathlib.Path(temp_dir) / "keyrings"),
            mock.patch.object(apt_sources, "get_sources", return_value=[steps.source]),
            mock.patch.object(apt_sources, "setup_claude_desktop"),
            mock.patch.object(apt_sources, "download_file", return_value=deb),
            mock.patch.object(apt_sources.utils, "run"),
            mock.patch.multiple(apt_sources.apt, install=steps.install, update_lists=steps.update_lists),
        ):
            apt_sources.setup_sources(info, assume_yes=True)
        assert steps.mock_calls == [
            mock.call.install(apt_sources.PREREQUISITES, update=True, assume_yes=True),
            mock.call.source.install(),
            mock.call.install([deb], assume_yes=True),
            mock.call.update_lists(),
        ]

    def test_sources(self) -> None:
        """Check that desktops get a strict superset of the headless sources."""
        headless = {source.name for source in apt_sources.get_sources(HEADLESS_VM)}
        desktop = {source.name for source in apt_sources.get_sources(KDE_LAPTOP)}
        assert "docker" in headless
        assert "signal-xenial" not in headless
        assert headless < desktop
        assert "signal-xenial" in desktop

    def test_sources_secure(self) -> None:
        """Check that all sources have an absolute keyring path and HTTPS key URLs."""
        for source in apt_sources.get_sources(KDE_LAPTOP):
            assert source.signed_by.is_absolute()
            if source.key_url is not None:
                assert source.key_url.startswith("https://"), source.key_url

    def test_ppas(self) -> None:
        """Check that PPAs are added only on desktops."""
        assert apt_sources.get_ppas(HEADLESS_VM) == []
        assert "ppa:linrunner/tlp" in apt_sources.get_ppas(KDE_LAPTOP)
        assert "ppa:touchegg/stable" in apt_sources.get_ppas(KDE_LAPTOP)
