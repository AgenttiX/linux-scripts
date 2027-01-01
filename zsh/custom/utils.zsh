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
  # Print the total CPU, RAM, GPU and VRAM usage and the number of processes of each user,
  # sorted by the CPU usage, and the total of all users on the last line.
  # The GPU columns are shown if nvidia-smi is in PATH.
  # The RAM (MEM) is the sum of the resident set sizes, which counts the shared memory of each process separately.
  # Useful on shared servers with multiple users running processes over SSH.
  # Usage: per-user-usage [--non-system] [--keep USERS] [--sort-by-name]
  #   --non-system: only the users with a UID of 1000 or more, excluding nobody (65534),
  #     and the users of --keep. The rest are summed on the line OTHERS before the total.
  #   --keep USERS: the comma-separated system users that --non-system shows (default: root,gdm)
  #   --sort-by-name: sort by the username instead
  local -a non_system keep_opt sort_by_name
  zparseopts -D -F -- -non-system=non_system -keep:=keep_opt -sort-by-name=sort_by_name || return 1
  local keep="root,gdm"
  # zparseopts gives "--keep=a,b" as "=a,b".
  (( ${#keep_opt} )) && keep="${keep_opt[-1]#=}"
  local min_uid=0
  (( ${#non_system} )) && min_uid=1000
  local -a sort_args=(-k3,3rn)
  (( ${#sort_by_name} )) && sort_args=(-k2,2)
  local show_gpu=0 gpu_data=""
  if (( $+commands[nvidia-smi] )); then
    show_gpu=1
    # "PID SM% VRAM_MiB" for each process on each GPU, with the columns found by the header,
    # since they vary between driver versions. "-" means no data.
    gpu_data=$(nvidia-smi pmon -c 1 -s um 2> /dev/null | awk '
      /^# *gpu/ { for (i = 2; i <= NF; i++) col[$i] = i - 1; next }
      /^#/ { next }
      col["pid"] && col["sm"] && col["fb"] {
        sm = $col["sm"]; fb = $col["fb"]
        print $col["pid"], (sm == "-" ? 0 : sm), (fb == "-" ? 0 : fb)
      }')
  fi
  if (( show_gpu )); then
    printf "%-20s %8s %8s %8s %8s %8s %10s\n" "USER" "%CPU" "%MEM" "MEM" "%GPU" "VRAM" "PROCESSES"
  else
    printf "%-20s %8s %8s %8s %10s\n" "USER" "%CPU" "%MEM" "MEM" "PROCESSES"
  fi
  # The user column is wide, since ps shows longer usernames as UIDs.
  # The first column of the awk output is 0 for the users, 1 for OTHERS and 2 for TOTAL, which keeps these last
  # when sorting. It is removed by cut.
  # LC_ALL=C makes the decimal separator a point for both awk and sort, whatever the locale.
  ps -eo uid=,user:32=,pid=,rss=,%cpu=,%mem= \
    | LC_ALL=C awk -v min_uid="${min_uid}" -v keep="${keep}" -v show_gpu="${show_gpu}" '
      function print_row(key, name, cpu, mem, rss, sm, vram, count) {
        # RSS is in KiB and VRAM in MiB.
        printf "%d %-20s %8.1f %8.1f %7.1fG", key, name, cpu, mem, rss / 1048576
        if (show_gpu) printf " %8.1f %7.1fG", sm, vram / 1024
        printf " %10d\n", count
      }
      BEGIN { n = split(keep, kept, ","); for (i = 1; i <= n; i++) is_kept[kept[i]] = 1 }
      FILENAME == ARGV[1] { gpu_sm[$1] += $2; gpu_mem[$1] += $3; next }
      {
        is_listed = ($1 >= min_uid && !(min_uid > 0 && $1 == 65534)) || ($2 in is_kept)
        user = is_listed ? $2 : "OTHERS"
        count[user]++
        rss[user] += $4; cpu[user] += $5; mem[user] += $6
        sm[user] += gpu_sm[$3]; vram[user] += gpu_mem[$3]
      }
      END {
        for (user in count) {
          print_row(user == "OTHERS", user, cpu[user], mem[user], rss[user], sm[user], vram[user], count[user])
          t_cpu += cpu[user]; t_mem += mem[user]; t_rss += rss[user]
          t_sm += sm[user]; t_vram += vram[user]; t_count += count[user]
        }
        print_row(2, "TOTAL", t_cpu, t_mem, t_rss, t_sm, t_vram, t_count)
      }' <(print -r -- "${gpu_data}") - \
    | LC_ALL=C sort -k1,1n "${sort_args[@]}" \
    | cut -d " " -f 2-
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
