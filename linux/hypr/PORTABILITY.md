For a checkout managed by the dotfiles installer, preview with
`./bash/install.sh --hypr --dry-run` from the repository root. Review local
edits before running `./bash/install.sh --hypr`. Check with
`./bash/install.sh --hypr --check`. A missing `~/.config/hypr` is seeded from
this directory. An existing installation should already contain the full tree.

The installer links the Lua entry point and modules, scripts, idle and lock
configs, Waybar layouts, styles and modules, Rofi themes and Wallust templates.
Wallpaper links, generated colors, theme selectors, machine profile, monitor
and workspace settings stay local. The portable lock config is the default.
An existing lock config matching `hyprlock-desktop.conf` retains that variant,
which requires DP-3 for controls. Switch to the portable `hyprlock.conf`
before moving that setup to a machine without DP-3.

For a standalone installation, copy the entire folder, including hidden files and symlinks, to `~/.config/hypr`
on the laptop. Back up any existing destination folder first. Use the standard
`~/.config` location: several inherited scripts still require it.

This config uses the **Hyprland 0.57.1 Lua API**. An older compositor that reads
only Hyprlang cannot load it. The laptop also needs a working Wayland graphics
driver and a Hyprland login session provided by its Linux distribution.

On the laptop, run:

```bash
cd ~/.config/hypr
bash setup-laptop.sh --laptop
```

The script selects automatic display detection, restores script permissions,
reports missing commands, and validates the config. It does not install packages.
Install the reported dependencies with your distribution's package manager and
rerun `bash setup-laptop.sh --check`. Command names may differ from package names.
Use a Wayland-capable Rofi, PipeWire/WirePlumber for sound, NetworkManager for the
network applet, and a Polkit authentication agent supported by `scripts/Polkit.sh`.
Install JetBrainsMono Nerd Font, Victor Mono, and the Bibata Modern Ice cursor
for the intended appearance. Optional commands enable their corresponding
features: wallust (palette generation), qs/Quickshell (overview), wlogout (power
menu), yazi (terminal files), and nvim (editor). Spotify, Asus controls, weather,
and music helpers additionally require their own apps/services; they are not
needed to start the desktop.

Then log into Hyprland. Super+Return opens Kitty, Super+D opens Rofi,
Super+E opens Thunar, and Super+W selects wallpaper. The current wallpaper,
notification styling, power menu, and Quickshell overview are bundled locally.
Put additional wallpapers in `~/Pictures/wallpapers`.

`UserConfigs/machine-profile` accepts `auto`, `laptop`, or `desktop`.
In auto mode only the original machine (identified by `/etc/machine-id`) uses
the saved three-monitor arrangement. Other machines use preferred resolutions,
automatic positioning, scale 1, and unpinned workspaces. Laptop mode forces this
behavior even when moving a disk image with the same machine ID. Desktop mode
uses the original monitor and workspace files. To adjust HiDPI scaling, edit the
portable monitor rule in `lua/monitors.lua`; monitor/profile tools that write
`monitors.conf` apply only in desktop mode.

Application defaults live in `UserConfigs/user_defaults.lua`; some explicit
custom keybindings in `lua/keybinds.lua` also name applications directly.
No laptop lid-close action is configured. Locking uses hypridle and hyprlock;
verify your distribution's PAM support for hyprlock before relying on it.

Checks on the source machine verify configuration parsing, not laptop graphics,
brightness hardware, authentication, or suspend. Run `hyprctl configerrors`
after logging in on the laptop to check the live session.
