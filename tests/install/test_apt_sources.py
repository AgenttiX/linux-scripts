"""Tests for ./install/apt_sources.py."""

import pathlib
import unittest

from install import apt_sources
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
