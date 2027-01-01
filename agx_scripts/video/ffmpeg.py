"""Process videos with FFmpeg without re-encoding them.

Usage: ``uv run trim-video`` and ``uv run fix-rotation``.
"""

import argparse
from collections.abc import Sequence
import pathlib
import sys

from agx_scripts.utils.run import run_interactive, tool_exists


def fix_rotation(path: pathlib.Path) -> bool:
    """Fix wrong rotation metadata in a video.

    Custom Android ROMs can sometimes give wrong orientation sensor data,
    resulting in wrong orientation metadata in video recordings.
    The original video is kept with the suffix ``-old`` in its name.

    :param path: path of the video
    :return: whether the video was fixed
    """
    old = path.with_stem(f"{path.stem}-old")
    if not path.is_file():
        print(f"The video was not found: {path}", file=sys.stderr)
        return False
    if old.exists():
        print(f"Skipping {path}, since {old} already exists.", file=sys.stderr)
        return False
    path.rename(old)
    fixed = False
    try:
        fixed = run_interactive(
            ["ffmpeg", "-display_rotation", "0", "-i", str(old), "-c", "copy", str(path)], check=False) == 0
    finally:
        if not fixed:
            # This also replaces the incomplete output.
            old.replace(path)
            print(f"Fixing {path} failed. The original video was restored.", file=sys.stderr)
    return fixed


def fix_rotation_main(argv: Sequence[str] | None = None) -> int:
    """Fix wrong rotation metadata in the given videos.

    :param argv: command-line arguments, or None to use sys.argv
    :return: exit code
    """
    parser = argparse.ArgumentParser(
        prog="fix-rotation",
        description="Fix wrong rotation metadata in videos. The original videos are kept with the suffix -old.")
    parser.add_argument("videos", nargs="+", type=pathlib.Path, help="paths of the videos")
    args = parser.parse_args(argv)
    if not tool_exists("ffmpeg"):
        return 1
    # A failure does not prevent processing the rest of the videos.
    results = [fix_rotation(path) for path in args.videos]
    return 0 if all(results) else 1


def trim_video(source: pathlib.Path, start: str, end: str, output: pathlib.Path) -> int:
    """Cut a part of a video.

    :param source: path of the original video
    :param start: start time in the format of FFmpeg, e.g. "90" or "00:01:30"
    :param end: end time
    :param output: path of the new video
    :return: exit code of FFmpeg
    """
    return run_interactive(
        ["ffmpeg", "-i", str(source), "-ss", start, "-to", end, "-c:v", "copy", "-c:a", "copy", str(output)],
        check=False)


def trim_video_main(argv: Sequence[str] | None = None) -> int:
    """Cut a part of the given video.

    :param argv: command-line arguments, or None to use sys.argv
    :return: exit code
    """
    parser = argparse.ArgumentParser(prog="trim-video", description="Cut a part of a video without re-encoding it.")
    parser.add_argument("source", type=pathlib.Path, help="path of the original video")
    parser.add_argument("start", help='start time, e.g. "90" or "00:01:30"')
    parser.add_argument("end", help="end time")
    parser.add_argument("output", type=pathlib.Path, help="path of the new video")
    args = parser.parse_args(argv)
    if not tool_exists("ffmpeg"):
        return 1
    return trim_video(args.source, args.start, args.end, args.output)
