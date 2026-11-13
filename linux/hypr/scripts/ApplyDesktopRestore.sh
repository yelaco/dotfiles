#!/bin/bash
# Apply restored desktop components from a terminal inside the Hyprland session.
if ! hyprctl reload config-only; then
    printf 'Run this script from a terminal in your Hyprland session.\n' >&2
    exit 1
fi
scripts_dir="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts"
"$scripts_dir/WallpaperDaemon.sh" > /tmp/hypr-wallpaper-startup.log 2>&1 &
"$scripts_dir/Refresh.sh"
hyprctl configerrors
