#!/usr/bin/env python3
"""Convert all PNG images of a folder to separate PDF files with ImageMagick.

The PDF files are saved in the same folder. Existing PDF files with the same names are overwritten.
If ImageMagick refuses to create PDF files, run ``fix_imagemagick_permissions.py`` first.
"""

import argparse
from collections.abc import Sequence
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.misc import command_exists
from agx_scripts.utils.run import run


def convert_all(directory: pathlib.Path) -> None:
    """Convert all PNG images of a folder to PDF.

    :param directory: folder of the images
    :raises SystemExit: if ImageMagick is not installed or there are no images
    """
    # The command is "magick" in ImageMagick 7 and "convert" in the older versions.
    command = next((name for name in ("magick", "convert") if command_exists(name)), None)
    if command is None:
        raise SystemExit("ImageMagick was not found. Please install it.")
    images = sorted(directory.glob("*.png"))
    if not images:
        raise SystemExit(f"No PNG images were found in {directory}")
    for image in images:
        target = image.with_suffix(".pdf")
        print(f"{image.name} -> {target.name}")
        run([command, str(image), str(target)])


def main(argv: Sequence[str] | None = None) -> None:
    """Convert the images of the given folder.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("directory", type=pathlib.Path, help="folder of the PNG images")
    args = parser.parse_args(argv)
    if not args.directory.is_dir():
        parser.error(f"The folder does not exist: {args.directory}")
    # With an absolute path, file names that start with "-" or contain ":" are not interpreted as options or formats.
    convert_all(args.directory.resolve())


if __name__ == "__main__":
    main()
