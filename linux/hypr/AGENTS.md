# Working on this Hyprland desktop

This guide covers `~/.config/hypr/` and its subdirectories. Paths below are relative to that directory unless otherwise specified. This is a live desktop. Make focused changes, preserve unrelated customizations, and distinguish saved settings from the running session.

## Before editing

1. Read the relevant files and resolve symlinks. Check for more specific instructions in the target directory. Use the current files over this snapshot or old comments.
2. For display work, compare the saved rules, the live outputs, and the wallpaper links. If the session socket is unavailable, report saved settings as configured, not verified live.
3. Before replacing a file, keep a restorable copy. Record symlink targets separately. Preserve permissions and avoid editing backup trees, generated palettes or old migration files.
4. Work in the actual configuration directory when writable. If it is read-only, stage the change, verify it against a copy, and give one tested installation command using an existing path. Never assume a file is in Downloads. Keep permanent scripts and instructions independent of temporary chat directories.

```bash
cd ~/.config/hypr
cat UserConfigs/machine-profile monitors.conf workspaces.conf
hyprctl -j monitors | jq '.[] | {name,description,width,height,refreshRate,x,y,scale,transform}'
awww query
ls -l rofi/.current_wallpaper_*
```

## Where changes belong

| Task | Active files and entry points |
|---|---|
| Compositor | `hyprland.lua` loads modules from `lua/`. Follow its load order. The old `hyprland.conf` is a migration reference. |
| Apps and startup | `UserConfigs/user_defaults.lua`, `lua/startup.lua`. Check explicit app commands in `lua/keybinds.lua` too. |
| Keys and behavior | `lua/keybinds.lua`, `lua/settings.lua`, `lua/rules.lua`, `lua/layouts.lua`. Follow each binding to its script in `scripts/` or `UserScripts/`. |
| Appearance | `lua/decorations.lua`, `lua/animations.lua`, `wallust/`. Locate the generating template before changing generated colors. |
| Outputs and workspaces | `lua/monitors.lua` reads `monitors.conf`, `UserConfigs/LaptopDisplay.conf` and `workspaces.conf` on the desktop. Check the portrait workspace layout logic here too. |
| Bar and menus | `scripts/WaybarStartup.sh` uses `waybar/config` and `waybar/style.css` here. Their current targets are `waybar/configs/TOP-Default` and `waybar/style/Catppuccin-Mocha.css`. Inspect `rofi/`, `swaync/`, `quickshell/` or `wlogout/` for the corresponding UI. |
| Wallpaper | `scripts/WallpaperDaemon.sh`, `scripts/WallpaperCmd.sh`, `UserScripts/WallpaperSelect.sh`, and the panorama scripts below. |
| Lock and idle | `hyprlock.conf`, `hypridle.conf`, `scripts/LockScreen.sh`. Ctrl+Alt+L requests a session lock. Hypridle launches Hyprlock. |
| Login before the desktop | SDDM is separate. Check `/etc/sddm.conf`, drop-ins, and the active theme under `/usr/share/sddm/themes/`. |

Read `PORTABILITY.md` before changing machine behavior. Profile `auto` uses the saved layout on the original desktop and automatic placement elsewhere. Preserve the portable fallback and avoid copying machine identifiers into reports.

## Desktop calibration

Snapshot from 2026-12-29. All three outputs use scale 1. The numeric rules take precedence over the stale 80-pixel comment in `monitors.conf`.

| Role | Hyprland | Mode | Position | Transform | Default workspace |
|---|---|---|---|---|---|
| Left portrait, 241G | HDMI-A-1 | 1920×1080 @ 144 Hz | 0,0 | 3 | 2 |
| Center primary, ASUS PA278QV | DP-3 | 2560×1440 @ 75 Hz | 1080,40 | 0 | 1 |
| Right, Odyssey G40B | DP-2 | 1920×1080 @ 240 Hz | 3640,220 | 0 | 3 |

- The rotated left screen occupies 1080×1920. The center and right share a vertical center at y=760. For this scale, right y = center y + (1440 − 1080) / 2.
- The left HDMI connection advertised up to 144 Hz at 1080p. Check available modes again after a cable change. Match monitors by model and update connector references across workspaces, wallpaper, lock screen and scripts if names change.
- Adjust monitor coordinates for cursor alignment. Adjust image crops for wallpaper alignment. Keep these changes separate unless both are requested.

## Panorama and lock-screen wallpaper

The preferred desktop is one continuous panorama with the subject on the ASUS. Reuse the actual per-output images for Hyprlock. Each `rofi/.current_wallpaper_<output>` link points to the saved crop under `~/.local/share/hypr-panorama/`. The global and focused links can point to a single crop and are unsuitable for all three screens.

- Current moon preset uses `scripts/span-moon-centered.sh` and the source `~/Downloads/uwshot-4445.jpg`. Verify the source exists before regenerating. The existing PNGs can still be used without it.
- The left wallpaper is raised **45 pixels** from the original crop. Reapplying the centered preset resets the lift. To restore this exact preset, run `scripts/span-moon-centered.sh` followed by `scripts/moon-left.sh 45`. The lift is absolute. Zero restores the unshifted crop.
- The centered script uses image coordinates independent of the current cursor layout. It samples a 2333×1298 area for the right screen before resizing to 1920×1080. This compensates for the physical sizes of the center (597×336 mm) and right (544×303 mm). Preserve this calibration when changing the source. Check both seams and the horizon.
- Older presets include `span-astronaut.sh`, `span-ink.sh` and `span-moon.sh`. Inspect their geometry before reuse. For new panoramas, scale once, crop adjacent regions, then resize each to its output dimensions. Apply with `awww img -o "$output" --resize no --transition-type none "$image"` and update that output's link after success. Preserve previous targets for rollback.

Render the base preset without changing the desktop or saved links:

```bash
preview=$(mktemp -d)
bash scripts/span-moon-centered.sh --render "$preview"
magick identify "$preview"/*.png
```

## Login and lock controls

The user's preference is wallpaper on all screens with controls only on the center display. At the snapshot date, the per-output Hyprlock backgrounds were installed. The main-only controls were still pending. Inspect the active files before changing anything.

- **Hyprlock** — keep one background per output with its own wallpaper link. Scope active labels and input fields to `DP-3` on this desktop. Keep the clock, password field and visual effects. Account for a missing center display or a laptop before pinning controls in a shared config.
- **SDDM** — the current theme is `simple_sddm_2/Main.qml`. Xorg identified the ASUS as `DisplayPort-2`, which corresponds to Hyprland **DP-3**. Verify the mapping in the latest Xorg log. Keep the background visible on every output, hide side-screen controls and their partial blur, and ensure keyboard focus reaches the visible password field. Fall back to visible controls if the target is absent.
- Preserve authentication settings. Avoid restarting SDDM during a session because it ends the desktop session. Test a copied theme in greeter test mode and keep a rollback path before installing. A parser or offscreen check cannot verify physical placement, keyboard focus or authentication.

## Verify and hand off

Run checks relevant to the changed files from `~/.config/hypr`:

```bash
Hyprland --verify-config -c "$PWD/hyprland.lua"
# For each modified Bash script, run bash -n on its path.
# After applying a verified compositor change in a live session:
hyprctl reload
hyprctl configerrors
```

A compositor reload does not restart startup commands. Hyprlock reads its configuration on the next lock. SDDM reads its theme on the next greeter start. Report what changed, which checks passed, what remains unverified, and the exact rollback command for any installed change.
