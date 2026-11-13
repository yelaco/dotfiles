Hyprland 0.57.1 migration

The main configuration is now hyprland.lua, with editable modules in lua/.
hyprland.conf is a Lua compatibility entry point for explicit older launch commands.

- lua/settings.lua: keyboard, touchpad, gestures, general settings.
- lua/decorations.lua: borders, blur, opacity; reads wallust's existing color output.
- lua/rules.lua: application tags, window rules, layer rules.
- lua/keybinds.lua: all default, laptop, and custom keybindings; default terminal is kitty.
- lua/startup.lua: environment variables and startup commands.
- lua/monitors.lua: reads monitors.conf, workspaces.conf, and LaptopDisplay.conf
  so nwg-displays and existing monitor profiles can continue to write these files.
- lua/animations.lua: reads UserConfigs/UserAnimations.conf so the existing animation
  picker and presets continue to work.

Other UserConfigs/*.conf files and plugins/Plugins.conf are migration references,
not active configuration. The settings menu opens the new Lua modules.
Workspace 1 uses dwindle and workspace 2 uses built-in master in place of the old
nstack/workspacelayout plugin. Plugin autoload was removed because compatibility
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
