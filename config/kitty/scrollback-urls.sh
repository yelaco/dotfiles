#!/usr/bin/env bash

# Kitty pipes the active pane's plain-text scrollback into this overlay.
[[ -t 0 ]] && exit 0
url_pattern="https?://[^[:space:]<>\"']+"
url=$(
  rg --no-config --only-matching --color=never "$url_pattern" |
    awk '!seen[$0]++' |
    fzf --no-multi --exit-0 --layout=reverse --border=rounded \
      --border-label=' Scrollback URLs ' --header='Ctrl+P/N  Navigate  ·  Enter  Open  ·  Esc  Close' \
      --color='border:#585b70,label:#89b4fa,pointer:#89b4fa,hl:#89b4fa,header:#a6adc8' \
      --prompt='Find URL> '
) || exit 0

[[ -n $url ]] && xdg-open "$url"
