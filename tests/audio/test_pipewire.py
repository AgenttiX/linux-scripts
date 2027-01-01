"""Tests for ./agx_scripts/audio/pipewire.py."""

import contextlib
import io
import json
import unittest
from unittest import mock

import pytest

from agx_scripts.audio import pipewire

ARCTIS: str = "alsa_output.usb-SteelSeries_Arctis_Pro_Wireless-00.stereo-game"
ARCTIS_MIC: str = "alsa_input.usb-SteelSeries_Arctis_Pro_Wireless-00.mono-chat"
T480_SPEAKERS: str = "alsa_output.pci-0000_00_1f.3.3.analog-stereo"
WH1000XM5: str = "bluez_output.80_99_E7_65_DC_4B.1"


class PipewireTestCase(unittest.TestCase):
    """Tests for selecting the audio devices. No commands are run."""

    def select(self, config: str, *nodes: str) -> tuple[int, list[str]]:
        """Run the script with the given devices available, with their IDs starting from 1.

        :param config: configuration to select
        :param nodes: names of the available nodes
        :return: exit code and the commands that were run
        """
        # Objects without properties are ignored.
        objects = [{"id": 99, "info": None}, *(
            {"id": i, "info": {"props": {"node.name": name}}} for i, name in enumerate(nodes, 1))]
        with (
            mock.patch.object(pipewire, "run_cmd", return_value=json.dumps(objects)),
            mock.patch.object(pipewire, "run") as run,
            contextlib.redirect_stderr(io.StringIO()),
            contextlib.redirect_stdout(io.StringIO()) as self.stdout,
        ):
            code = pipewire.main([config])
        return code, [" ".join(call.args[0]) for call in run.call_args_list]

    def test_headphones(self) -> None:
        """The first available headphones are selected with a microphone."""
        assert self.select("headphones", WH1000XM5, ARCTIS_MIC, ARCTIS) == (0, [
            "wpctl set-default 3", "wpctl set-volume 3 1", "wpctl set-default 2", "wpctl set-volume 2 1"])
        assert self.select("headphones", WH1000XM5, pipewire.L14_MIC.node) == (0, [
            "wpctl set-default 1", "pactl set-card-profile bluez_card.80_99_E7_65_DC_4B a2dp-sink",
            "wpctl set-default 2", "wpctl set-volume 2 1"])
        # A missing microphone is not an error.
        assert self.select("headphones", ARCTIS) == (0, ["wpctl set-default 1", "wpctl set-volume 1 1"])

    def test_names(self) -> None:
        """The names of the configurations are case-insensitive and have aliases."""
        expected = (0, ["wpctl set-default 1", "wpctl set-volume 1 1"])
        for name in ("webcam", "C920", "c920e"):
            with self.subTest(name=name):
                assert self.select(name, pipewire.WEBCAM_C920E.node) == expected

    def test_nodes(self) -> None:
        """The available nodes are listed in alphabetical order."""
        assert self.select("nodes", "b", "a") == (0, [])
        assert self.stdout.getvalue() == "a\nb\n"

    def test_pipewire_id(self) -> None:
        """The ID is None for a missing node, and a missing PipeWire is an error."""
        with mock.patch.object(pipewire, "run_cmd", return_value='[{"id": 5, "info": {"props": {"node.name": "a"}}}]'):
            assert pipewire.pipewire_id("a") == 5
            assert pipewire.pipewire_id("b") is None
        with mock.patch.object(pipewire, "run_cmd", return_value=None), pytest.raises(SystemExit, match="PipeWire"):
            pipewire.pipewire_id("a")

    def test_speakers(self) -> None:
        """The later alternatives are used if the earlier ones are not available."""
        assert self.select("speakers", T480_SPEAKERS) == (0, ["wpctl set-default 1"])
        assert self.select("speakers", "other") == (1, [])
