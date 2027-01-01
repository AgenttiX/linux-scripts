#!/usr/bin/env zsh

fix-audio() {
  # This fixes issues with audio crackling and missing devices.
  systemctl --user restart pipewire.service pipewire-pulse.service
  # For old PulseAudio
  # pulseaudio -k
  # sudo alsa force-reload
}

audioconf() {
  # Select the default audio devices of PipeWire, e.g. "audioconf headphones"
  local dir
  dir="$(git-repo-dir linux-scripts)" || return
  uv run --project "${dir}" -m agx_scripts.audio.pipewire "${@}"
}

audioconf_pulseaudio() {
  # Select the default audio devices of old PulseAudio
  local dir
  dir="$(git-repo-dir linux-scripts)" || return
  uv run --project "${dir}" -m agx_scripts.audio.pulseaudio "${@}"
}
