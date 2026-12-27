"""Rename images with a running number."""

import os.path
import pathlib
import shutil
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.images.img_utils import find_files_recursive


def rename_running_number(source: str, target: str, prefix: str, start: int) -> None:
    """Copy JPEG images and their RW2 counterparts to another folder with running numbers as names.

    :param source: source folder, which is searched recursively
    :param target: target folder
    :param prefix: prefix of the new file names
    :param start: first running number
    """
    files = sorted(find_files_recursive(source, "*.jpg"))
    count = len(files)
    for i, path in enumerate(files):
        print(f"Copying image {i}/{count}")
        shutil.copy(path, os.path.join(target, f"{prefix}{start + i}.jpg"))
        filename, _ = os.path.splitext(path)
        shutil.copy(f"{filename}.rw2", os.path.join(target, f"{prefix}{start + i}.rw2"))


if __name__ == "__main__":
    rename_running_number(
        source="SOURCE_FOLDER_HERE",
        target="TARGET_FOLDER_HERE",
        prefix="P",
        start=1210001
    )
