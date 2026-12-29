#!/usr/bin/env bash
set -euo pipefail
src="${HOME}/Downloads/uwshot-409.jpg"
rofi="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/rofi"
root="${XDG_DATA_HOME:-$HOME/.local/share}/hypr-panorama"
screens=(HDMI-A-1 DP-3 DP-2)
if [[ ${1:-} == --render ]]; then
  dir="${2:?Specify a preview directory}"
  mkdir -p "$dir"
else
  awww query >/dev/null
  for name in "${screens[@]}"; do
    [[ -L "$rofi/.current_wallpaper_$name" ]] || { echo "Missing wallpaper link for $name" >&2; exit 1; }
  done
  mkdir -p "$root"
  dir=$(mktemp -d "$root/ink.XXXXXXXX")
fi
[[ $(magick identify -format '%wx%h' "$src") == 7680x2160 ]] || { echo "Expected the original 7680x2160 JPEG." >&2; exit 1; }
# Align the sun and keep the shoreline visible. Extend only the outer sky and water.
magick "$src" -resize x1700 -crop 5560x1700+484+0 +repage -virtual-pixel Mirror \
  -set option:distort:viewport 5560x1748+0-48 -filter point -distort SRT 0 +repage \
  \( +clone \( +clone -crop 1080x1520+0+0 +repage \)  \( -clone 0 -crop 1080x228+0+1520 +repage -resize 1080x400! \) -delete 0 -append -write "$dir/HDMI-A-1.png" +delete \) \
  \( +clone -crop 2560x1440+1080+80 +repage -write "$dir/DP-3.png" +delete \) \
  -crop 1920x1080+3640+80 +repage "$dir/DP-2.png"
if [[ ${1:-} == --render ]]; then exit 0; fi
for name in "${screens[@]}"; do
  readlink "$rofi/.current_wallpaper_$name" > "$dir/$name.previous"
  awww img -o "$name" --resize no --transition-type none "$dir/$name.png"
done
# The existing Hyprland startup script reads these links on login.
for name in "${screens[@]}"; do
  ln -sfnT "$dir/$name.png" "$rofi/.current_wallpaper_$name"
done
"$(dirname "$0")/SyncLoginWallpaper.sh" || echo "SDDM wallpaper sync failed" >&2
echo "Panorama applied. Images and previous wallpaper paths saved in $dir"
