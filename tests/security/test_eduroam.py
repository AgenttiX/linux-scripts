"""Tests for ./agx_scripts/security/eduroam.py."""

import pathlib
import tempfile
import unittest
from unittest import mock

import pytest

from agx_scripts.security import eduroam


class EduroamTestCase(unittest.TestCase):
    """Tests for printing the CA certificate."""

    def test_main(self) -> None:
        """The certificate is given to OpenSSL only if it exists."""
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(eduroam, "run") as run:
            path = pathlib.Path(temp_dir) / "ca-cert.pem"
            with pytest.raises(SystemExit):
                eduroam.main(path)
            run.assert_not_called()
            path.touch()
            eduroam.main(path)
            assert run.call_args.args[0][-1] == str(path)
