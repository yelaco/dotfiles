#!/usr/bin/env bash
# Called after the per-output links change. Never run ImageMagick as root.
set -euo pipefail
state="${XDG_STATE_HOME:-$HOME/.local/state}/sddm-panorama"
[[ -f "$state/enabled" ]] || exit 0
rofi="$HOME/.config/hypr/rofi"
dest=/usr/share/sddm/themes/simple_sddm_2/Backgrounds
[[ $(cat "$HOME/.config/hypr/UserConfigs/machine-profile" 2>/dev/null || :) != laptop ]] || exit 0
exec 9>"$state/sync.lock"
flock 9
tmp=
trap 'if [[ -n "$tmp" && -f "$tmp" ]]; then unlink "$tmp"; fi' EXIT
for output in HDMI-A-1 DP-3 DP-2; do
    [[ -z ${1:-} || "$1" == "$output" ]] || continue
    src=$(readlink -e "$rofi/.current_wallpaper_$output") || continue
    [[ -f "$src" ]] || continue
    target="$dest/panorama-$output.png"
    if cmp -s "$src" "$target"; then continue; fi
    mime=$(file -b --mime-type -- "$src")
    case "$mime" in
        image/png|image/jpeg|image/webp|image/avif|image/gif|image/bmp) ;;
        *) echo "Skipping unsupported login wallpaper for $output" >&2; continue ;;
    esac
    tmp=$(mktemp "$dest/.panorama-$output.XXXXXXXX")
    case "$mime" in
        image/png) cp -- "$src" "$tmp" ;;
        *) magick "${src}[0]" -auto-orient -strip "PNG:$tmp" ;;
    esac
    magick identify -ping "$tmp" >/dev/null
    chmod 644 "$tmp"
    mv -fT "$tmp" "$target"
    tmp=
done
