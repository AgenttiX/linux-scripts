"""Tests for ./agx_scripts/samba/configure_pki.py."""

import argparse
import hashlib
import pathlib
import ssl
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.samba import configure_pki


class ConfigurePKITestCase(unittest.TestCase):
    """Tests for configuring the AD CS client. No commands are run."""

    def setUp(self) -> None:
        """Mock running the commands."""
        self.print: mock.MagicMock = self.enterContext(mock.patch("builtins.print"))
        self.run: mock.MagicMock = self.enterContext(mock.patch.object(configure_pki, "run_interactive"))

    def test_add_cepces_ca(self) -> None:
        """An old CA is removed before adding the new one."""
        helper = "/usr/libexec/certmonger/cepces-submit"
        add = ["getcert", "add-ca", "-c", "cepces", "-e", f"{helper} --server=ca.example.com --auth=Kerberos"]
        remove = ["getcert", "remove-ca", "-c", "cepces"]
        show = ["getcert", "list-cas"]
        for output, expected in (("CA 'cepces':\n", [remove, add, show]), ("CA 'local':\n", [add, show])):
            self.run.reset_mock()
            with (
                self.subTest(output=output),
                mock.patch("shutil.which", return_value=helper),
                mock.patch.object(configure_pki, "run_cmd", return_value=output),
            ):
                configure_pki.add_cepces_ca("ca.example.com")
                assert [call.args[0] for call in self.run.call_args_list] == expected
        with mock.patch("shutil.which", return_value=None), pytest.raises(SystemExit):
            configure_pki.add_cepces_ca("ca.example.com")

    def test_hostname(self) -> None:
        """Values that could add arguments or commands are refused."""
        assert configure_pki.hostname("ca-1.example.com") == "ca-1.example.com"
        for text in ("", "ca --auth=Anonymous", "ca;id", "--server", "ca$x", ".example.com"):
            with self.subTest(text=text), pytest.raises(argparse.ArgumentTypeError):
                configure_pki.hostname(text)

    def test_install_ca_cert(self) -> None:
        """The certificate is installed only if the user accepts its fingerprint."""
        # The content of the certificate is not parsed.
        cert = ssl.DER_cert_to_PEM_cert(b"certificate")
        fingerprint = hashlib.sha256(b"certificate").digest().hex(":").upper()
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(configure_pki, "yes_or_no") as yes_or_no:
            path = pathlib.Path(temp_dir) / "example.pem"
            target = pathlib.Path(temp_dir) / "certs"
            path.write_text(cert)
            yes_or_no.return_value = False
            with pytest.raises(SystemExit, match="not installed"):
                configure_pki.install_ca_cert(path, target)
            assert not target.exists()
            self.print.assert_any_call(fingerprint)
            yes_or_no.return_value = True
            configure_pki.install_ca_cert(path, target)
            assert (target / "example.crt").read_text() == cert
            self.run.assert_called_once_with(["update-ca-certificates"])
            path.write_text("not a certificate")
            with pytest.raises(SystemExit, match="PEM"):
                configure_pki.install_ca_cert(path, target)
