#!/usr/bin/env python3
"""Select the default audio devices of PipeWire.

The devices of my computers and accessories are listed in ``CONFIGS``.
Use the argument ``nodes`` to print the names of the available devices.
"""

import argparse
from collections.abc import Sequence
import dataclasses
import json
import pathlib
import sys

# Allow running this file directly as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
from agx_scripts.utils.run import run, run_cmd


@dataclasses.dataclass(frozen=True, slots=True)
class Device:
    """Audio device.

    :param node: name of the PipeWire node
    :param full_volume: whether to set the volume to 100 %
    :param card_profile: name of the card and its profile to activate, if any
    :param mics: microphones to use with the device. The first available one is selected.
    """

    node: str
    full_volume: bool = True
    card_profile: tuple[str, str] | None = None
    mics: tuple[Device, ...] = ()


L14_MIC: Device = Device("alsa_input.pci-0000_00_1f.3-platform-skl_hda_dsp_generic.HiFi__Mic1__source")
WEBCAM_C920E: Device = Device("alsa_input.usb-046d_Logi_Webcam_C920e_BF8F45EF-02.analog-stereo")

#: Devices for each configuration. The first available one is selected.
CONFIGS: dict[str, tuple[Device, ...]] = {
    # The combined sink is created by agx-user-startup.sh.
    "all": (Device("combined"),),
    "hdmi": (Device("alsa_output.pci-0000_01_00.1.hdmi-surround-extra1.2"),),
    "headphones": (
        # If the correct profile is not available,
        # try connecting the transmitter directly to the computer instead of through a USB hub.
        # Somehow, this makes the correct profile available.
        Device(
            "alsa_output.usb-SteelSeries_Arctis_Pro_Wireless-00.stereo-game",
            mics=(Device("alsa_input.usb-SteelSeries_Arctis_Pro_Wireless-00.mono-chat"),)),
        # Sony WH-1000XM5 with the LDAC profile and an external microphone
        Device(
            "bluez_output.80_99_E7_65_DC_4B.1",
            full_volume=False,
            card_profile=("bluez_card.80_99_E7_65_DC_4B", "a2dp-sink"),
            mics=(WEBCAM_C920E, L14_MIC)),
    ),
    "optical": (Device("alsa_output.usb-Generic_USB_Audio-00.2.iec958-ac3-surround-51"),),
    "speakers": (
        # Z2E
        Device("alsa_output.usb-Generic_USB_Audio-00.analog-surround-51"),
        Device("alsa_output.usb-Generic_USB_Audio-00.2.analog-surround-51"),
        # L14
        Device("alsa_output.pci-0000_00_1f.3-platform-skl_hda_dsp_generic.HiFi__Speaker__sink", full_volume=False),
        # T480
        Device("alsa_output.pci-0000_00_1f.3.3.analog-stereo", full_volume=False),
    ),
    "tb4": (
        Device(
            "alsa_output.usb-Lenovo_ThinkPad_Thunderbolt_4_Dock_USB_Audio_000000000000-00.analog-stereo",
            full_volume=False),
    ),
    "webcam": (WEBCAM_C920E,),
}
ALIASES: dict[str, str] = {"c920": "webcam", "c920e": "webcam", "iec958": "optical"}


def get_nodes() -> dict[str, int]:
    """Get the PipeWire nodes, e.g. audio devices and applications.

    :return: names and IDs of the nodes
    :raises SystemExit: if the nodes could not be listed
    """
    output = run_cmd(["pw-dump", "Node"])
    if output is None:
        raise SystemExit("Could not list the PipeWire nodes. Is PipeWire running?")
    nodes: dict[str, int] = {}
    for obj in json.loads(output):
        name = ((obj.get("info") or {}).get("props") or {}).get("node.name")
        if name:
            nodes.setdefault(name, obj["id"])
    return nodes


def pipewire_id(name: str) -> int | None:
    """Get the ID of a PipeWire node. The IDs change e.g. when a device is reconnected.

    :param name: name of the node
    :return: ID of the node, or None if it was not found
    """
    return get_nodes().get(name)


def select_first(devices: Sequence[Device], nodes: dict[str, int]) -> Device | None:
    """Set the first available device as the default.

    :param devices: devices in the order of preference
    :param nodes: names and IDs of the available nodes
    :return: the selected device, or None if none of them is available
    """
    device = next((device for device in devices if device.node in nodes), None)
    if device is None:
        return None
    node_id = str(nodes[device.node])
    print(f"Selecting {device.node}")
    run(["wpctl", "set-default", node_id])
    if device.card_profile is not None:
        run(["pactl", "set-card-profile", *device.card_profile])
    if device.full_volume:
        run(["wpctl", "set-volume", node_id, "1"])
    if device.mics and select_first(device.mics, nodes) is None:
        print("No microphone was found for the device.")
    return device


def main(argv: Sequence[str] | None = None) -> int:
    """Select the audio devices.

    :param argv: command-line arguments, or None to use sys.argv
    :return: exit code
    """
    parser = argparse.ArgumentParser(
        prog="audioconf", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "config", type=str.lower, choices=[*CONFIGS, *ALIASES, "nodes"],
        help='devices to select, or "nodes" to list the available ones')
    config = parser.parse_args(argv).config
    config = ALIASES.get(config, config)

    nodes = get_nodes()
    if config == "nodes":
        print("\n".join(sorted(nodes)))
        return 0
    if select_first(CONFIGS[config], nodes) is None:
        print(f'No device was found for "{config}".', file=sys.stderr)
        if config == "all":
            print("Have you loaded the user startup script?", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
