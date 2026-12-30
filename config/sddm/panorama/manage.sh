#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
hypr="$HOME/.config/hypr"
state="${XDG_STATE_HOME:-$HOME/.local/state}/sddm-panorama"
theme=/usr/share/sddm/themes/simple_sddm_2
conf=/etc/sddm.conf.d/90-panorama.conf
hook=/etc/sddm-panorama-Xsetup
main=/etc/sddm.conf
backup=/var/backups/yelaco-sddm-panorama
sync="$hypr/scripts/SyncLoginWallpaper.sh"
outputs=(HDMI-A-1 DP-3 DP-2)
fail() { echo "SDDM: $*" >&2; exit 1; }

desktop() {
    local profile
    profile=$(cat "$hypr/UserConfigs/machine-profile" 2>/dev/null || echo auto)
    case "$profile" in
        laptop) return 1 ;;
        desktop) return 0 ;;
        auto) ;;
        *) return 1 ;;
    esac
    # Avoid enabling fixed desktop placement on a docked laptop.
    for panel in /sys/class/drm/card*-{eDP,LVDS,DSI}-*/status; do
        [[ ! -e "$panel" ]] || return 1
    done
    case "$(cat /sys/class/dmi/id/chassis_type 2>/dev/null || :)" in
        8|9|10|11|14|30|31|32) return 1 ;;
    esac
    local card panel
    for card in /sys/class/drm/card*-DP-3; do
        card=${card%-DP-3}
        if grep -aqF PA278QV "$card-DP-3/edid" 2>/dev/null &&
           grep -aqF 'Odyssey G40B' "$card-DP-2/edid" 2>/dev/null &&
           grep -aqF 241G "$card-HDMI-A-1/edid" 2>/dev/null; then
            return 0
        fi
    done
    return 1
}

# Only seed the portable defaults. Keep real per-monitor selections and overrides.
seed() {
    local out link
    local identity="$hypr/UserConfigs/desktop-machine-id"
    if [[ $(cat "$hypr/UserConfigs/machine-profile" 2>/dev/null || echo auto) == auto ]] &&
       ! cmp -s /etc/machine-id "$identity"; then
        # Record the recognized desktop locally so auto mode still works after reinstall.
        mkdir -p "$hypr/UserConfigs"
        if [[ -e "$identity" || -L "$identity" ]]; then
            cp -a "$identity" "$state/desktop-machine-id.$(date +%s)"
        fi
        install -m600 /etc/machine-id "$identity"
    fi
    for out in "${outputs[@]}"; do
        link="$hypr/rofi/.current_wallpaper_$out"
        if [[ ! -e "$link" && ! -L "$link" ]] ||
           [[ $(readlink "$link" || :) == ../assets/default-wallpaper.jpg ]]; then
            install -Dm644 "theme/Backgrounds/panorama-$out.png" "$state/seed/$out.png"
            ln -sfnT "$state/seed/$out.png" "$link"
        fi
    done
}

legacy() {
    # Recognize the exact pre-panorama backup from the original manual setup.
    local original=a1fcc735b5acdb0fddbce2a6f375b506755e2b61b7d3b4ca850b12a0aeedcf11
    [[ -f "$theme/Main.qml.before-panorama" ]] &&
        [[ $(sha256sum "$theme/Main.qml.before-panorama") == "$original "* ]] &&
        cmp -s <(head -n2 panorama.conf) "$conf" &&
        grep -qx 'Current=simple_sddm_2' "$main"
}

verify_system() {
    cmp -s Xsetup "$hook" && [[ -x "$hook" ]] && verify_theme
}

verify_theme() {
    local file
    cmp -s panorama.conf "$conf" || legacy || return 1
    for file in theme/{Main.qml,theme.conf,metadata.desktop,Assets/*,Components/*}; do
        diff -qZB "$file" "$theme/${file#theme/}" >/dev/null 2>&1 || return 1
    done
    for file in "${outputs[@]}"; do
        [[ -s "$theme/Backgrounds/panorama-$file.png" ]] || return 1
    done
}

preflight() {
    local tool
    for tool in sddm-greeter-qt6 magick file flock; do
        command -v "$tool" >/dev/null || fail "missing $tool"
    done
    if [[ -f "$main" ]] && grep -Eq '^[[:space:]]*Current[[:space:]]*=' "$main" &&
       ! grep -qx 'Current=simple_sddm_2' "$main"; then
        fail "$main explicitly selects another theme. Preserve or remove that override before opting in."
    fi
    if [[ -f "$main" ]] && grep -Eq '^[[:space:]]*(DisplayCommand|ThemeDir)[[:space:]]*=|^[[:space:]]*DisplayServer[[:space:]]*=[[:space:]]*wayland' "$main"; then
        fail "Conflicting X11 or theme override in $main"
    fi
    if verify_system; then return; fi
    if managed_layout; then return; fi
    [[ ! -e "$backup" && ! -e "$conf" && ! -e "$hook" ]] ||
        fail "Existing system configuration differs. Check the theme, hook and drop-in before installing."
}

managed_layout() {
    # Accept only known versions of the managed display hook.
    local old=0d950e66dbd1f709efb670376e89419e1f4ebe0497bbe49e01660a3bc162b410
    local previous=9984568c4379bbc43cf2d5cab5ac3144be199bc2185cffddad0be76fb492f38f
    [[ -f "$state/enabled" && -f "$hook" ]] || return 1
    local digest
    digest=$(sha256sum "$hook")
    { cmp -s Xsetup "$hook" || [[ $digest == "$old "* || $digest == "$previous "* ]]; } &&
        { cmp -s panorama.conf "$conf" || cmp -s <(head -n2 panorama.conf) "$conf"; }
}

install_system() {
    if verify_system; then
        echo "OK       Existing panorama installation"
        return
    fi
    if managed_layout && verify_theme; then
        # A layout-only fix must leave the login theme and synced crops intact.
        local prior
        prior=$(sudo mktemp /etc/sddm-panorama-Xsetup.before.XXXXXXXX)
        sudo cp -p "$hook" "$prior"
        echo "Previous layout saved in $prior"
        sudo install -m755 Xsetup "$hook"
        verify_system || fail 'Could not verify the updated display hook'
        return
    fi
    # Stage the replacement before moving the old theme. Restore on a failed switch.
    local stage saved
    saved="$backup/theme"
    if managed_layout && [[ -d "$backup" ]]; then
        saved="$backup/replaced-$(date +%s)"
    fi
    sudo install -d -m755 "${theme%/*}"
    stage=$(sudo mktemp -d "${theme}.stage.XXXXXXXX")
    sudo cp -R -- theme/. "$stage/"
    sudo chmod 755 "$stage"
    sudo chown "$(id -u):$(id -g)" "$stage/Backgrounds"
    if [[ ! -d "$backup" ]]; then
        sudo install -d -m755 "$backup"
        if [[ -f "$hook" ]]; then sudo cp -p "$hook" "$backup/Xsetup"; fi
        if [[ -f "$conf" ]]; then sudo cp -p "$conf" "$backup/panorama.conf"; fi
    fi
    if [[ -e "$theme" || -L "$theme" ]]; then
        sudo mv -T "$theme" "$saved"
    fi
    if ! sudo mv -T "$stage" "$theme"; then
        if [[ -e "$saved" || -L "$saved" ]]; then sudo mv -T "$saved" "$theme"; fi
        fail 'Could not activate staged theme'
    fi
    if ! sudo install -m755 Xsetup "$hook" || ! sudo install -Dm644 panorama.conf "$conf"; then
        sudo mv -T "$theme" "$stage"
        if [[ -e "$saved" || -L "$saved" ]]; then sudo mv -T "$saved" "$theme"; fi
        if [[ ! -e "$conf" && -f "$hook" ]]; then sudo unlink "$hook"; fi
        fail 'Could not install login layout. Previous theme restored.'
    fi
}

undo() {
    verify_system || fail "System files changed. Refusing to overwrite them."
    if legacy; then
        sudo -v
        cp -p "$theme/Main.qml.before-panorama" "$theme/Main.qml"
        sudo unlink "$conf"
        sudo unlink "$hook"
    else
        [[ -d "$backup" ]] || fail "Missing system backup"
        sudo -v
        sudo unlink "$conf"
        sudo unlink "$hook"
        sudo mv -T "$theme" "$backup/retired"
        if [[ -e "$backup/theme" || -L "$backup/theme" ]]; then
            sudo mv -T "$backup/theme" "$theme"
        fi
        if [[ -f "$backup/Xsetup" ]]; then sudo cp -p "$backup/Xsetup" "$hook"; fi
        if [[ -f "$backup/panorama.conf" ]]; then sudo cp -p "$backup/panorama.conf" "$conf"; fi
        sudo mv -T "$backup" "$backup.$(date +%s)"
    fi
    if [[ -f "$state/enabled" ]]; then unlink "$state/enabled"; fi
    echo "Restored previous SDDM setup. The desktop session was left running."
}

case ${1:-check} in
    detect) desktop; exit ;;
    undo) undo; exit ;;
    sync) exec "$sync" ;;
esac
if ! desktop; then
    echo "SKIP     SDDM panorama (portable or unrecognized display layout)"
    exit 0
fi
case ${1:-check} in
    plan)
        preflight
        echo "SDDM     Three-monitor panorama, center login, per-output wallpaper sync"
        if ! verify_system; then
            if managed_layout && verify_theme; then
                echo "SYSTEM   Back up and replace only the SDDM display hook via sudo"
            else
                echo "SYSTEM   Back up theme and install X11 setup and drop-in via sudo"
            fi
        fi
        ;;
    install)
        preflight
        install_system
        mkdir -p "$state"
        seed
        touch "$state/enabled"
        "$sync"
        ;;
    check)
        preflight
        verify_system || fail 'Theme or X11 setup is missing'
        [[ -x "$sync" && -f "$state/enabled" ]] || fail 'Wallpaper sync is disabled'
        for out in "${outputs[@]}"; do
            [[ -f "$hypr/rofi/.current_wallpaper_$out" ]] || fail "Missing wallpaper for $out"
        done
        echo "OK       SDDM panorama and wallpaper sync"
        ;;
    *) fail 'Expected detect, plan, install, sync, check or undo' ;;
esac
