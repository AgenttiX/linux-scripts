#!/usr/bin/env python3
"""Select the default audio devices of PulseAudio.

This is for old systems. Use ``pipewire.py`` on systems with PipeWire.
Based on https://askubuntu.com/a/14083/
"""

import argparse
from collections.abc import Sequence
import dataclasses
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.run import run, run_cmd


@dataclasses.dataclass(frozen=True, slots=True)
class Device:
    """Audio device.

    :param card: name of the card
    :param profile: profile to activate for the card
    :param sink: output
    :param source: input, if any
    :param full_volume: whether to set the volume of the output to 100 %
    """

    card: str
    profile: str
    sink: str
    source: str | None = None
    full_volume: bool = True


COMBINED_SINK: str = "combined"
FULL_VOLUME: str = "65536"
SPEAKER_PROFILE: str = "output:analog-stereo+input:analog-stereo"
T480_CARD: str = "alsa_card.pci-0000_00_1f.3"
T480_USB_C: Device = Device(
    T480_CARD, "output:hdmi-stereo-extra1+input:analog-stereo", "alsa_output.pci-0000_00_1f.3.hdmi-stereo-extra1")

#: Devices for each configuration. The first one that has its card available is selected.
CONFIGS: dict[str, tuple[Device, ...]] = {
    "hdmi": (
        # HDMI surround ("output:hdmi-surround" and "alsa_output.pci-0000_03_00.1.hdmi-surround")
        # does not work yet with my current TV setup.
        # The front channels work with it, though, but the audio going to the back channels is dropped.
        Device("alsa_card.pci-0000_03_00.1", "output:hdmi-stereo", "alsa_output.pci-0000_03_00.1.hdmi-stereo"),
        T480_USB_C,
    ),
    "headphones": (
        Device(
            "alsa_card.usb-SteelSeries_Arctis_Pro_Wireless-00",
            "output:mono-chat+output:stereo-game+input:mono-chat",
            "alsa_output.usb-SteelSeries_Arctis_Pro_Wireless-00.stereo-game",
            "alsa_input.usb-SteelSeries_Arctis_Pro_Wireless-00.mono-chat"),
    ),
    "speakers": (
        # TODO: fix the speaker port settings
        Device(
            "alsa_card.usb-Generic_USB_Audio-00", SPEAKER_PROFILE,
            "alsa_output.usb-Generic_USB_Audio-00.analog-stereo"),
        Device(T480_CARD, SPEAKER_PROFILE, "alsa_output.pci-0000_00_1f.3.analog-stereo", full_volume=False),
    ),
    "thunderbolt": (
        Device(T480_CARD, "output:hdmi-stereo+input:analog-stereo", "alsa_output.pci-0000_00_1f.3.hdmi-stereo"),
    ),
    "usb-c": (T480_USB_C,),
}
ALIASES: dict[str, str] = {"tb": "thunderbolt"}


def pacmd_list(kind: str) -> str:
    """List PulseAudio objects.

    :param kind: "cards", "sinks" or "sources"
    :return: output of pacmd
    :raises SystemExit: if the objects could not be listed
    """
    output = run_cmd(["pacmd", f"list-{kind}"])
    if output is None:
        raise SystemExit(f"Could not list the PulseAudio {kind}. Is PulseAudio running?")
    return output


def select(device: Device) -> bool:
    """Activate the profile of a device and set it as the default.

    :param device: device, the card of which is available
    :return: whether the output and input of the device were found
    """
    run(["pacmd", "set-card-profile", device.card, device.profile])
    found = True
    # The sinks and sources depend on the profile, so they have to be listed after setting it.
    if f"<{device.sink}>" in pacmd_list("sinks"):
        run(["pacmd", "set-default-sink", device.sink])
        if device.full_volume:
            run(["pacmd", "set-sink-volume", device.sink, FULL_VOLUME])
    else:
        print(f"The sink {device.sink} was not found.", file=sys.stderr)
        found = False
    if device.source is not None:
        if f"<{device.source}>" in pacmd_list("sources"):
            run(["pacmd", "set-default-source", device.source])
            run(["pacmd", "set-source-volume", device.source, FULL_VOLUME])
        else:
            print(f"The source {device.source} was not found.", file=sys.stderr)
            found = False
    return found


def select_combined() -> bool:
    """Set the combined sink as the default.

    The volume is not changed, as this could cause problems with USB headphones
    that don't have their own volume control.

    :return: whether the sink was found
    """
    if f"<{COMBINED_SINK}>" not in pacmd_list("sinks"):
        print("The combined sink was not found.", file=sys.stderr)
        return False
    run(["pacmd", "set-default-sink", COMBINED_SINK])
    return True


def main(argv: Sequence[str] | None = None) -> int:
    """Select the audio devices.

    :param argv: command-line arguments, or None to use sys.argv
    :return: exit code
    """
    parser = argparse.ArgumentParser(
        prog="audioconf_pulseaudio", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("config", type=str.lower, choices=["all", *CONFIGS, *ALIASES], help="devices to select")
    config = parser.parse_args(argv).config
    if config == "all":
        return 0 if select_combined() else 1
    config = ALIASES.get(config, config)
    cards = pacmd_list("cards")
    for device in CONFIGS[config]:
        if f"<{device.card}>" in cards:
            return 0 if select(device) else 1
    print(f'No card was found for "{config}".', file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
