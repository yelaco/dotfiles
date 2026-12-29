# AGENTS.md — Agent-Based Installation & Maintenance Playbook

Instructions for AI coding agents installing, verifying, or modifying `yelaco/dotfiles` on a new or existing machine.

## 1. Repository Map

| Path | Purpose | Managed by `bash/install.sh`? |
| --- | --- | --- |
| [`bash/`](bash/README.md) | Unified, modular Bash config (`bashrc`, `bash_profile`, `bash_logout`, `blerc`, `completions/`, `conf.d/*.bash`), [`bash/install.sh`](bash/install.sh), and [`bash/update.sh`](bash/update.sh) | Yes (`$HOME` symlinks) |
| `config/starship/` | Starship prompt config (`starship.toml`, Catppuccin Mocha) | Yes (`~/.config/starship`) |
| `config/eza/` | `eza` Catppuccin Mocha theme (`theme.yml`) | Yes (`~/.config/eza`) |
| `config/kitty/` | Kitty terminal config, Catppuccin Mocha theme, Which-Key, session/window pickers, and alias browser kittens | Yes (`~/.config/kitty`) |
| `config/nvim/` | LazyVim / Neovim config + `kitty-navigation.lua` | Yes (`~/.config/nvim`) |
| `config/*` (others) | Additional app configs (`alacritty`, `foot`, `opencode`, `sddm`, `spicetify`, `vimiumc`, `yazi`, `zathura`, `zed`) | No (manual copy/link only if requested) |
| [`linux/hypr/`](linux/hypr/PORTABILITY.md) | Hyprland 0.57.1 Lua desktop config (see `linux/hypr/PORTABILITY.md`) | Selective links with `--hypr` |
| `macos/` | macOS Zsh setup (`.zshrc`, `.zshenv`, `.zsh/`) | No |

> **Deprecated / Removed:** `tmux` and `synth-shell` are intentionally **not** used. Kitty manages tabs/splits/sessions directly (with seamless `Ctrl+Shift+H/J/K/L` navigation into Neovim), while `eza`, `bash/conf.d/10-options.bash`, and `bash/conf.d/50-aliases.bash` replace `synth-shell`. Do **not** re-introduce `tmux` auto-attach or `synth-shell` unless explicitly asked.

## 2. Forked Plugin Repositories

All community Bash plugins are forked under `yelaco` and wired automatically by `bash/install.sh`:

- **Awesome Bash Aliases**: `https://github.com/yelaco/Awesome-Bash-Aliases.git`
  - Local path: `~/.awesome-bash-alias`
  - Upstream remote: `https://github.com/ctrlaltvikas/Awesome-Bash-Aliases.git`
- **ble.sh (Bash Line Editor)**: `https://github.com/yelaco/ble.sh.git`
  - Checked in `/usr/share/blesh/ble.sh`, `~/.local/share/blesh/ble.sh`, `/usr/local/share/blesh/ble.sh`
  - If absent, `bash/install.sh` clones into `${XDG_CACHE_HOME:-$HOME/.cache}/ble.sh-src` and builds to `~/.local` (`PREFIX="$HOME/.local"`)
  - Upstream remote: `https://github.com/akinomyoga/ble.sh.git`

## 3. Deterministic Installation Procedure

Follow these steps in order when asked to set up dotfiles on a machine:

### Step 1: Detect Environment

Inspect the host before running the installer:

```bash
cat /etc/os-release 2>/dev/null || uname -s
test -n "${WSL_DISTRO_NAME:-}" || test -r /proc/sys/fs/binfmt_misc/WSLInterop && echo "WSL=1"
command -v pacman apt-get dnf brew sudo git
```

Decide flags:
- **Linux desktop (with GUI / Kitty)**: run without `--headless`.
- **Headless Linux / SSH server / container** (no GUI): pass `--headless` so `kitty` binary is not required (configs are still linked).
- **WSL**: `install.sh` auto-detects WSL and skips requiring `kitty` automatically.

### Step 2: Pre-Flight Drift Check on Existing `~/.config`

Before replacing existing directories with symlinks, inspect whether the target machine has live local edits not yet saved in `~/dotfiles/config/`:

```bash
for d in starship eza kitty nvim; do
  target="${XDG_CONFIG_HOME:-$HOME/.config}/$d"
  if [ -d "$target" ] && [ ! -L "$target" ]; then
    echo "=== Drift check: $target ==="
    diff -rq -x __pycache__ -x sessions "$target" "$HOME/dotfiles/config/$d" || true
  fi
done
```

If non-trivial local modifications exist in an unlinked `$target`, surface them to the user or merge them into `~/dotfiles/config/$d` **before** running `install.sh`. (`install.sh` also backs up replaced files/dirs to `~/.local/state/bash-dotfiles-backup/<timestamp>/`, never deleting them.)

### Step 3: Preview with `--dry-run`

Always preview first:

```bash
cd ~/dotfiles
./bash/install.sh --dry-run          # or: ./bash/install.sh --headless --dry-run
```

Confirm which tools, plugins, and symlinks will be installed or backed up.

### Step 4: Execute the 4-Phase Installer

Run the strict installer (Phases: `1. Required Tools` → `2. Required Plugins` → `3. Symlinks` → `4. Verification`):

```bash
cd ~/dotfiles
./bash/install.sh                    # or: ./bash/install.sh --headless
```

**Distro recovery notes (if Phase 1 fails on older distros):**
- On Debian/Ubuntu where `starship`, `eza`, or `fastfetch` may be missing from default `apt` repos:
  - Install `starship` via the official installer or Cargo, `eza` via its official apt repo (`deb.gierens.de`), and `fastfetch` via GitHub release `.deb` or PPA; then re-run `./bash/install.sh`.
- If `ble.sh` is not packaged on the distro, Phase 1 also requires `make` and `gawk` to compile `yelaco/ble.sh` from source.
- If non-interactive `sudo` prompts fail in an agent terminal without TTY password entry, report the exact `sudo <pkg-mgr> install ...` command to the user to run, then re-run `./bash/install.sh`.

### Step 5: Verify End-to-End

1. Run the built-in strict check (must exit `0` and print `All checks passed.`):

   ```bash
   ~/dotfiles/bash/install.sh --check          # or --headless --check
   ```

2. Run a clean interactive Bash smoke test:

   ```bash
   env -i HOME="$HOME" USER="${USER:-$(id -un)}" TERM=xterm-256color PATH=/usr/local/bin:/usr/bin \
     bash -ic 'alias ls vim gst; echo "HISTSIZE=$HISTSIZE EZA_CONFIG_DIR=$EZA_CONFIG_DIR STARSHIP_CONFIG=$STARSHIP_CONFIG"; dupes=$(echo "$PATH" | tr : "\n" | sort | uniq -d); echo "DUPES=$dupes"'
   ```

   Expected:
   - `ls` aliases to `eza ...`
   - `vim` aliases to `nvim`
   - `gst` aliases to `git status`
   - `HISTSIZE=100000`
   - `EZA_CONFIG_DIR` points to `~/.config/eza` (or `~/dotfiles/config/eza`)
   - `DUPES=` (empty — no duplicate `PATH` entries)

3. If inside a running Kitty session, remind the user to reload Kitty with `Ctrl+A` then `r`, and note:
   - `Ctrl+A` → `?` opens the shortcut cheat sheet (Tab `5` = interactive **Aliases** browser)
   - `Ctrl+A` → `a` opens the standalone alias picker

## 4. Hard Guardrails for Agents

- **Never read, print, commit, or overwrite secrets**: leave `~/.apikeyrc` untouched and untracked.
- **Never overwrite or commit machine-local overrides**: `~/.bash_env.local`, `~/.bash_profile.local`, `~/.bashrc.local`, and `~/.bash_aliases` live outside the repo.
- **Never delete backups**: do not remove `~/.local/state/bash-dotfiles-backup/` without explicit user permission.
- **Do not bypass the strict 4-phase flow**: do not pass `--links-only` as a shortcut unless the user explicitly asks for links only (e.g. offline mode).
- **Preserve `ble.sh` load order in `bash/bashrc`**: `source .../ble.sh --noattach` must stay immediately after the interactive guard at the top, and `[[ ! ${BLE_VERSION-} ]] || ble-attach` must stay on the very last line.
- **Kitty kitten convention**: Kitty executes kittens without `__file__` in globals. Any kitten loading sibling files must resolve paths via `kitty.constants.config_dir` first, with `__file__` only as an optional fallback.
- **Never `git push` automatically**: leave repo changes clean for user review unless explicitly asked to commit/push.

## 5. Agent Update Playbook

Follow this inspect-then-apply workflow whenever the user asks to update dotfiles, forked plugins, themes, Neovim plugins, or CLI tools:

1. **Preview first (`--dry-run`)**:

   ```bash
   cd ~/dotfiles
   ./bash/update.sh --dry-run --all    # add --headless on servers without Kitty
   ```

   Report which scopes have updates available before making changes.

2. **Apply requested updates**:
   - Safe non-sudo default (`--dotfiles`, `--forks`, `--plugins`, `--theme`):

     ```bash
     ./bash/update.sh
     ```

   - Full update including Neovim plugins (`+Lazy! sync`) and OS packages (`--all`):

     ```bash
     ./bash/update.sh --all              # or pass --headless on servers
     ```

   - Individual scopes can be combined as needed: `--dotfiles`, `--forks`, `--plugins`, `--theme`, `--nvim`, `--tools`.

3. **Handle diverged GitHub forks safely**:
   - `update.sh --forks` uses non-destructive `gh repo sync` (never `--force`).
   - If a fork (`yelaco/Awesome-Bash-Aliases` or `yelaco/ble.sh`) has diverged from upstream, do **not** force-sync. Inspect the commits first:

     ```bash
     git -C ~/.awesome-bash-alias fetch upstream
     git -C ~/.awesome-bash-alias log --oneline HEAD..upstream/master
     ```

     Ask the user whether to merge, rebase, or force-reset before proceeding.

4. **Arch Linux upgrade rule**:
   - On Arch (`pacman`), `--tools` always runs a full `sudo pacman -Syu` — never perform partial upgrades (`pacman -Sy <pkg>`).

5. **Post-update verification & lockfile review**:
   - Confirm `./bash/install.sh --check` exits `0` (`All checks passed.`).
   - Run the interactive Bash smoke test from Section 3 Step 5.
   - Review `git -C ~/dotfiles diff` for any updated tracked files (e.g., `config/nvim/lazy-lock.json` or `config/eza/theme.yml`), summarize what changed, and ask or wait for user approval before committing or pushing.
