#!/usr/bin/env zsh

fix-rotation() {
  # Fix wrong rotation metadata in videos
  local dir
  dir="$(git-repo-dir linux-scripts)" || return
  uv run --project "${dir}" fix-rotation "${@}"
}

monitorconf() {
  # Configure the monitors for the computer or the TV: "monitorconf pc" or "monitorconf tv"
  local dir
  dir="$(git-repo-dir linux-scripts)" || return
  uv run --project "${dir}" -m agx_scripts.kde.monitors "${@}"
}

trim-video() {
  # Cut a part of a video: trim-video <source path> <start time> <end time> <output path>
  local dir
  dir="$(git-repo-dir linux-scripts)" || return
  uv run --project "${dir}" trim-video "${@}"
}
