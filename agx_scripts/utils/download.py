"""Utilities for downloading files securely.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

import logging
import pathlib
import typing
import urllib.error
import urllib.parse
import urllib.request

from agx_scripts.utils.files import write_file

logger: logging.Logger = logging.getLogger(__name__)

DOWNLOAD_TIMEOUT = 60
USER_AGENT = "linux-scripts"


class _HTTPSOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Redirect handler that refuses redirects to insecure URLs."""

    @typing.override
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """Refuse the redirect if the new URL does not use HTTPS."""
        if urllib.parse.urlparse(newurl).scheme != "https":
            raise urllib.error.HTTPError(newurl, code, f"Refusing an insecure redirect to {newurl}", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url: str) -> bytes:
    """Download a file over HTTPS.

    :param url: URL of the file
    :return: content of the file
    :raises ValueError: if the URL does not use HTTPS
    """
    if urllib.parse.urlparse(url).scheme != "https":
        raise ValueError(f"Refusing to download over an insecure connection: {url}")
    logger.info("Downloading %s", url)
    # The default SSL context verifies the certificates.
    opener = urllib.request.build_opener(_HTTPSOnlyRedirectHandler)
    # Some servers reject the default Python-urllib user agent.
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with opener.open(request, timeout=DOWNLOAD_TIMEOUT) as response:
        return response.read()


def download_file(url: str, path: pathlib.Path, mode: int = 0o644) -> pathlib.Path:
    """Download a file over HTTPS and save it.

    :param url: URL of the file
    :param path: path to save the file to
    :param mode: file permissions
    :return: path of the saved file
    """
    write_file(path, download(url), mode=mode)
    return path
