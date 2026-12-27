"""Tests for ./agx_scripts/utils/download.py."""

import http.client
import io
import unittest
import urllib.error
import urllib.request

import pytest

from agx_scripts.utils import download


class DownloadTestCase(unittest.TestCase):
    """Tests for downloading files."""

    def test_download_requires_https(self) -> None:
        """Check that downloads over plain HTTP are refused."""
        with pytest.raises(ValueError, match="insecure connection"):
            download.download("http://example.com/key.gpg")

    def test_insecure_redirect(self) -> None:
        """Check that redirects to HTTP are refused and redirects to HTTPS are followed."""
        handler = download._HTTPSOnlyRedirectHandler()
        request = urllib.request.Request("https://example.com/key.gpg")
        headers = http.client.HTTPMessage()
        with pytest.raises(urllib.error.HTTPError):
            handler.redirect_request(request, io.BytesIO(), 302, "Found", headers, "http://example.com/key.gpg")
        redirected = handler.redirect_request(request, io.BytesIO(), 302, "Found", headers, "https://example.org/key.gpg")
        assert redirected is not None
        assert redirected.full_url == "https://example.org/key.gpg"
