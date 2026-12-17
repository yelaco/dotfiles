# Core aliases (respecting plugin overrides where already defined).

if command -v dircolors >/dev/null 2>&1; then
  if [[ -r "$HOME/.dircolors" ]]; then
    eval "$(dircolors -b "$HOME/.dircolors")"
  else
    eval "$(dircolors -b)"
  fi

  alias grep >/dev/null 2>&1 || alias grep='grep --color=auto'
  alias fgrep >/dev/null 2>&1 || alias fgrep='fgrep --color=auto'
  alias egrep >/dev/null 2>&1 || alias egrep='egrep --color=auto'
fi

if command -v eza >/dev/null 2>&1; then
  alias ls='eza --icons=auto --group-directories-first'
  alias l='eza -l --icons=auto --group-directories-first --git'
  alias ll='eza -lh --icons=auto --group-directories-first --git'
  alias la='eza -la --icons=auto --group-directories-first --git'
  alias lla='eza -lah --icons=auto --group-directories-first --git'
  alias lt='eza --tree --level=2 --icons=auto --group-directories-first'
  alias lta='eza --tree --level=2 -a --icons=auto --group-directories-first'
  alias oldls='\ls --color=auto'
else
  command -v dircolors >/dev/null 2>&1 && { alias ls >/dev/null 2>&1 || alias ls='ls --color=auto'; }
  alias ll >/dev/null 2>&1 || alias ll='ls -alF'
  alias la >/dev/null 2>&1 || alias la='ls -A'
  alias l >/dev/null 2>&1 || alias l='ls -CF'
fi

if command -v notify-send >/dev/null 2>&1; then
  alias alert='notify-send --urgency=low -i "$([ $? = 0 ] && echo terminal || echo error)" "$(history|tail -n1|sed -e '\''s/^\s*[0-9]\+\s*//;s/[;&|]\s*alert$//'\'')"'
fi

if command -v nvim >/dev/null 2>&1; then
  alias vim="nvim"
  alias vi="nvim"
  alias v="nvim"
  alias oldvim="\vim"
fi

# System & navigation helpers (folded from synth-shell/alias.sh).
command -v pacman >/dev/null 2>&1 && alias pacman='\pacman --color=auto'
command -v tree >/dev/null 2>&1 && alias tree='\tree --dirsfirst -C'
command -v dmesg >/dev/null 2>&1 && alias dmesg='\dmesg --color=auto --reltime --human --nopager --decode'
command -v free >/dev/null 2>&1 && alias free='\free -mht'

if command -v sudo >/dev/null 2>&1; then
  alias sudo='\sudo '
  [[ -n "${PS1:-}" ]] && complete -cf sudo
fi

take() {
  mkdir -p -- "$1" && cd -P -- "$1"
}
