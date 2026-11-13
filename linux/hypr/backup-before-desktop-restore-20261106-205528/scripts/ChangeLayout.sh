#!/bin/bash
# Toggle the active workspace between Hyprland's built-in layouts.
hyprctl eval 'local ws = hl.get_active_workspace(); if ws then local layout = ws.tiled_layout == "master" and "dwindle" or "master"; hl.workspace_rule({ workspace = tostring(ws.id), layout = layout }) end'
