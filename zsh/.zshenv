# -----
# Environment variables for zsh
# -----

if [ -d "${HOME}/Git" ]; then
    GIT_DIR="${HOME}/Git"
else
    GIT_DIR="${HOME}/git"
fi
# Symlinking the zsh config folder is not needed thanks to this.
ZDOTDIR="${GIT_DIR}/linux-scripts/zsh"

# GIT_DIR is used in .zshrc and therefore must remain set.
# unset GIT_DIR

if [ -f "${HOME}/.cargo/env" ]; then
  . "${HOME}/.cargo/env"
fi

# Pre-startup scripts don't seem to work on Plasma Wayland,
# and therefore the pre-startup script has to be loaded here.
# . "${HOME}/Git/linux-scripts/agx_scripts/startup/agx-user-pre-startup.sh"
if [ -f "${HOME}/.ssh-agent-info" ]; then
  eval "$(<"${HOME}/.ssh-agent-info")" > /dev/null
fi

# (added by local-ai-demo) put nvm's default node version first in PATH
# in every zsh shell (incl. non-interactive); keeps working across nvm switches
# export NVM_DIR="${NVM_DIR:-$HOME/.nvm}"
# [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"
# nvm use --silent default >/dev/null 2>&1 || true
