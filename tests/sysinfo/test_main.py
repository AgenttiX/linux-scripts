"""Tests for ./agx_scripts/sysinfo/__main__.py."""

import dataclasses
import json
import pathlib
import tempfile
import unittest
from unittest import mock

from agx_scripts.sysinfo import __main__ as sysinfo_main
from agx_scripts.sysinfo import output


class TestCollect(unittest.TestCase):
    """Smoke tests for collecting the information on the machine that runs the tests."""

    def test_collect_and_format(self) -> None:
        """Collecting and formatting the information does not fail."""
        info = sysinfo_main.collect()
        text = output.format_text(info)
        assert "CPU:" in text
        assert "Memory:" in text
        data = json.loads(json.dumps(dataclasses.asdict(info)))
        assert data["cpu"]["threads"] >= 1

    def test_main_output_file(self) -> None:
        """The output is saved to a file as JSON."""
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "sysinfo.json"
            with mock.patch("sys.argv", ["sysinfo.py", "--json", str(path)]), mock.patch("sys.stderr"):
                sysinfo_main.main()
            assert "cpu" in json.loads(path.read_text())
