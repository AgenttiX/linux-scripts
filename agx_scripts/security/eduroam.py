#!/usr/bin/env python3
"""Print the CA certificate that geteduroam has installed for the eduroam network."""

import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.run import run

CERTIFICATE: pathlib.Path = pathlib.Path.home() / ".local" / "share" / "geteduroam" / "ca-cert.pem"


def main(path: pathlib.Path = CERTIFICATE) -> None:
    """Print the certificate.

    :param path: path to the certificate
    :raises SystemExit: if the certificate does not exist
    """
    if not path.is_file():
        raise SystemExit(f"The certificate was not found: {path}")
    run(["openssl", "x509", "-noout", "-text", "-in", str(path)])


if __name__ == "__main__":
    main()
