#!/usr/bin/env zsh

git-pull() {
  # Pull all Git repositories in ~/Git and ~/git in parallel.
  # Arguments are passed to the script, e.g. "git-pull -j 1" for sequential pulls.
  local dir
  dir="$(git-repo-dir linux-scripts)" || return
  python3 "${dir}/agx_scripts/git/pull.py" "${@}"
}
