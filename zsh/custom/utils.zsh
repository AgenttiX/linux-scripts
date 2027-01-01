#!/usr/bin/env zsh

# TODO: Think whether to use hyphens or underscores in the names.
# Hyphens are probably better, since they're easier to write.
# https://unix.stackexchange.com/a/168222/

active-users() {
  # List the users that have running processes (not including system users other than root and gdm)
  # in alphabetical order, with their CPU, RAM, GPU and VRAM usage and process counts.
  # The other system users are summed on the line OTHERS, so that the TOTAL is that of the whole system.
  per-user-usage --non-system --sort-by-name
}

agx-ai() {
  # Run the agx-ai CLI from its repository in ~/Git or ~/git.
  local dir
  dir="$(git-repo-dir agx-ai)" || return
  uv run --project "${dir}" agx-ai "${@}"
}

apt-rdepends-installed() {
  # Find installed apt packages which depend on argument(s)
  # From:
  # https://gitlab.com/drjaska-projects/configs/zsh/-/blob/master/.zshrc
	apt-cache rdepends "$@" | grep "  " | xargs apt list --installed
}

cld() {
  # Claude Code remote control with automatic virtualenv activation
  # https://stackoverflow.com/a/2180367
  if [ -d "./.git" ] || git rev-parse --is-inside-work-tree > /dev/null 2>&1; then
    git pull
  fi
  # uv projects: sync the environment (creates ./.venv if missing) before activating it
  # if [ -f "./uv.lock" ] && command -v uv > /dev/null 2>&1; then
  #   # This would remove the optional dependencies (--extra)
  #   uv sync
  # fi
  if [ -f "./.venv/bin/activate" ]; then
    . ./.venv/bin/activate
  elif [ -f "./venv/bin/activate" ]; then
    . ./venv/bin/activate
  fi
  # The tokens given by `gh auth token` are short-lived,
  # and would therefore expire during Claude sessions if passed at startup.
  # Use `agx-ai/claude/mods/github` instead.
  # local gh_token=""
  # if [ -z "${GITHUB_PERSONAL_ACCESS_TOKEN}" ] && command -v gh > /dev/null 2>&1; then
  #   gh_token="$(gh auth token 2> /dev/null)"
  # fi
  # if [ -n "${gh_token}" ]; then
  #   GITHUB_PERSONAL_ACCESS_TOKEN="${gh_token}" claude rc
  # else
  claude rc
  # fi
}

clear-allure() {
  # Allure directories can collect millions of files over time, which slows down IDE indexing. This command clears them.
  rm -r "${HOME}"/[Gg]it/**/test-results/allure
}

clear-history() {
  local dir
  dir="$(git-repo-dir linux-scripts)" || return
  "${dir}/agx_scripts/security/clear_history.py"
}

fix-kde() {
  killall plasmashell -9
  sleep 1
  kstart plasmashell
}

fix-kde-hard() {
  rm -rf "${HOME}/.cache/"*plasma*
  kwin_wayland --replace &
}

git-repo-dir() {
  # Print the path of the given repository in ~/Git or ~/git.
  # If the repository is in both, the one in ~/Git is used.
  local dir
  for dir in "${HOME}/Git/${1}" "${HOME}/git/${1}"; do
    if [ -d "${dir}" ]; then
      echo "${dir}"
      return
    fi
  done
  echo "${1}: repository not found in ${HOME}/Git or ${HOME}/git" >&2
  return 1
}

modem() {
  # Configure the integrated WWAN modem
  local dir
  dir="$(git-repo-dir linux-scripts)" || return
  sudo "${dir}/agx_scripts/wwan/wwan.py" "${@}"
}

owui2pdf() {
  local dir
  dir="$(git-repo-dir agx-ai)" || return
  uv run --project "${dir}" -m agx_ai.owui2pdf "${@}"
}

per-user-usage() {
  # Print the total CPU, RAM, GPU and VRAM usage and the number of processes of each user.
  # Run with --help to see the options.
  local dir
  dir="$(git-repo-dir linux-scripts)" || return
  uv run --project "${dir}" per-user-usage "${@}"
}

# Chats
start-chats() {
  # Start chat clients
  # The "&!" is zsh-specific
  # https://askubuntu.com/a/10557/
  if (command -v discord &> /dev/null); then
    if pgrep -x "Discord" > /dev/null; then :; else
      echo "Starting Discord"
      discord &> /dev/null &!
    fi
  fi
  if command -v flatpak &> /dev/null; then
    if pgrep -x "ferdium" > /dev/null; then :; else
      echo "Starting Ferdium"
      flatpak run org.ferdium.Ferdium &!
    fi
    if pgrep -f "mattermost-desktop" > /dev/null; then :; else
      echo "Starting Mattermost"
      flatpak run org.mattermost.Desktop &!
    fi
    if pgrep -f "telegram-desktop" > /dev/null; then :; else
      echo "Starting Telegram"
      flatpak run org.telegram.desktop &!
    fi
  fi
  if command -v signal-desktop &> /dev/null; then
    if pgrep -f "signal-desktop" > /dev/null; then :; else
      echo "Starting Signal"
      signal-desktop --start-in-tray &> /dev/null &!
    fi
  fi
}

close-chats() {
  # Close chat clients
  # Ferdium may require two signals to fully close.
  # Therefore it's the first to give it as much time as possible to close cleanly.
  killall --signal TERM ferdium 2> /dev/null
  killall --signal TERM Discord 2> /dev/null
  # The "telegram-deskto" is not a typo.
  killall --signal TERM telegram-deskto 2> /dev/null
  killall --signal TERM signal-desktop 2> /dev/null
  killall --signal TERM walc 2> /dev/null
  # Second attempt to close Ferdium
  killall --signal TERM ferdium 2> /dev/null
}

retry_until() {
  # From:
  # https://gitlab.com/drjaska-projects/configs/zsh/-/blob/master/.zshrc
	if [ "$2" = "" ]; then
		echo "Usage: $0 sleeptime command"
	fi

	local sleeptime="$1"
	shift

	until $@
	do
		sleep "$sleeptime"
	done
}

# For those familiar with Vim
alias :q="exit"

# Analyze the contents of a Docker image
# https://github.com/wagoodman/dive
alias dive="docker run -ti --rm  -v /var/run/docker.sock:/var/run/docker.sock docker.io/wagoodman/dive"

# Calculate checksum for current directory INCLUDING filenames and permissions. It takes no arguments
alias dirsum1="tar c . | md5sum"

# Calculate checksum for current directory NOT INCLUDING filenames and permissions. It takes no arguments
alias dirsum2="find . -type f -name '*' -exec md5sum {} + | awk '{print $1}' | sort | md5sum"

# Scan wifi networks. This also refreshes the wifi-list, so if device was not connected,
# it makes auto-connection quicker
alias fix-wifi="sudo iwlist scan | grep 'Cell\|ESSID:\|Quality='"

# if ! command -v nvim &> /dev/null && command -v flatpak; then
#   alias nvim="flatpak run io.neovim.nvim"
# fi

# A joke for typoing the command "apt".
# The "; :" discards any additional arguments.
alias pat="image headpat; :"

# Easy pinging
alias pingu="ping -c 4 google.com"
alias pingu6="ping6 -c 4 google.com"

# Protontricks
# https://github.com/Matoking/protontricks
alias protontricks="flatpak run com.github.Matoking.protontricks"

if ! command -v rocm-smi &> /dev/null && [ -f "/opt/rocm/bin/rocm-smi" ]; then
  alias rocm-smi="/opt/rocm/bin/rocm-smi"
fi

alias pupu="git pull --rebase && git push && git status"

# RTFM = Read The Fucking Manual :D
alias rtfm="man"

alias screeni="screen -rD || screen"

# Google Translate
alias translate="ddg \!translate ${@}"

alias yoink="git pull"
alias yeet="git push"
