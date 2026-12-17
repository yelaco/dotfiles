# Prompt configuration (Starship with clean fallback PS1).

export STARSHIP_CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/starship/starship.toml"

if command -v starship >/dev/null 2>&1; then
  eval "$(starship init bash)"
else
  if [[ -z "${debian_chroot:-}" && -r /etc/debian_chroot ]]; then
    debian_chroot="$(< /etc/debian_chroot)"
  fi

  _prompt_color=0
  if [[ -x /usr/bin/tput ]] && tput setaf 1 >/dev/null 2>&1; then
    _prompt_color=1
  else
    case "${TERM:-}" in
    xterm-color | *-256color) _prompt_color=1 ;;
    esac
  fi

  if [[ "$_prompt_color" -eq 1 ]]; then
    PS1='${debian_chroot:+($debian_chroot)}\[\033[01;32m\]\u@\h\[\033[00m\]:\[\033[01;34m\]\w\[\033[00m\]\$ '
  else
    PS1='${debian_chroot:+($debian_chroot)}\u@\h:\w\$ '
  fi
  unset _prompt_color

  case "${TERM:-}" in
  xterm* | rxvt*)
    PS1="\[\e]0;${debian_chroot:+($debian_chroot)}\u@\h: \w\a\]$PS1"
    ;;
  esac
fi
