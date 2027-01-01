"""Tests for ./agx_scripts/samba/list_user_email_addresses.py."""

import contextlib
import io
import unittest
from unittest import mock

from agx_scripts.samba import list_user_email_addresses as script

LOG: list[str] = [
    "Accepted publickey for zoe from 192.0.2.1 port 50000 ssh2: ED25519 SHA256:abc",
    "Accepted password for adam from 192.0.2.2 port 50001 ssh2",
    "Accepted publickey for zoe from 192.0.2.1 port 50002 ssh2: ED25519 SHA256:abc",
    "Failed password for mallory from 192.0.2.3 port 50003 ssh2",
    "Invalid user Accepted from 192.0.2.3 port 50004",
]


class ListUserEmailAddressesTestCase(unittest.TestCase):
    """Tests for listing the email addresses. No commands are run."""

    def test_escape_filter(self) -> None:
        """The special characters of LDAP filters are escaped."""
        assert script.escape_filter("a.b-c") == "a.b-c"
        assert script.escape_filter("*)(cn=\\") == r"\2a\29\28cn=\5c"

    def test_main(self) -> None:
        """The addresses are printed once, and a failed search does not prevent the others."""

        def run_cmd(command: list[str]) -> str | None:
            return None if "(cn=adam)" in command else "dn: CN=zoe\nmail: z@example.com\nmail: a@example.com\n\n"

        with (
            mock.patch.object(script, "tool_exists", return_value=True),
            mock.patch.object(script, "run", return_value=(0, LOG)),
            mock.patch.object(script, "run_cmd", run_cmd),
            contextlib.redirect_stdout(io.StringIO()) as stdout,
            contextlib.redirect_stderr(io.StringIO()) as stderr,
        ):
            assert script.main(["7"]) == 0
        assert stdout.getvalue().endswith(":\na@example.com\nz@example.com\n")
        assert "adam" in stderr.getvalue()

    def test_parse_users(self) -> None:
        """Only the successful logins are included."""
        assert script.parse_users(LOG) == ["adam", "zoe"]
