# Three-monitor login screen

From the dotfiles checkout, run these as the desktop user.

```bash
./bash/install.sh --sddm --dry-run
./bash/install.sh --sddm
./bash/install.sh --sddm --check
```

This runs the full Bash and Hyprland installer. The extra SDDM step needs
an existing X11 SDDM installation with its Qt 6 greeter, Qt Quick Controls,
Qt Multimedia, Qt Virtual Keyboard, ImageMagick, file and flock.
It requests sudo for system files on a fresh installation or repair.
It leaves authentication and running sessions alone. Check placement and
keyboard focus at your next normal login.

## Which machines get the panorama?

With the local Hyprland machine profile set to `auto`, the installer skips
the panorama on laptops, machines with built-in panels and other layouts.
It checks the following models and connectors on a single graphics card.

| Position | Model | Hyprland | Xorg | Hyprland size and origin |
|---|---|---|---|---|
| Left | 241G | HDMI-A-1 | HDMI-A-0 | 1080×1920 at 0,0, rotated right |
| Center | PA278QV | DP-3 | DisplayPort-2 | 2560×1440 at 1080,40 |
| Right | Odyssey G40B | DP-2 | DisplayPort-1 | 1920×1080 at 3640,220 |

After reinstalling the OS, connect all three displays before installing.
Auto detection records the recognized desktop in the local Hyprland
configuration. The repository's monitor and workspace defaults seed fresh
installs. Existing local monitor and workspace files are preserved.
The local `~/.config/hypr/UserConfigs/machine-profile` values `desktop` and
`laptop` explicitly force or skip installation. Use `desktop` only for this
connector mapping. SDDM keeps Xorg’s initial screen positions. The theme
chooses each crop by connector and rotates the left image when Xorg reports
a landscape screen. This keeps the login views separate even when Xorg
enumerates the monitors in a different order from their physical positions. Login controls appear on the center display
with a fallback when it is absent.

## Wallpapers

The bundled moon crops include the 45-pixel left adjustment. They seed the
three wallpaper links if still on the portable defaults. Existing custom
links take precedence. WallpaperSelect, WallpaperEffects, the span scripts
and moon-left update the installed theme from the per-output Hyprlock links.
The greeter uses its own blur and tint. Each synced still image is **visible
before login and readable by other local users**. Videos are skipped.

To sync after changing links outside these scripts, run
`./config/sddm/panorama/manage.sh sync`. To pause sync, rename
`~/.local/state/sddm-panorama/enabled` to `paused`. Rerun the installer to
enable it again. The installed images are separate from the Git checkout.
To save a different set for future restores, review the images first, then
copy the three installed `Backgrounds/panorama-*.png` files from
`/usr/share/sddm/themes/simple_sddm_2/` into `theme/Backgrounds/` here.

## Repair and rollback

Rerun the three installation commands to repair an overwritten theme. The
installer preserves the old theme under `/var/backups/yelaco-sddm-panorama`
on a fresh install. It also recognizes the original manual installation with
its existing Main.qml backup. A conflicting explicit theme or X11 override
in `/etc/sddm.conf` must be resolved separately.

To restore only SDDM and disable sync, run this from the checkout.

```bash
./config/sddm/panorama/manage.sh undo
```

This leaves Hyprland, the lock screen and the wallpaper links intact. It
checks the installed theme and system hooks before rollback. The ordinary
dotfiles uninstall command is separate and removes other managed links.

Theme adapted from [SDDM Astronaut](https://github.com/Keyitdev/sddm-astronaut-theme).
The theme license is in [theme/LICENSE](theme/LICENSE).
