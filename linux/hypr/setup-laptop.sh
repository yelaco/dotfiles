#!/usr/bin/env bash
# Run on the destination after copying this folder to ~/.config/hypr.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
case "${1:---check}" in
  --laptop)
    cp -p UserConfigs/machine-profile UserConfigs/machine-profile.before-setup
    printf 'laptop\n' > UserConfigs/machine-profile
    find scripts UserScripts -type f -name '*.sh' -exec chmod u+x {} +
    echo 'Laptop display mode selected. Desktop monitor files were preserved.'
    ;;
  --check) ;;
  *) echo "Usage: $0 [--check|--laptop]" >&2; exit 2 ;;
esac
missing=0
for cmd in Hyprland hyprctl kitty rofi waybar swaync hypridle hyprlock jq wl-copy wl-paste cliphist brightnessctl wpctl pamixer playerctl grim slurp swappy notify-send nm-applet thunar xdg-open; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    printf 'Missing command: %s\n' "$cmd"
    missing=1
  fi
done
if ! command -v awww >/dev/null && ! command -v swww >/dev/null; then
  echo 'Missing wallpaper backend: install awww or swww (including its daemon).'
  missing=1
fi
for cmd in wallust qs wlogout yazi nvim; do
  command -v "$cmd" >/dev/null || printf 'Optional feature command missing: %s\n' "$cmd"
done
if command -v Hyprland >/dev/null; then
  Hyprland --version | head -n 2
  echo 'This configuration requires the Lua API used by Hyprland 0.57.1.'
  Hyprland --verify-config -c "$PWD/hyprland.lua" || missing=1
fi
if ((missing)); then
  echo 'Install missing dependencies, then rerun --check.'
  exit 1
fi
echo 'Dependency and configuration checks passed. Log into a Hyprland session.'
