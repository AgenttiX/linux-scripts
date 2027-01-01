"""Shared utilities for the Samba scripts.

Only the Python standard library is used, as this is run with the system Python as root.
"""

from agx_scripts.utils.run import run_cmd, run_interactive


def print_acl_support() -> None:
    """Print whether Samba has been built with support for extended ACLs."""
    lines = [line.strip() for line in (run_cmd(["smbd", "-b"]) or "").splitlines() if "HAVE_LIBACL" in line]
    print("Presence of extended ACL support:")
    print("\n".join(lines) or "Not found")


def update_group_policies() -> None:
    """Apply the group policies of the computer and print them. Errors are shown but ignored."""
    print("Updating group policies.")
    run_interactive(["samba-gpupdate", "--machine-pass"], check=False)
    # With this argument, the policies are only printed and not applied.
    run_interactive(["samba-gpupdate", "--machine-pass", "--rsop"], check=False)
