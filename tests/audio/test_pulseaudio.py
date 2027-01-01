"""Tests for ./agx_scripts/audio/pulseaudio.py."""

import contextlib
import io
import unittest
from unittest import mock

import pytest

from agx_scripts.audio import pulseaudio

HEADPHONES: pulseaudio.Device = pulseaudio.CONFIGS["headphones"][0]
T480_SPEAKERS: pulseaudio.Device = pulseaudio.CONFIGS["speakers"][1]


class PulseaudioTestCase(unittest.TestCase):
    """Tests for selecting the audio devices. No commands are run."""

    @staticmethod
    def select(config: str, *names: str) -> tuple[int, list[str]]:
        """Run the script with the given cards, sinks and sources available.

        :param config: configuration to select
        :param names: names of the available cards, sinks and sources
        :return: exit code and the commands that were run
        """
        output = "".join(f"\tname: <{name}>\n" for name in names)
        with (
            mock.patch.object(pulseaudio, "run_cmd", return_value=output),
            mock.patch.object(pulseaudio, "run") as run,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            code = pulseaudio.main([config])
        return code, [" ".join(call.args[0]) for call in run.call_args_list]

    def test_combined(self) -> None:
        """The volume of the combined sink is not changed."""
        assert self.select("all", "combined") == (0, ["pacmd set-default-sink combined"])
        assert self.select("all") == (1, [])

    def test_headphones(self) -> None:
        """Both the output and the input are selected, and a missing input is an error."""
        device = HEADPHONES
        assert device.source is not None
        output = [
            f"pacmd set-card-profile {device.card} {device.profile}",
            f"pacmd set-default-sink {device.sink}",
            f"pacmd set-sink-volume {device.sink} 65536",
        ]
        assert self.select("headphones", device.card, device.sink, device.source) == (0, [
            *output, f"pacmd set-default-source {device.source}", f"pacmd set-source-volume {device.source} 65536"])
        assert self.select("headphones", device.card, device.sink) == (1, output)

    def test_not_running(self) -> None:
        """An error is shown if PulseAudio is not available."""
        with mock.patch.object(pulseaudio, "run_cmd", return_value=None), pytest.raises(SystemExit, match="running"):
            pulseaudio.main(["hdmi"])

    def test_speakers(self) -> None:
        """The second card is used if the first one is not available."""
        device = T480_SPEAKERS
        assert self.select("speakers", device.card, device.sink) == (0, [
            f"pacmd set-card-profile {device.card} {device.profile}", f"pacmd set-default-sink {device.sink}"])
        assert self.select("TB", "other") == (1, [])
