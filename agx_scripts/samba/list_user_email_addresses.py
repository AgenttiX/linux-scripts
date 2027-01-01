#!/usr/bin/env python3
"""Get the email addresses of the users who have logged in with SSH during the given number of days.

The addresses are searched from the LDAP directory. Reading the SSH logs requires sudo access.
"""

import argparse
from collections.abc import Iterable, Sequence
import datetime
import pathlib
import re
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.run import run, run_cmd, tool_exists

DEFAULT_DAYS = 30


def escape_filter(text: str) -> str:
    """Escape a value for an LDAP search filter.

    https://datatracker.ietf.org/doc/html/rfc4515#section-3

    :param text: value
    :return: escaped value
    """
    return re.sub(r"[\\*()\0]", lambda match: f"\\{ord(match[0]):02x}", text)


def get_emails(username: str) -> set[str]:
    """Get the email addresses of a user from the LDAP directory.

    :param username: username
    :return: email addresses
    """
    output = run_cmd(["ldapsearch", "-LLL", "-o", "ldif-wrap=no", f"(cn={escape_filter(username)})", "mail"])
    if output is None:
        print(f"Searching for the user {username} failed.", file=sys.stderr)
        return set()
    return set(re.findall(r"^mail: (\S+)", output, re.MULTILINE))


def parse_users(lines: Iterable[str]) -> list[str]:
    """Find the users who have logged in from the logs of the SSH server.

    :param lines: log messages
    :return: usernames in alphabetical order
    """
    matches = (re.match(r"Accepted \S+ for (\S+) from ", line) for line in lines)
    return sorted({match[1] for match in matches if match})


def main(argv: Sequence[str] | None = None) -> int:
    """Print the email addresses.

    :param argv: command-line arguments, or None to use sys.argv
    :return: exit code
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "days", nargs="?", type=int, default=DEFAULT_DAYS,
        help="how many days back to look for user logins (default: %(default)s)")
    days = parser.parse_args(argv).days
    if not tool_exists("ldapsearch"):
        print('Please install the package "ldap-utils".')
        return 1

    date = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    print(f"Looking for users who have logged in with SSH since {date}. This requires sudo access.", flush=True)
    _, lines = run(
        ["journalctl", "--unit", "ssh.service", "--since", date, "--output", "cat", "--no-pager"],
        get_output=True, print_output=False, sudo=True)

    print("Searching the LDAP directory for email addresses of the users.")
    emails: set[str] = set()
    for user in parse_users(lines):
        emails |= get_emails(user)
    print(f"Email addresses of users who logged in since {date}:")
    print("\n".join(sorted(emails)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
