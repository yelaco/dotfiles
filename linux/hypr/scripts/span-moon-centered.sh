#!/usr/bin/env bash
set -euo pipefail
src="${HOME}/Downloads/uwshot-4445.jpg"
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
  dir=$(mktemp -d "$root/moon-centered.XXXXXXXX")
fi
[[ $(magick identify -format '%wx%h' "$src") == 7680x2160 ]] || { echo "Expected the original 7680x2160 JPEG." >&2; exit 1; }
# DP-2 covers 544 x 303 mm vs 597 x 336 mm on DP-3. Both centers sit at y=800.
# Sample the corresponding area in middle-screen pixels before downsampling.
magick "$src" -resize x1818 -crop 5973x1709+491+109 +repage \
  \( +clone -crop 1080x1709+0+0 +repage \( -size 1080x189 gradient:none-black \) -gravity South -compose Over -composite -gravity NorthWest -background black -extent 1080x1920 -write "$dir/HDMI-A-1.png" +delete \) \
  \( +clone -crop 2560x1440+1080+80 +repage -write "$dir/DP-3.png" +delete \) \
  -crop 2333x1298+3640+151 +repage -filter Lanczos -resize 1920x1080! "$dir/DP-2.png"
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
