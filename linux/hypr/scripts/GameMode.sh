#!/bin/bash
# Reload restores the user's configured appearance when leaving game mode.
if [[ $(hyprctl -j getoption animations:enabled | jq -r '.int') == 1 ]]; then
    hyprctl eval 'hl.config({ ["animations.enabled"] = false, ["decoration.shadow.enabled"] = false, ["decoration.blur.enabled"] = false, ["general.gaps_in"] = 0, ["general.gaps_out"] = 0, ["general.border_size"] = 1, ["decoration.rounding"] = 0 }); hl.window_rule({ name = "game-mode-opacity", match = { class = ".*" }, opacity = "1 override 1 override 1 override" })'
    notify-send -u low "Game mode enabled"
else
    hyprctl reload
    notify-send -u low "Game mode disabled"
fi
