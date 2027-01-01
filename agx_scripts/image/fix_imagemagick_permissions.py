#!/usr/bin/env python3
"""Allow ImageMagick to read and write PDF files.

This script should be run as root.

https://askubuntu.com/a/1081907/
"""

import pathlib
import re
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.files import edit_file
from agx_scripts.utils.root import require_root

CONFIG_DIR: pathlib.Path = pathlib.Path("/etc")
#: The policy that forbids PDF files. Commented-out policies are not matched, as they are indented differently.
PDF_POLICY: re.Pattern[str] = re.compile(r'^  <policy domain="coder" rights="none" pattern="PDF" />$', re.MULTILINE)
PDF_POLICY_ALLOWED = '  <policy domain="coder" rights="read|write" pattern="PDF" />'


def allow_pdf(config_dir: pathlib.Path = CONFIG_DIR) -> list[pathlib.Path]:
    """Allow PDF files in the policies of all the installed ImageMagick versions.

    :param config_dir: parent directory of the ImageMagick config directories
    :return: paths of the changed policy files
    """
    return [
        path for path in sorted(config_dir.glob("ImageMagick-*/policy.xml"))
        if edit_file(path, lambda text: PDF_POLICY.sub(PDF_POLICY_ALLOWED, text))
    ]


def main() -> None:
    """Edit the policies and print the changed files."""
    require_root()
    changed = allow_pdf()
    for path in changed:
        print(f"Allowed PDF files in {path}")
    if not changed:
        print("No policies that forbid PDF files were found.")


if __name__ == "__main__":
    main()
