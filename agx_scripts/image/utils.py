"""Utilities for the image scripts."""

import datetime

import exif


def get_timestamp(img: exif.Image) -> datetime.datetime | None:
    """Get the timestamp of an image from its EXIF data.

    :param img: image
    :return: timestamp, or None if the image has no timestamp
    """
    if not img.has_exif:
        return None
    if "datetime" not in img.list_all():
        return None
    return datetime.datetime.strptime(img.datetime, "%Y:%m:%d %H:%M:%S")
