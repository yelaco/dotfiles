#!/bin/bash
# Device name must match lua/settings.lua.
status_file="${XDG_RUNTIME_DIR:?}/touchpad.status"
enabled=false
if [[ -f "$status_file" && $(cat "$status_file") == false ]]; then enabled=true; fi
if hyprctl eval "hl.device({ name = 'asue1209:00-04f3:319f-touchpad', enabled = $enabled })"; then
    printf '%s' "$enabled" > "$status_file"
    notify-send -u low "Touchpad" "$enabled"
fi
