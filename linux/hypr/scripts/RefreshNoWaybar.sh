#!/bin/bash
# Apply generated colors without stopping the current bar or overview.
hyprctl eval 'dofile(os.getenv("HOME") .. "/.config/hypr/lua/decorations.lua")'
if command -v swaync-client >/dev/null 2>&1; then
    swaync-client -rs >/dev/null 2>&1 || true
fi
