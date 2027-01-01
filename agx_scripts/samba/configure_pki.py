#!/usr/bin/env python3
"""Configure this domain member as a client of Active Directory Certificate Services (AD CS).

https://wiki.samba.org/index.php/Certificate_Auto_Enrollment

Before running this script, join the domain and configure the DC and CA:
https://github.com/openSUSE/cepces/wiki/Scenarios
If your CA is on a DC, you may encounter issues in using the svc_cepces account as the service account for CES.
Do not add it to the Administrators or domain admins group!
Instead, add it at most to Server Operators.
https://www.petenetlive.com/KB/Article/0001242

If the CA is not yet trusted by this computer, fetch its certificate manually from ``https://CA_SERVER/certsrv``,
check its fingerprint over a trusted channel, and give it with ``--ca-cert``.

This script should be run as root.
"""

import argparse
from collections.abc import Sequence
import hashlib
import pathlib
import shutil
import ssl
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import apt
from agx_scripts.samba.utils import update_group_policies
from agx_scripts.utils.files import write_file
from agx_scripts.utils.misc import line_buffer_stdout, yes_or_no
from agx_scripts.utils.root import require_root
from agx_scripts.utils.run import run_cmd, run_interactive

# TODO: After the configuration, the CEP server is still giving this error:
# 401 - Unauthorized: Access is denied due to invalid credentials.

CA_CERT_DIR: pathlib.Path = pathlib.Path("/usr/local/share/ca-certificates")
CA_NICKNAME: str = "cepces"
#: Directories of the Certmonger helpers on different distributions, as in Samba
CERTMONGER_DIRS: tuple[str, ...] = ("/usr/libexec/certmonger", "/usr/lib/certmonger")
KEYTAB: pathlib.Path = pathlib.Path("/etc/krb5.keytab")
PACKAGES: tuple[str, ...] = ("certmonger", "python3-cepces")
SERVICES: tuple[str, ...] = ("certmonger.service", "smbd.service")


def add_cepces_ca(server: str) -> None:
    """Add the CA to Certmonger, replacing the old one.

    :param server: FQDN of the CEP server
    :raises SystemExit: if cepces is not installed
    """
    helper = shutil.which("cepces-submit", path=":".join(CERTMONGER_DIRS))
    if helper is None:
        raise SystemExit("The command cepces-submit was not found.")
    if CA_NICKNAME in (run_cmd(["getcert", "list-cas"]) or ""):
        print("Removing the old cepces CA.")
        run_interactive(["getcert", "remove-ca", "-c", CA_NICKNAME])
    print("Adding the cepces CA.")
    run_interactive(["getcert", "add-ca", "-c", CA_NICKNAME, "-e", f"{helper} --server={server} --auth=Kerberos"])
    print("Installed CAs:")
    run_interactive(["getcert", "list-cas"])


def hostname(text: str) -> str:
    """Check that an argument is a hostname, as Certmonger runs the command that contains it as root.

    :param text: value of the argument
    :return: the hostname
    :raises ArgumentTypeError: if the value is not a hostname
    """
    if not text or not text.isascii() or not text.replace("-", "").replace(".", "").isalnum() or text[0] in "-.":
        raise argparse.ArgumentTypeError(f"invalid hostname: {text}")
    return text


def install_ca_cert(path: pathlib.Path, target_dir: pathlib.Path = CA_CERT_DIR) -> None:
    """Make this computer trust a CA certificate, after the user has confirmed its fingerprint.

    :param path: path of the certificate in the PEM format
    :param target_dir: directory of the local CA certificates
    :raises SystemExit: if the file is not a certificate or the user does not accept it
    """
    text = path.read_text()
    try:
        digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(text)).hexdigest().upper()
    except ValueError as e:
        raise SystemExit(f"{path} is not a single certificate in the PEM format: {e}") from e
    print(f"SHA-256 fingerprint of {path}:")
    print(":".join(digest[i:i + 2] for i in range(0, len(digest), 2)))
    print("This computer will trust all certificates issued by this CA. Is the fingerprint correct?")
    if not yes_or_no():
        raise SystemExit("The CA certificate was not installed.")
    # The suffix has to be .crt.
    write_file(target_dir / f"{path.stem}.crt", text)
    run_interactive(["update-ca-certificates"])


def main(argv: Sequence[str] | None = None) -> None:
    """Configure the AD CS client.

    :param argv: command-line arguments, or None to use sys.argv
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("server", type=hostname, help="FQDN of the CA server, e.g. ca.example.com")
    parser.add_argument("--ca-cert", type=pathlib.Path, help="certificate of the CA to trust, in the PEM format")
    args = parser.parse_args(argv)
    require_root()
    line_buffer_stdout()

    if args.ca_cert is not None:
        install_ca_cert(args.ca_cert)
    apt.install(PACKAGES, update=True)

    if not KEYTAB.exists():
        print("The Kerberos keytab does not exist. Creating it.")
        # https://runops.wordpress.com/2015/04/22/create-machine-keytab-on-linux-for-active-directory-authentication/
        # https://wiki.samba.org/index.php/Keytab_Extraction#Online_Keytab_Creation_from_Machine_Account_Password
        run_interactive(["env", f"KRB5_KTNAME=FILE:{KEYTAB}", "net", "ads", "keytab", "CREATE", "-P"])

    add_cepces_ca(args.server)
    for service in SERVICES:
        print(f"Restarting {service}")
        run_interactive(["systemctl", "restart", service])
        run_interactive(["systemctl", "--no-pager", "status", service], check=False)

    # This also installs the CA certificates from the LDAP directory, if certificate auto-enrollment is enabled.
    update_group_policies()
    print("Installed certificates:")
    run_interactive(["getcert", "list"])


if __name__ == "__main__":
    main()
