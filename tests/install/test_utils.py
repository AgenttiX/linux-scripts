"""Tests for ./install/utils.py."""

import http.client
import io
import pathlib
import tempfile
import unittest
import urllib.error
import urllib.request

import pytest

from install import utils as install_utils
from tests.install.helpers import HEADLESS_VM, KDE_LAPTOP


class InstallUtilsTestCase(unittest.TestCase):
    """Tests for the shared install utilities."""

    def test_detect_chassis(self) -> None:
        """Check the chassis detection from machine-info and DMI data."""
        assert install_utils.detect_chassis("", "10\n", is_physical=True) == "laptop"
        assert install_utils.detect_chassis("", "3\n", is_physical=True) == "desktop"
        assert install_utils.detect_chassis("", "", is_physical=True) == ""
        assert install_utils.detect_chassis("", "10\n", is_physical=False) == "vm"
        assert install_utils.detect_chassis('CHASSIS="server"\n', "10\n", is_physical=True) == "server"

    def test_parse_os_release(self) -> None:
        """Check that os-release is parsed with comments, quotes and blank lines."""
        text = '# Comment\nNAME="Ubuntu"\nVERSION_ID="26.04"\nVERSION_CODENAME=resolute\nID_LIKE=\'debian\'\n\n'
        assert install_utils.parse_os_release(text) == {
            "NAME": "Ubuntu", "VERSION_ID": "26.04", "VERSION_CODENAME": "resolute", "ID_LIKE": "debian",
        }

    def test_download_requires_https(self) -> None:
        """Check that downloads over plain HTTP are refused."""
        with pytest.raises(ValueError, match="insecure connection"):
            install_utils.download("http://example.com/key.gpg")

    def test_insecure_redirect(self) -> None:
        """Check that redirects to HTTP are refused and redirects to HTTPS are followed."""
        handler = install_utils._HTTPSOnlyRedirectHandler()
        request = urllib.request.Request("https://example.com/key.gpg")
        headers = http.client.HTTPMessage()
        with pytest.raises(urllib.error.HTTPError):
            handler.redirect_request(request, io.BytesIO(), 302, "Found", headers, "http://example.com/key.gpg")
        redirected = handler.redirect_request(request, io.BytesIO(), 302, "Found", headers, "https://example.org/key.gpg")
        assert redirected is not None
        assert redirected.full_url == "https://example.org/key.gpg"

    def test_write_file(self) -> None:
        """Check that files are written atomically with the given mode and without leftovers."""
        with tempfile.TemporaryDirectory() as temp_dir:
            path = pathlib.Path(temp_dir) / "sub" / "file"
            install_utils.write_file(path, "test", mode=0o600)
            assert path.read_text() == "test"
            assert path.stat().st_mode & 511 == 384
            install_utils.write_file(path, b"new")
            assert path.read_bytes() == b"new"
            assert list(path.parent.iterdir()) == [path]

    def test_system_info_desktop(self) -> None:
        """Check the desktop and laptop properties of the system info."""
        assert not HEADLESS_VM.is_desktop
        assert not HEADLESS_VM.is_laptop
        assert KDE_LAPTOP.is_desktop
        assert KDE_LAPTOP.is_laptop

    def test_system_info_detect(self) -> None:
        """Check that the system info of the running system can be detected."""
        info = install_utils.SystemInfo.detect(desktop_env="")
        assert not info.is_desktop
        assert info.arch
