"""Install all the software by running install.py.

Usage: ``python3 -m agx_scripts.install [arguments]``
in the repository directory, or ``python3 agx_scripts/install [arguments]``.
The arguments are passed to install.py.
"""

import pathlib
import sys

# Allow running this directory directly with "python3 agx_scripts/install".
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.install import install

if __name__ == "__main__":
    install.main()
