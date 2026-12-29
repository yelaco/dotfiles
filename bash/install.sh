#!/usr/bin/env bash
set -euo pipefail

resolve_dir() {
  local src="$1" dir
  while [[ -L "$src" ]]; do
    dir="$(cd -P -- "$(dirname -- "$src")" && pwd)"
    src="$(readlink "$src")"
    [[ "$src" == /* ]] || src="$dir/$src"
  done
  cd -P -- "$(dirname -- "$src")" && pwd
}

SCRIPT_DIR="$(resolve_dir "${BASH_SOURCE[0]}")"
REPO_DIR="$(cd -P -- "$SCRIPT_DIR/.." && pwd)"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
BACKUP_ROOT="${XDG_STATE_HOME:-$HOME/.local/state}/bash-dotfiles-backup"
BACKUP_DIR=""
PANORAMA="$REPO_DIR/config/sddm/panorama/manage.sh"

AWESOME_ALIAS_REPO="${AWESOME_ALIAS_REPO:-https://github.com/yelaco/Awesome-Bash-Aliases.git}"
AWESOME_ALIAS_UPSTREAM="https://github.com/ctrlaltvikas/Awesome-Bash-Aliases.git"
AWESOME_ALIAS_DIR="$HOME/.awesome-bash-alias"

BLESH_REPO="${BLESH_REPO:-https://github.com/yelaco/ble.sh.git}"
BLESH_UPSTREAM="https://github.com/akinomyoga/ble.sh.git"
BLESH_PREFIX="$HOME/.local"
BLESH_CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/ble.sh-src"

LINKS=(
  ".bashrc:bashrc"
  ".bash_profile:bash_profile"
  ".bash_logout:bash_logout"
  ".blerc:blerc"
  ".bash_completion:completions"
)

CONFIG_LINKS=(
  "starship:config/starship"
  "eza:config/eza"
  "kitty:config/kitty"
  "nvim:config/nvim"
)

# Keep generated palettes, wallpaper links, selectors and display settings local.
configure_hypr_links() {
  local root="$CONFIG_HOME/hypr" src="$REPO_DIR/linux/hypr" path
  local lock=hyprlock.conf
  local paths=(
    hyprland.lua lua scripts UserScripts hypridle.conf
    waybar/configs waybar/style waybar/TopDefault waybar/Modules
    waybar/ModulesCustom waybar/ModulesGroups waybar/ModulesVertical
    waybar/ModulesWorkspaces rofi/themes wallust/templates
  )

  if [[ "$CONFIG_HOME" != "$HOME/.config" ]]; then
    echo "ERROR: Hyprland scripts require ~/.config/hypr" >&2
    return 1
  fi
  for path in "$root" "$root"/{waybar,rofi,wallust}; do
    if [[ -L "$path" || ( -e "$path" && ! -d "$path" ) ]]; then
      echo "ERROR: expected a local directory at $path" >&2
      return 1
    fi
  done

  # Select the calibrated lock screen only when the desktop layout is known.
  if (( panorama )) || { (( ! sddm )) && [[ -f "$root/hyprlock.conf" ]] &&
      cmp -s "$root/hyprlock.conf" "$src/hyprlock-desktop.conf"; }; then
    lock=hyprlock-desktop.conf
  fi
  for path in "${paths[@]}"; do
    CONFIG_LINKS+=("hypr/$path:linux/hypr/$path")
  done
  CONFIG_LINKS+=("hypr/hyprlock.conf:linux/hypr/$lock")
}

usage() {
  cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Strict 4-phase dotfiles installer from $SCRIPT_DIR:
  1. Ensure all required CLI tools are installed (auto-installs or aborts)
  2. Ensure required forked Bash plugins are installed
  3. Symlink \$HOME Bash files and ~/.config/{starship,eza,kitty,nvim}
  4. Run strict verification checks

Options:
  (default)     Run all 4 phases strictly
  --hypr        Include selective ~/.config/hypr links (install, check, uninstall)
  --sddm        Include Hyprland and desktop SDDM panorama (install/check)
  --headless    Do not require kitty binary (still symlinks configs)
  --links-only  Only install/update \$HOME and ~/.config symlinks
  --plugins-only Install or update the forked Bash plugins only
  --update      Pull clean fork updates for plugins and rebuild user ble.sh
  --dry-run     Print planned actions without modifying files or installing
  --check       Verify required tools, plugins, symlinks, syntax, and configs
  --uninstall   Remove symlinks pointing into $REPO_DIR
  -h, --help    Show this help message
EOF
}

is_wsl() {
  [[ -n "${WSL_DISTRO_NAME:-}" || -r /proc/sys/fs/binfmt_misc/WSLInterop ]]
}

normalize_git_url() {
  local url="${1%/}"
  url="${url%.git}"
  printf '%s\n' "${url,,}"
}

ensure_backup_dir() {
  if [[ -z "$BACKUP_DIR" ]]; then
    BACKUP_DIR="$BACKUP_ROOT/$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$BACKUP_DIR"
  fi
}

find_blesh() {
  local p
  for p in /usr/share/blesh/ble.sh "$HOME/.local/share/blesh/ble.sh" /usr/local/share/blesh/ble.sh; do
    if [[ -r "$p" ]]; then
      printf '%s\n' "$p"
      return 0
    fi
  done
  return 0
}

required_tools_list() {
  local headless="$1"
  local tools=(git starship eza nvim fastfetch)
  if [[ "$headless" -eq 0 ]] && ! is_wsl; then
    tools+=(kitty)
  fi
  if [[ -z "$(find_blesh)" ]]; then
    tools+=(make gawk)
  fi
  printf '%s\n' "${tools[@]}"
}

pkg_name_for_tool() {
  case "$1" in
  nvim) printf 'neovim\n' ;;
  *) printf '%s\n' "$1" ;;
  esac
}

ensure_required_tools() {
  local dry_run="$1" headless="$2"
  local missing_tools=()
  local missing_pkgs=()
  local brew_cli_pkgs=()
  local need_brew_kitty=0
  local cmd

  echo "== Phase 1: Required Tools =="
  while IFS= read -r cmd; do
    [[ -n "$cmd" ]] || continue
    if command -v "$cmd" >/dev/null 2>&1; then
      echo "OK       $cmd ($(command -v "$cmd"))"
    else
      echo "MISSING  $cmd"
      missing_tools+=("$cmd")
      missing_pkgs+=("$(pkg_name_for_tool "$cmd")")
      if [[ "$cmd" == "kitty" ]]; then
        need_brew_kitty=1
      else
        brew_cli_pkgs+=("$(pkg_name_for_tool "$cmd")")
      fi
    fi
  done < <(required_tools_list "$headless")

  if [[ ${#missing_tools[@]} -eq 0 ]]; then
    return 0
  fi

  if command -v pacman >/dev/null 2>&1; then
    if [[ "$dry_run" -eq 1 ]]; then
      echo "INSTALL  sudo pacman -S --needed ${missing_pkgs[*]}"
      return 0
    fi
    sudo pacman -S --needed "${missing_pkgs[@]}"
  elif command -v apt-get >/dev/null 2>&1; then
    if [[ "$dry_run" -eq 1 ]]; then
      echo "INSTALL  sudo apt-get update && sudo apt-get install -y ${missing_pkgs[*]}"
      return 0
    fi
    sudo apt-get update
    sudo apt-get install -y "${missing_pkgs[@]}"
  elif command -v dnf >/dev/null 2>&1; then
    if [[ "$dry_run" -eq 1 ]]; then
      echo "INSTALL  sudo dnf install -y ${missing_pkgs[*]}"
      return 0
    fi
    sudo dnf install -y "${missing_pkgs[@]}"
  elif command -v brew >/dev/null 2>&1; then
    if [[ "$dry_run" -eq 1 ]]; then
      [[ ${#brew_cli_pkgs[@]} -gt 0 ]] && echo "INSTALL  brew install ${brew_cli_pkgs[*]}"
      [[ "$need_brew_kitty" -eq 1 ]] && echo "INSTALL  brew install --cask kitty"
      return 0
    fi
    [[ ${#brew_cli_pkgs[@]} -gt 0 ]] && brew install "${brew_cli_pkgs[@]}"
    [[ "$need_brew_kitty" -eq 1 ]] && brew install --cask kitty
  else
    echo "ERROR: missing required tools (${missing_tools[*]}) and no supported package manager found." >&2
    return 1
  fi

  local still_missing=()
  for cmd in "${missing_tools[@]}"; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
      still_missing+=("$cmd")
    fi
  done
  if [[ ${#still_missing[@]} -gt 0 ]]; then
    echo "ERROR: required tools still missing after install: ${still_missing[*]}" >&2
    return 1
  fi
}

ensure_remote() {
  local repo_dir="$1" remote_name="$2" target_url="$3" dry_run="$4"
  local current_url=""
  current_url="$(git -C "$repo_dir" remote get-url "$remote_name" 2>/dev/null || true)"

  if [[ -n "$current_url" && "$(normalize_git_url "$current_url")" == "$(normalize_git_url "$target_url")" ]]; then
    return 1
  fi

  if [[ "$dry_run" -eq 1 ]]; then
    if [[ -z "$current_url" ]]; then
      echo "REMOTE   $repo_dir: add $remote_name -> $target_url"
    else
      echo "REMOTE   $repo_dir: set-url $remote_name $current_url -> $target_url"
    fi
  else
    if [[ -z "$current_url" ]]; then
      git -C "$repo_dir" remote add "$remote_name" "$target_url"
      echo "REMOTE   $repo_dir: added $remote_name -> $target_url"
    else
      git -C "$repo_dir" remote set-url "$remote_name" "$target_url"
      echo "REMOTE   $repo_dir: updated $remote_name -> $target_url"
    fi
  fi
  return 0
}

install_awesome_aliases() {
  local dry_run="$1" update="$2"

  if [[ ! -e "$AWESOME_ALIAS_DIR" && ! -L "$AWESOME_ALIAS_DIR" ]]; then
    if [[ "$dry_run" -eq 1 ]]; then
      echo "CLONE    $AWESOME_ALIAS_REPO -> $AWESOME_ALIAS_DIR"
      echo "REMOTE   $AWESOME_ALIAS_DIR: add upstream -> $AWESOME_ALIAS_UPSTREAM"
      return 0
    fi
    git clone "$AWESOME_ALIAS_REPO" "$AWESOME_ALIAS_DIR"
    git -C "$AWESOME_ALIAS_DIR" remote add upstream "$AWESOME_ALIAS_UPSTREAM"
    echo "CLONE    $AWESOME_ALIAS_DIR -> $AWESOME_ALIAS_REPO"
  elif [[ -d "$AWESOME_ALIAS_DIR/.git" ]]; then
    local changed=0
    ensure_remote "$AWESOME_ALIAS_DIR" upstream "$AWESOME_ALIAS_UPSTREAM" "$dry_run" && changed=1 || true
    ensure_remote "$AWESOME_ALIAS_DIR" origin "$AWESOME_ALIAS_REPO" "$dry_run" && changed=1 || true
    if [[ "$changed" -eq 0 ]]; then
      echo "OK       awesome-bash-alias ($AWESOME_ALIAS_DIR -> $AWESOME_ALIAS_REPO)"
    fi

    if [[ "$update" -eq 1 ]]; then
      if [[ -z "$(git -C "$AWESOME_ALIAS_DIR" status --porcelain)" ]]; then
        if [[ "$dry_run" -eq 1 ]]; then
          echo "UPDATE   git -C $AWESOME_ALIAS_DIR pull --ff-only origin"
        else
          git -C "$AWESOME_ALIAS_DIR" pull --ff-only origin
        fi
      else
        echo "SKIP     $AWESOME_ALIAS_DIR has local changes; skipping pull"
      fi
    fi
  else
    echo "ERROR: $AWESOME_ALIAS_DIR exists and is not a git repository." >&2
    return 1
  fi

  if [[ "$dry_run" -eq 0 && ! -r "$AWESOME_ALIAS_DIR/aliases.sh" ]]; then
    echo "ERROR: $AWESOME_ALIAS_DIR/aliases.sh is missing after plugin setup." >&2
    return 1
  fi
}

install_blesh() {
  local dry_run="$1" update="$2"
  local blesh_path=""
  blesh_path="$(find_blesh)"

  if [[ -n "$blesh_path" ]] && [[ "$update" -eq 0 || "$blesh_path" != "$HOME/.local/share/blesh/ble.sh" ]]; then
    echo "OK       ble.sh ($blesh_path)"
    return 0
  fi

  if [[ "$dry_run" -eq 1 ]]; then
    if [[ -d "$BLESH_CACHE_DIR/.git" ]]; then
      echo "UPDATE   $BLESH_CACHE_DIR ($BLESH_REPO)"
    else
      echo "CLONE    $BLESH_REPO -> $BLESH_CACHE_DIR"
    fi
    echo "INSTALL  make -C $BLESH_CACHE_DIR install PREFIX=$BLESH_PREFIX"
    return 0
  fi

  if [[ -d "$BLESH_CACHE_DIR/.git" ]]; then
    ensure_remote "$BLESH_CACHE_DIR" upstream "$BLESH_UPSTREAM" 0 || true
    ensure_remote "$BLESH_CACHE_DIR" origin "$BLESH_REPO" 0 || true
    git -C "$BLESH_CACHE_DIR" pull --ff-only origin
    git -C "$BLESH_CACHE_DIR" submodule update --init --recursive --depth 1
  else
    mkdir -p "$(dirname "$BLESH_CACHE_DIR")"
    git clone --recursive --depth 1 --shallow-submodules "$BLESH_REPO" "$BLESH_CACHE_DIR"
    git -C "$BLESH_CACHE_DIR" remote add upstream "$BLESH_UPSTREAM"
  fi
  make -C "$BLESH_CACHE_DIR" install PREFIX="$BLESH_PREFIX"

  if [[ -z "$(find_blesh)" ]]; then
    echo "ERROR: ble.sh was not found after build/install." >&2
    return 1
  fi
  echo "INSTALL  ble.sh -> $HOME/.local/share/blesh/ble.sh"
}

ensure_required_plugins() {
  local dry_run="$1" update="$2"
  echo ""
  echo "== Phase 2: Required Plugins =="
  install_awesome_aliases "$dry_run" "$update"
  install_blesh "$dry_run" "$update"
}

link_entry() {
  local target_path="$1" source_path="$2" backup_rel="$3" dry_run="$4"
  local current_target=""

  if [[ ! -e "$source_path" ]]; then
    echo "ERROR: missing source path $source_path" >&2
    return 1
  fi

  if [[ -L "$target_path" ]]; then
    current_target="$(readlink "$target_path")"
    if [[ "$current_target" == "$source_path" ]]; then
      echo "OK       $target_path -> $source_path"
      return 0
    fi
  fi

  if [[ -e "$target_path" || -L "$target_path" ]]; then
    if [[ "$dry_run" -eq 1 ]]; then
      echo "BACKUP   $target_path -> $BACKUP_ROOT/<timestamp>/$backup_rel"
    else
      ensure_backup_dir
      mkdir -p "$(dirname "$BACKUP_DIR/$backup_rel")"
      mv "$target_path" "$BACKUP_DIR/$backup_rel"
      echo "BACKUP   $target_path -> $BACKUP_DIR/$backup_rel"
    fi
  fi

  if [[ "$dry_run" -eq 1 ]]; then
    echo "LINK     $target_path -> $source_path"
  else
    ln -s "$source_path" "$target_path"
    echo "LINK     $target_path -> $source_path"
  fi
}

install_all_links() {
  local dry_run="$1"
  local entry target_name source_rel

  echo ""
  echo "== Phase 3: Symlinks =="
  for entry in "${LINKS[@]}"; do
    target_name="${entry%%:*}"
    source_rel="${entry#*:}"
    link_entry "$HOME/$target_name" "$SCRIPT_DIR/$source_rel" "$target_name" "$dry_run"
  done

  if [[ "$dry_run" -eq 0 ]]; then
    mkdir -p "$CONFIG_HOME"
  elif [[ ! -d "$CONFIG_HOME" ]]; then
    echo "MKDIR    $CONFIG_HOME"
  fi

  if (( hypr )); then
    if [[ ! -d "$CONFIG_HOME/hypr" ]]; then
      echo "COPY     $REPO_DIR/linux/hypr -> $CONFIG_HOME/hypr (initial local defaults)"
      if (( ! dry_run )); then
        cp -a "$REPO_DIR/linux/hypr" "$CONFIG_HOME/hypr"
      fi
    fi
    if (( ! dry_run )); then
      mkdir -p "$CONFIG_HOME/hypr"/{waybar,rofi,wallust}
    fi
  fi

  for entry in "${CONFIG_LINKS[@]}"; do
    target_name="${entry%%:*}"
    source_rel="${entry#*:}"
    link_entry "$CONFIG_HOME/$target_name" "$REPO_DIR/$source_rel" "config/$target_name" "$dry_run"
  done

  if [[ -n "$BACKUP_DIR" ]]; then
    echo "Backups saved in: $BACKUP_DIR"
  fi
}

unlink_matching() {
  local target_path="$1" expected_prefix="$2"
  local current_target=""

  if [[ -L "$target_path" ]]; then
    current_target="$(readlink "$target_path")"
    if [[ "$current_target" == "$expected_prefix"* ]]; then
      if (( dry_run )); then
        echo "UNLINK   $target_path -> $current_target"
        return 0
      fi
      rm "$target_path"
      echo "REMOVED  $target_path (was -> $current_target)"
    else
      echo "SKIP     $target_path points elsewhere ($current_target)"
    fi
  elif [[ -e "$target_path" ]]; then
    echo "SKIP     $target_path is not a symlink"
  else
    echo "ABSENT   $target_path"
  fi
}

uninstall_links() {
  local entry target_name
  for entry in "${LINKS[@]}"; do
    target_name="${entry%%:*}"
    unlink_matching "$HOME/$target_name" "$SCRIPT_DIR/"
  done
  for entry in "${CONFIG_LINKS[@]}"; do
    target_name="${entry%%:*}"
    if [[ "$target_name" == hypr/* ]]; then
      unlink_matching "$CONFIG_HOME/$target_name" "$REPO_DIR/linux/hypr/"
    else
      unlink_matching "$CONFIG_HOME/$target_name" "$REPO_DIR/config/"
    fi
  done
}

verify_symlink() {
  local target_path="$1" source_path="$2"
  local current_target=""
  if [[ -L "$target_path" ]]; then
    current_target="$(readlink "$target_path")"
    if [[ "$current_target" == "$source_path" && -e "$target_path" ]]; then
      echo "OK       $target_path -> $source_path"
      return 0
    fi
    echo "FAIL     $target_path -> $current_target (expected $source_path)" >&2
    return 1
  elif [[ -e "$target_path" ]]; then
    echo "FAIL     $target_path exists but is not a symlink" >&2
    return 1
  else
    echo "FAIL     $target_path is missing" >&2
    return 1
  fi
}

check_setup() {
  local headless="$1"
  local failures=0
  local entry target_name source_rel cmd script_file cfg_file

  echo ""
  echo "== Phase 4: Verification =="
  echo "-- Required Tools --"
  while IFS= read -r cmd; do
    [[ -n "$cmd" ]] || continue
    if command -v "$cmd" >/dev/null 2>&1; then
      echo "OK       $cmd ($(command -v "$cmd"))"
    else
      echo "FAIL     $cmd is missing" >&2
      failures=$((failures + 1))
    fi
  done < <(required_tools_list "$headless")

  echo ""
  echo "-- Required Plugins --"
  local blesh_found=""
  blesh_found="$(find_blesh)"
  if [[ -n "$blesh_found" ]]; then
    echo "OK       ble.sh ($blesh_found)"
  else
    echo "FAIL     ble.sh is missing" >&2
    failures=$((failures + 1))
  fi

  if [[ -d "$AWESOME_ALIAS_DIR/.git" && -r "$AWESOME_ALIAS_DIR/aliases.sh" ]]; then
    local origin_url=""
    origin_url="$(git -C "$AWESOME_ALIAS_DIR" remote get-url origin 2>/dev/null || true)"
    if [[ -n "$origin_url" && "$(normalize_git_url "$origin_url")" == "$(normalize_git_url "$AWESOME_ALIAS_REPO")" ]]; then
      echo "OK       awesome-bash-alias ($AWESOME_ALIAS_DIR -> $origin_url)"
    else
      echo "FAIL     awesome-bash-alias origin is '$origin_url' (expected '$AWESOME_ALIAS_REPO')" >&2
      failures=$((failures + 1))
    fi
  else
    echo "FAIL     awesome-bash-alias missing or not a git clone at $AWESOME_ALIAS_DIR" >&2
    failures=$((failures + 1))
  fi

  echo ""
  echo "-- Symlinks --"
  for entry in "${LINKS[@]}"; do
    target_name="${entry%%:*}"
    source_rel="${entry#*:}"
    verify_symlink "$HOME/$target_name" "$SCRIPT_DIR/$source_rel" || failures=$((failures + 1))
  done
  for entry in "${CONFIG_LINKS[@]}"; do
    target_name="${entry%%:*}"
    source_rel="${entry#*:}"
    verify_symlink "$CONFIG_HOME/$target_name" "$REPO_DIR/$source_rel" || failures=$((failures + 1))
  done

  echo ""
  echo "-- Syntax & Key Configs --"
  for script_file in \
    "$SCRIPT_DIR/bashrc" \
    "$SCRIPT_DIR/bash_profile" \
    "$SCRIPT_DIR/bash_logout" \
    "$SCRIPT_DIR/blerc" \
    "$SCRIPT_DIR/install.sh" \
    "$SCRIPT_DIR/update.sh" \
    "$SCRIPT_DIR/conf.d/"*.bash; do
    if bash -n "$script_file"; then
      echo "OK       bash -n $script_file"
    else
      echo "FAIL     bash -n $script_file" >&2
      failures=$((failures + 1))
    fi
  done

  for cfg_file in \
    "$CONFIG_HOME/starship/starship.toml" \
    "$CONFIG_HOME/eza/theme.yml" \
    "$CONFIG_HOME/kitty/kitty.conf" \
    "$CONFIG_HOME/nvim/init.vim" \
    "$CONFIG_HOME/nvim/lua/init.lua"; do
    if [[ -r "$cfg_file" ]]; then
      echo "OK       $cfg_file"
    else
      echo "FAIL     missing $cfg_file" >&2
      failures=$((failures + 1))
    fi
  done

  echo ""
  if (( sddm )); then
    "$PANORAMA" check || failures=$((failures + 1))
  fi
  echo "-- Optional Secrets --"
  if [[ -r "$HOME/.apikeyrc" ]]; then
    echo "FOUND    ~/.apikeyrc"
  else
    echo "MISSING  ~/.apikeyrc (untracked machine secrets)"
  fi

  if [[ "$failures" -gt 0 ]]; then
    echo ""
    echo "Verification failed with $failures error(s)." >&2
    return 1
  fi
  echo ""
  echo "All checks passed."
}

main() {
  local mode="install"
  local dry_run=0
  local links_only=0
  local update=0
  local headless=0 hypr=0 sddm=0 panorama=0

  while [[ $# -gt 0 ]]; do
    case "$1" in
    --dry-run)
      dry_run=1
      ;;
    --links-only)
      links_only=1
      ;;
    --update)
      update=1
      ;;
    --sddm)
      sddm=1
      ;;
    --hypr)
      hypr=1
      ;;
    --headless)
      headless=1
      ;;
    --plugins-only)
      mode="plugins"
      ;;
    --check)
      mode="check"
      ;;
    --uninstall)
      mode="uninstall"
      ;;
    -h | --help)
      usage
      return 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      return 2
      ;;
    esac
    shift
  done

  if (( sddm )); then
    if [[ "$mode" != install && "$mode" != check ]] || (( links_only || headless )); then
      echo "Use --sddm for a full desktop install or check. To roll back only SDDM, run $PANORAMA undo." >&2
      return 2
    fi
    hypr=1
    if "$PANORAMA" detect; then
      panorama=1
    fi
    if [[ "$mode" == install ]]; then "$PANORAMA" plan; fi
  fi

  if (( hypr )) && [[ "$mode" != plugins ]]; then
    configure_hypr_links
    if [[ "$mode" == install ]]; then
      local entry
      for entry in "${CONFIG_LINKS[@]}"; do
        if [[ ! -e "$REPO_DIR/${entry#*:}" ]]; then
          echo "ERROR: missing source path $REPO_DIR/${entry#*:}" >&2
          return 1
        fi
      done
    fi
  fi

  case "$mode" in
  install)
    if [[ "$links_only" -eq 0 ]]; then
      ensure_required_tools "$dry_run" "$headless"
      ensure_required_plugins "$dry_run" "$update"
    fi
    install_all_links "$dry_run"
    if (( panorama && ! dry_run )); then "$PANORAMA" install; fi
    if [[ "$links_only" -eq 0 && "$dry_run" -eq 0 ]]; then
      check_setup "$headless"
    fi
    ;;
  plugins)
    ensure_required_plugins "$dry_run" "$update"
    ;;
  uninstall)
    uninstall_links
    ;;
  check)
    check_setup "$headless"
    ;;
  esac
}

main "$@"
