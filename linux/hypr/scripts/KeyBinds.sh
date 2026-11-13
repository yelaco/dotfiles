#!/bin/bash
# /* ---- 💫 https://github.com/JaKooLit 💫 ---- */  ##
# searchable enabled keybinds using rofi

# kill yad to not interfere with this binds
pkill yad || true

# check if rofi is already running
if pidof rofi > /dev/null; then
  pkill rofi
fi

# Show the active Lua bindings, including custom edits.
rofi_theme="$HOME/.config/hypr/rofi/config-keybinds.rasi"
rg '^hl\.bind' "$HOME/.config/hypr/lua/keybinds.lua" |
    rofi -dmenu -i -config "$rofi_theme" -mesg 'Keybindings (display only)'
