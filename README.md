# my-dotfiles

Personal cross-platform dotfiles for Linux, WSL, and macOS, designed for both one-command human setup and agent-driven installation.

## Repository Layout

- [`AGENTS.md`](AGENTS.md) — Step-by-step installation, drift-check, and verification playbook for AI coding agents
- [`bash/`](bash/README.md) — Unified, modular Bash configuration (`bashrc`, `bash_profile`, `bash_logout`, `blerc`, `completions/`, `conf.d/*.bash`), [`bash/install.sh`](bash/install.sh), and [`bash/update.sh`](bash/update.sh)
- `config/` — Shared XDG app configs:
  - **Linked by `bash/install.sh`**: `starship`, `eza` (Catppuccin Mocha), `kitty` (custom kittens + Catppuccin Mocha), `nvim` (LazyVim + Kitty navigation)
  - [SDDM panorama](config/sddm/panorama/README.md) with `./bash/install.sh --sddm`
  - **Additional configs**: `alacritty`, `foot`, `opencode`, `spicetify`, `vimiumc`, `yazi`, `zathura`, `zed`
- `linux/` — Linux desktop configs ([`linux/hypr/PORTABILITY.md`](linux/hypr/PORTABILITY.md))
- `wsl/` — WSL-specific extras
- `macos/` — macOS Zsh setup (`.zshrc`, `.zshenv`, `.zsh/`)

## Quick Start (Human)

```bash
git clone https://github.com/yelaco/dotfiles ~/dotfiles
cd ~/dotfiles
./bash/install.sh --dry-run   # preview all 4 phases
./bash/install.sh             # run strict 4-phase setup
./bash/install.sh --check     # verify tools, plugins, symlinks, and syntax
```

On headless Linux servers or SSH boxes without a GUI, pass `--headless`:

```bash
./bash/install.sh --headless
```

### Installer Flags

| Flag | Behavior |
| --- | --- |
| *(default)* | Runs all 4 phases: required tools → required forked plugins → symlinks → verification |
| `--headless` | Skips requiring the `kitty` binary (still symlinks configs) |
| `--links-only` | Only creates/updates `$HOME` and `~/.config` symlinks (offline-safe) |
| `--update` | Fast-forward pulls clean plugin forks and rebuilds user-installed `ble.sh` |
| `--dry-run` | Previews planned actions without installing or modifying files |
| `--check` | Strictly verifies tools, plugin remotes, all 9 symlinks, `bash -n`, and key configs |
| `--uninstall` | Removes symlinks managed by this repo (preserves plugins and backups) |

## Agent-Based Installation

Point your coding agent (Antigravity, Claude Code, Codex, etc.) at [`AGENTS.md`](AGENTS.md):

> Clone `https://github.com/yelaco/dotfiles` to `~/dotfiles` and follow `AGENTS.md` to inspect this machine, install dependencies, link configs, and verify the setup.

## Updating (Human & Agent)

Use [`bash/update.sh`](bash/update.sh) to preview and apply updates safely:

```bash
cd ~/dotfiles
./bash/update.sh --dry-run --all   # preview updates across all scopes
./bash/update.sh                   # safe non-sudo: --dotfiles --forks --plugins --theme
./bash/update.sh --all             # full update (+ --nvim and --tools)
```

To let a coding agent handle updates and verify everything for you:

> In `~/dotfiles`, follow Section 5 of `AGENTS.md`: run `./bash/update.sh --dry-run --all`, report what can be updated, apply the updates, verify with `./bash/install.sh --check`, and show `git diff` before committing anything.

## What `bash/install.sh` Manages

1. **Required CLI tools** (auto-installed via `pacman`, `apt-get`, `dnf`, or `brew`; aborts if missing):
   `git`, `starship`, `eza`, `neovim`, `fastfetch`, `kitty` (desktop Linux only), plus `make` and `gawk` if `ble.sh` must be built from source.
2. **Required forked plugins**:
   - [`yelaco/Awesome-Bash-Aliases`](https://github.com/yelaco/Awesome-Bash-Aliases) → `~/.awesome-bash-alias` (`upstream`: `ctrlaltvikas/Awesome-Bash-Aliases`)
   - [`yelaco/ble.sh`](https://github.com/yelaco/ble.sh) → built to `~/.local/share/blesh` when not already installed (`upstream`: `akinomyoga/ble.sh`)
3. **Symlinks**:
   - `$HOME`: `~/.bashrc`, `~/.bash_profile`, `~/.bash_logout`, `~/.blerc`, `~/.bash_completion`
   - `~/.config`: `starship`, `eza`, `kitty`, `nvim`

## Kitty Highlights

- `Ctrl+A` → `?` — Shortcut cheat sheet with Tab `5` (**Aliases** browser to filter, inspect, and insert live Bash aliases)
- `Ctrl+A` → `a` — Direct standalone shell alias picker (`Enter` inserts alias, `Ctrl+E` inserts expanded command)
- `Ctrl+A` → `Space` — Which-Key menu
- `Ctrl+Shift+H/J/K/L` — Seamless navigation across Kitty splits and Neovim panes

## Machine-Local Overrides & Backups

- **Untracked local files** (never committed): `~/.apikeyrc`, `~/.bash_env.local`, `~/.bash_profile.local`, `~/.bashrc.local`, `~/.bash_aliases`
- **Automatic backups**: Replaced files or directories are moved to `${XDG_STATE_HOME:-$HOME/.local/state}/bash-dotfiles-backup/<timestamp>/`

See [`bash/README.md`](bash/README.md) for feature toggles (`BASH_FASTFETCH`, `BASH_ENABLE_AWESOME_ALIASES`, `AWESOME_ALIAS_SKIP`) and syncing forks with `upstream`.
