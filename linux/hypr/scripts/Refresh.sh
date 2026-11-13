#!/bin/bash
# Reload the restored bar and notification theme without restarting unrelated shells.
scripts_dir="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts"
pkill -x rofi 2>/dev/null || true
"$scripts_dir/WaybarStartup.sh" --restart
if command -v swaync-client >/dev/null 2>&1; then
    swaync-client -R >/dev/null 2>&1 || true
    swaync-client -rs >/dev/null 2>&1 || true
fi
