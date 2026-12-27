"""Edit the file extensions of images."""

import os.path
import pathlib
import shutil
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.images.img_utils import find_files_recursive


def rename_extension(source: str) -> None:
    """Convert the file extensions of images to uppercase.

    :param source: source folder, which is searched recursively
    """
    files = find_files_recursive(source, "*.jpg") + find_files_recursive(source, "*.rw2")
    for path in files:
        filename, extension = os.path.splitext(path)
        new_path = f"{filename}{extension.upper()}"
        print(f"{path} -> {new_path}")
        shutil.move(path, new_path)


if __name__ == "__main__":
    rename_extension("SOURCE_FOLDER_HERE")
