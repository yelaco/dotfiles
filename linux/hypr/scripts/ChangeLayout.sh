#!/bin/bash
# Support both the keyboard toggle and restored Waybar/palette helper commands.
notify=true
if [[ ${1:-} == --no-notify ]]; then notify=false; shift; fi
layout=${1:-toggle}
if [[ $layout == current ]]; then
    hyprctl -j activeworkspace | jq -r '.tiledLayout // .tiled_layout // "dwindle"'
    exit
fi
case "$layout" in
    toggle|next|prev|dwindle|master|scrolling|monocle) ;;
    *) printf 'Unknown layout: %s\n' "$layout" >&2; exit 1 ;;
esac
hyprctl eval "local ws = hl.get_active_workspace(); if ws then local layout = '$layout'; if layout == 'toggle' or layout == 'next' or layout == 'prev' then layout = ws.tiled_layout == 'master' and 'dwindle' or 'master' end; hl.workspace_rule({ workspace = ws.addressable_name, layout = layout }) end"
if [[ $notify == true ]]; then notify-send -u low "Workspace layout changed"; fi
