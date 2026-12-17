# Shell options, history behavior, and pager helpers.

shopt -s histappend
shopt -s checkwinsize
shopt -s cmdhist
shopt -s lithist
shopt -s globstar 2>/dev/null || true

export HISTCONTROL="ignoreboth"
export HISTSIZE=100000
export HISTFILESIZE=500000
export HISTTIMEFORMAT=$'\033[0;34m[%F %T]\033[0m '

# Make less more friendly for non-text input files.
if [[ -x /usr/bin/lesspipe ]]; then
  eval "$(SHELL=/bin/sh lesspipe)"
fi
