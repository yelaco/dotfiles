#!/usr/bin/env bash
set -euo pipefail
up=${1:-20}
[[ $up =~ ^(0|[1-9][0-9]{0,2})$ ]] && ((up<=200)) || { echo "Use a lift of 0 to 200 pixels." >&2; exit 1; }
links="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/rofi"
# Use the unshifted left crop from the center screen's original set on every run.
setdir=$(dirname "$(readlink -e "$links/.current_wallpaper_DP-3")")
src="$setdir/HDMI-A-1.png"
[[ ${setdir##*/} == moon-centered.* && -f "$src" ]] || { echo "Apply span-moon-centered.sh first." >&2; exit 1; }
render() {
  magick "$src" -crop "1080x$((1920-up))+0+$up" +repage -gravity NorthWest -background black -extent 1080x1920 "$1"
}
if [[ ${2:-} == --render ]]; then render "${3:?Missing output path}"; exit; fi
awww query >/dev/null
target="$setdir/left-up-$up.png"
if ((up==0)); then target="$src"; else render "$target"; fi
awww img -o HDMI-A-1 --resize no --transition-type none "$target"
ln -sfnT "$target" "$links/.current_wallpaper_HDMI-A-1"
"$(dirname "$0")/SyncLoginWallpaper.sh" HDMI-A-1 || echo "SDDM wallpaper sync failed" >&2
echo "Left wallpaper raised $up pixels from the original."
