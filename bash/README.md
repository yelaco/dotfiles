# Modular Bash Configuration

Unified, portable Bash configuration for Linux and WSL, tracked in `dotfiles/bash/` and symlinked into `$HOME`.

## Layout

```text
bash/
├── bash_profile         # Login shell entrypoint (~/.bash_profile)
├── bashrc               # Interactive shell entrypoint (~/.bashrc)
├── bash_logout          # Login exit hook (~/.bash_logout)
├── blerc                # ble.sh vi-mode cursor & keybindings (~/.blerc)
├── completions/         # Extra bash completion scripts (~/.bash_completion)
├── conf.d/              # Numbered modular configuration snippets
│   ├── 00-env.bash      # PATH helpers, WSLg detection, toolchains, EDITOR
│   ├── 10-options.bash  # shopt flags, history sizing/format, lesspipe
│   ├── 20-prompt.bash   # Starship prompt with fallback PS1
│   ├── 30-completions.bash
│   ├── 40-plugins.bash  # awesome-bash-alias integration
│   ├── 50-aliases.bash  # dircolors, ls/grep fallbacks, alert, nvim & system aliases
│   ├── 60-input.bash    # vi mode, stty/readline keyseq timeout
│   └── 90-startup.bash  # fastfetch startup hook
├── install.sh           # Strict 4-phase installer, checker, uninstaller
└── update.sh            # Safe updater for dotfiles, forks, plugins, theme, nvim, tools
```

## Quick Bootstrap

```bash
cd ~/dotfiles
./bash/install.sh --dry-run    # preview all 4 phases
./bash/install.sh              # 1. tools -> 2. plugins -> 3. symlinks -> 4. verify
./bash/install.sh --headless   # same, without requiring kitty on headless servers
./bash/install.sh --links-only # only symlink $HOME and ~/.config (offline-safe)
./bash/install.sh --update     # pull clean fork updates and rebuild user ble.sh
./bash/install.sh --check      # strict verification of tools, plugins, and symlinks
./bash/install.sh --uninstall  # remove symlinks managed by this repo
```

`install.sh` enforces a strict gated flow: it installs/verifies all required tools (`git`, `starship`, `eza`, `nvim`, `fastfetch`, and `kitty` on non-headless/non-WSL hosts) and forked plugins (`yelaco/Awesome-Bash-Aliases`, `yelaco/ble.sh`) **first**—aborting if anything is missing—before symlinking `$HOME` Bash files and `~/.config/{starship,eza,kitty,nvim}`. Existing files or directories replaced during install are backed up into `${XDG_STATE_HOME:-$HOME/.local/state}/bash-dotfiles-backup/<timestamp>/`.

### Optional Hyprland links

Run `./bash/install.sh --hypr --dry-run`, then `./bash/install.sh --hypr` and
`./bash/install.sh --hypr --check`. This includes the normal Bash and app setup.
The flag requires the standard `~/.config` path and does not install desktop
packages. See [Hyprland portability](../linux/hypr/PORTABILITY.md) for details.
Without the flag, existing Hyprland links are left alone, including on uninstall.
`--uninstall --hypr` removes **all** managed links including Bash and apps.
It does not restore backups.

### Optional SDDM panorama

Use `./bash/install.sh --sddm` for the full setup including Hyprland and
the calibrated three-display login screen. See the
[installation and rollback guide](../config/sddm/panorama/README.md).
The regular installer and `--hypr` leave SDDM alone.

## Updating

```bash
cd ~/dotfiles
./bash/update.sh --dry-run --all   # preview all available updates
./bash/update.sh                   # safe non-sudo: --dotfiles --forks --plugins --theme
./bash/update.sh --all             # full update (+ --nvim and --tools)
```

Scope flags can also be run individually (`--dotfiles`, `--forks`, `--plugins`, `--theme`, `--nvim`, `--tools`), with optional `--headless` and `--no-check`.

## Machine-Local Overrides (Untracked)

These files live in `$HOME` outside the repo and are loaded automatically if present:

- `~/.bash_env.local` — early environment variables and feature flags (loaded in `00-env.bash` for both login and interactive shells)
- `~/.bash_profile.local` — login-shell-only overrides
- `~/.apikeyrc` — API keys and secrets (never committed)
- `~/.bash_aliases` — personal ad-hoc aliases
- `~/.bashrc.local` — interactive overrides and startup toggles (loaded right before `90-startup.bash`)

## Feature Toggles

Set any of these in `~/.bash_env.local` or `~/.bashrc.local`:

| Variable | Default | Effect |
| --- | --- | --- |
| `BASH_FASTFETCH` | `1` | Set to `0` to skip `fastfetch` on interactive TTY startup |
| `BASH_ENABLE_AWESOME_ALIASES` | `1` | Set to `0` to disable `~/.awesome-bash-alias/aliases.sh` |
| `AWESOME_ALIAS_SKIP` | *(unset)* | Comma-separated `awesome-bash-alias` modules to skip (e.g. `"k8s,docker"`) |

## Required Tools & Plugins

`install.sh` requires these before finishing and symlinks `~/.config/{starship,eza,kitty,nvim}` after they are ready:

- `git`
- `ble.sh` (`yelaco/ble.sh`, checked in `/usr/share/blesh/ble.sh`, `~/.local/share/blesh/ble.sh`, `/usr/local/share/blesh/ble.sh`; `install.sh` builds from fork if missing)
- `starship` (uses `~/.config/starship/starship.toml`)
- `nvim` (sets `EDITOR`/`VISUAL` and `v`/`vi`/`vim` aliases; uses `~/.config/nvim`)
- `eza` (sets `ls`/`l`/`ll`/`la`/`lla`/`lt`/`lta` aliases; uses `~/.config/eza/theme.yml` Catppuccin Mocha)
- `fastfetch`
- `kitty` (required on Linux desktop; skipped with `--headless` or on WSL)
- `~/.awesome-bash-alias` (`yelaco/Awesome-Bash-Aliases`, cloned/wired automatically by `install.sh`)

### Syncing Forks with Upstream

`install.sh` configures `origin` to your forks and `upstream` to the original repositories (`ctrlaltvikas/Awesome-Bash-Aliases` and `akinomyoga/ble.sh`). To pull upstream changes into your fork:

```bash
git -C ~/.awesome-bash-alias fetch upstream
git -C ~/.awesome-bash-alias merge --ff-only upstream/master
git -C ~/.awesome-bash-alias push origin master
```
