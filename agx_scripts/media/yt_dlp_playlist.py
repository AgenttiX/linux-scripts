#!/usr/bin/env python3
"""Save the data of a playlist as text and JSON files in the current directory without downloading the videos.

The text file contains the URLs and titles of the videos, and the JSON file contains all the metadata.

Usage: ``uv run --extra yt-dlp yt-dlp-playlist URL`` in the repository directory.
To use the command in any directory, install it with ``uv tool install --editable ".[yt-dlp]"``.
"""

import argparse
from collections.abc import Sequence
import json
import pathlib
import sys
import typing

from yt_dlp import YoutubeDL
from yt_dlp.utils import sanitize_filename

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.files import write_file

type Info = dict[str, typing.Any]


def format_entries(info: Info) -> str:
    """Format the videos of a playlist as text.

    :param info: playlist data
    :return: a line with the URL and title of each video
    """
    # Unavailable videos may not have a title, and those that could not be extracted are None.
    return "".join(
        f"{entry.get('url') or 'NA'} # {entry.get('title') or 'NA'}\n" for entry in info["entries"] if entry)


def get_playlist(url: str, flat: bool) -> Info:
    """Get the data of a playlist.

    :param url: URL of the playlist
    :param flat: get only the basic data of the videos, which is a lot faster
    :return: playlist data that can be converted to JSON
    :raises SystemExit: if the data could not be extracted or the URL is not a playlist
    """
    with YoutubeDL({
        "extract_flat": "in_playlist" if flat else False,
        # Skip the unavailable videos of the playlist like the yt-dlp command does.
        "ignoreerrors": "only_download",
        "no_warnings": not flat,
    }) as ydl:
        info = ydl.extract_info(url, download=False)
        if info is None:
            raise SystemExit(f"Could not get the data of {url}")
        if info.get("_type") != "playlist":
            raise SystemExit(f"Not a playlist: {url}")
        ydl.post_extract(info)
        return typing.cast("Info", ydl.sanitize_info(info))


def save_playlist(url: str, directory: pathlib.Path) -> None:
    """Save the data of a playlist as text and JSON files.

    :param url: URL of the playlist
    :param directory: directory to save the files to
    """
    print("Downloading data as txt:")
    info = get_playlist(url, flat=True)
    title = info.get("title") or info["id"]
    name = sanitize_filename(title)
    write_file(directory / f"{name}.txt", format_entries(info))

    print(f"Downloading playlist data: {title}")
    print("Downloading data as json:")
    write_file(directory / f"{name}.json", json.dumps(get_playlist(url, flat=False)) + "\n")
    print("Playlist data downloaded.")


def main(argv: Sequence[str] | None = None) -> None:
    """Save the data of the given playlist in the current directory.

    :param argv: command-line arguments, defaults to ``sys.argv[1:]``
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("url", help="URL of the playlist")
    args = parser.parse_args(argv)
    save_playlist(args.url, pathlib.Path.cwd())


if __name__ == "__main__":
    main()
