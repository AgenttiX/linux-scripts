#!/usr/bin/env zsh

# Fun sudo commands
# With arguments, these run the arguments with sudo.
# Without arguments, these run the previous command of this shell with sudo, like "sudo !!" in bash.
# As with "sudo !!", only the first command of a pipeline or a list is run with sudo,
# and redirections are done as the current user.
#
# The previous command is recorded with a hook instead of being read from the history, since with share_history
# the latest command in the history can be from another terminal, and with hist_ignore_space it can be an older command.
_record_previous_command() {
  # $3 is the command with its aliases expanded, so that e.g. "ll" also works with sudo.
  # When these commands are used without arguments, the previous command is kept, so that they can be repeated.
  [[ "${3}" == (fuck|fucking|please)([[:space:]]|)(([0-9]|)[\;\|\&\<\>$'\n']*|) ]] && return
  typeset -g _PREVIOUS_COMMAND="${3##(fuck|fucking|please) }"
}
autoload -Uz add-zsh-hook
add-zsh-hook preexec _record_previous_command

function fuck fucking please {
  if (( $# )); then
    sudo "${@}"
  elif (( _RUNNING_PREVIOUS_COMMAND )); then
    # The previous command contains one of these commands, e.g. "foo; please", and would run itself endlessly.
    return 1
  elif [[ -n "${_PREVIOUS_COMMAND}" ]]; then
    # This is also visible in the functions called by eval.
    local _RUNNING_PREVIOUS_COMMAND=1
    print -u2 -r -- "sudo ${_PREVIOUS_COMMAND}"
    eval "sudo ${_PREVIOUS_COMMAND}"
  else
    echo "${0}: no previous command in this shell" >&2
    return 1
  fi
}
if (( $+functions[compdef] )); then
  compdef fuck=sudo fucking=sudo please=sudo
fi
