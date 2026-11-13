Hyprland 0.57.1 migration

The main configuration is now hyprland.lua, with editable modules in lua/.
hyprland.conf is a Lua compatibility entry point for explicit older launch commands.

- lua/settings.lua: keyboard, touchpad, gestures, general settings.
- lua/decorations.lua: borders, blur, opacity; reads wallust's existing color output.
- lua/rules.lua: application tags, window rules, layer rules.
- lua/keybinds.lua: all default, laptop, and custom keybindings; default terminal is kitty.
- lua/startup.lua: environment variables and startup commands.
- UserConfigs/user_defaults.lua: editor, terminal, file manager and search defaults.
- lua/monitors.lua: reads monitors.conf, workspaces.conf, and LaptopDisplay.conf
  so nwg-displays and existing monitor profiles can continue to write these files.
- lua/animations.lua: reads UserConfigs/UserAnimations.conf so the existing animation
  picker and presets continue to work.

Other UserConfigs/*.conf files and plugins/Plugins.conf are migration references,
not active configuration. The settings menu opens the new Lua modules.
Workspace 1 uses dwindle. The portrait display (DP-2), including workspace 2,
uses the native Lua equal-rows layout from lua/layouts.lua. Every tiled window
gets an equal-height, full-width row. This replaces the old nstack/workspacelayout plugin. Plugin autoload was removed because compatibility
with this Hyprland build has not been verified.
The unsupported XF86AudioPlayPause binding was removed; XF86AudioPlay and
XF86AudioPause still control playback.

Validate:
    Hyprland --verify-config -c ~/.config/hypr/hyprland.lua
Apply from a terminal inside your Hyprland session:
    hyprctl reload
    hyprctl configerrors
Startup commands apply on the next login. Editing imported .conf files directly
requires hyprctl reload; the animation/profile pickers reload automatically.

Original entry points and scripts are in backup-before-lua-20261106-180433/.
The original UserConfigs and other .conf data files were preserved in place.
To undo, restore hyprland.conf, hyprland.lua, and scripts/ from that backup.
The original configuration requires an older Hyprland; restoring it does not make
it compatible with 0.57.1.

Desktop assets restored from ~/Arch-Hyprland/Hyprland-Dots (commit 2112843):
- rofi/: launcher, themes, menu configs, Nerd Font settings and wallust palette.
- waybar/: Hyprland module banks, layouts and styles. Active defaults are
  TOP-Default and Catppuccin-Mocha. The theme/style pickers use these local files.
- wallust/: templates and v3/v4 configs, preserving existing generated Hyprland colors.
- scripts/: awww-compatible wallpapers, correct theme paths and Quickshell overview.
- UserConfigs/kitty-themes/: bundled terminal themes.

The top-level ~/.config/rofi and ~/.config/waybar locations are not needed by
these launchers. Starting plain `waybar` manually still uses the system config;
use scripts/WaybarStartup.sh or scripts/Refresh.sh instead.

Apply this restoration inside the graphical session:
    ~/.config/hypr/scripts/ApplyDesktopRestore.sh

Hyprland's special_scale_factor was removed in favor of a special workspace
rule. Inspect live warnings with `hyprctl deprecated-config` and errors with
`hyprctl configerrors`.

Desktop restore backup: /home/yelaco/.config/hypr/backup-before-desktop-restore-20261106-205528/
Monitors/workspaces were checked byte-for-byte against that backup.
No packages were installed, no login shell was changed, and no source checkout
files were modified. Legacy AGS startup and overview commands were removed;
Super+A now toggles the installed qs-hyprview overview.
