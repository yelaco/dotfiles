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
TMP_DIR=""
cleanup() {
  if [[ -n "${TMP_DIR:-}" && -d "$TMP_DIR" ]]; then
    rm -rf "$TMP_DIR"
  fi
}
trap cleanup EXIT

EZA_THEME_URL="${EZA_THEME_URL:-https://raw.githubusercontent.com/eza-community/eza-themes/main/themes/catppuccin-mocha.yml}"
EZA_THEME_PATH="$REPO_DIR/config/eza/theme.yml"

FORK_SPECS=(
  "yelaco/Awesome-Bash-Aliases:ctrlaltvikas/Awesome-Bash-Aliases"
  "yelaco/ble.sh:akinomyoga/ble.sh"
)

usage() {
  cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Update dotfiles, forked GitHub repos, local plugins, themes, Neovim, and tools.

Scopes (default: --dotfiles --forks --plugins --theme):
  --all         Run all update scopes (including --nvim and --tools)
  --dotfiles    Fast-forward pull the current branch from origin if clean
  --forks       Sync GitHub forks with upstream via gh repo sync (non-force)
  --plugins     Pull clean ~/.awesome-bash-alias and rebuild user ble.sh
  --theme       Check/update eza Catppuccin Mocha theme from eza-themes
  --nvim        Run headless LazyVim plugin sync (+Lazy! sync)
  --tools       Upgrade OS packages via system package manager

Modifiers:
  --dry-run     Preview available updates without modifying files or packages
  --headless    Skip desktop-only Kitty package upgrade and verification
  --no-check    Skip final install.sh --check verification
  -h, --help    Show this help message
EOF
}

is_wsl() {
  [[ -n "${WSL_DISTRO_NAME:-}" || -r /proc/sys/fs/binfmt_misc/WSLInterop ]]
}

update_dotfiles() {
  local dry_run="$1"
  local dirty=""
  echo "== Update: Dotfiles ($REPO_DIR) =="

  dirty="$(git -C "$REPO_DIR" status --porcelain)"
  if [[ "$dry_run" -eq 1 ]]; then
    if [[ -n "$dirty" ]]; then
      echo "DIRTY    $REPO_DIR has uncommitted changes; fast-forward pull would be skipped"
    fi
    local local_sha="" remote_sha="" branch=""
    branch="$(git -C "$REPO_DIR" rev-parse --abbrev-ref HEAD)"
    local_sha="$(git -C "$REPO_DIR" rev-parse HEAD)"
    remote_sha="$(git -C "$REPO_DIR" ls-remote origin "refs/heads/$branch" 2>/dev/null | awk '{print $1}' || true)"
    if [[ -z "$remote_sha" ]]; then
      echo "WARN     Could not resolve origin/$branch"
    elif [[ "$local_sha" == "$remote_sha" ]]; then
      echo "OK       $REPO_DIR ($branch @ ${local_sha:0:7}) matches origin/$branch"
    elif ! git -C "$REPO_DIR" cat-file -e "$remote_sha^{commit}" 2>/dev/null; then
      echo "INFO     origin/$branch differs; fast-forward status requires a fetch"
    elif git -C "$REPO_DIR" merge-base --is-ancestor "$remote_sha" "$local_sha"; then
      echo "OK       $REPO_DIR ($branch) is ahead of origin/$branch"
    elif git -C "$REPO_DIR" merge-base --is-ancestor "$local_sha" "$remote_sha"; then
      echo "UPDATE   $REPO_DIR ($branch): ${local_sha:0:7} -> origin/${remote_sha:0:7}"
    else
      echo "DIVERGED $REPO_DIR ($branch) and origin/$branch; fast-forward unavailable"
    fi
    return 0
  fi

  if [[ -n "$dirty" ]]; then
    echo "SKIP     $REPO_DIR has uncommitted changes; skipping pull"
    return 0
  fi

  local branch=""
  branch="$(git -C "$REPO_DIR" rev-parse --abbrev-ref HEAD)"
  git -C "$REPO_DIR" pull --ff-only origin "$branch"
}

update_forks() {
  local dry_run="$1"
  echo ""
  echo "== Update: GitHub Forks =="

  if ! command -v gh >/dev/null 2>&1; then
    echo "WARN     gh CLI not found; skipping GitHub fork sync"
    return 0
  fi
  if ! gh auth status >/dev/null 2>&1; then
    echo "WARN     gh CLI not authenticated; run 'gh auth login' or skip --forks"
    return 0
  fi

  local spec fork upstream upstream_owner branch info status ahead behind
  for spec in "${FORK_SPECS[@]}"; do
    fork="${spec%%:*}"
    upstream="${spec#*:}"
    upstream_owner="${upstream%%/*}"
    if ! branch="$(gh repo view "$fork" --json defaultBranchRef --jq '.defaultBranchRef.name')"; then
      if [[ "$dry_run" -eq 0 ]]; then return 1; fi
      echo "WARN     Could not check $fork"
      continue
    fi

    if [[ "$dry_run" -eq 1 ]]; then
      if ! info="$(gh api "repos/$fork/compare/${branch}...${upstream_owner}:${branch}" --jq '"\(.status) \(.ahead_by) \(.behind_by)"')"; then
        echo "WARN     Could not compare $fork with $upstream"
        continue
      fi
      read -r status ahead behind <<< "$info"
      case "$status" in
      identical)
        echo "OK       $fork ($branch) is in sync with $upstream"
        ;;
      ahead)
        echo "UPDATE   $fork ($branch) is $ahead commit(s) behind $upstream (fast-forward ready)"
        ;;
      behind)
        echo "OK       $fork ($branch) is $behind commit(s) ahead of $upstream (upstream has 0 new commits)"
        ;;
      diverged)
        echo "DIVERGED $fork ($branch): $behind local commit(s), $ahead upstream commit(s) — resolve manually"
        ;;
      *)
        echo "INFO     $fork ($branch): compare status=$status (upstream_new=$ahead, fork_only=$behind)"
        ;;
      esac
    else
      if ! gh repo sync "$fork" --source "$upstream" --branch "$branch"; then
        echo "ERROR: $fork ($branch) could not fast-forward sync with $upstream." >&2
        echo "       Inspect divergence manually via upstream fetch and git log --oneline HEAD..upstream/$branch" >&2
        return 1
      fi
      echo "SYNCED   $fork ($branch) <- $upstream"
    fi
  done
}

update_plugins() {
  local dry_run="$1"
  echo ""
  echo "== Update: Local Plugins =="

  local args=(--plugins-only --update)
  [[ "$dry_run" -eq 1 ]] && args+=(--dry-run)

  bash "$SCRIPT_DIR/install.sh" "${args[@]}"

  if [[ -r /usr/share/blesh/ble.sh && ! -r "$HOME/.local/share/blesh/ble.sh" ]]; then
    echo "NOTE     System ble.sh (/usr/share/blesh/ble.sh) is managed by your OS package manager (--tools)."
  fi
}

update_theme() {
  local dry_run="$1"
  echo ""
  echo "== Update: eza Catppuccin Mocha Theme =="

  if ! command -v curl >/dev/null 2>&1; then
    echo "WARN     curl not found; skipping eza theme check"
    return 0
  fi

  TMP_DIR="$(mktemp -d)"
  local fetched="$TMP_DIR/theme.yml"
  if ! curl -fsSL "$EZA_THEME_URL" -o "$fetched"; then
    if [[ "$dry_run" -eq 0 ]]; then return 1; fi
    echo "WARN     Could not download the eza theme for comparison"
    return 0
  fi

  if ! grep -q '^colourful:' "$fetched"; then
    echo "ERROR: downloaded file from $EZA_THEME_URL does not look like an eza theme." >&2
    if [[ "$dry_run" -eq 1 ]]; then return 0; fi
    return 1
  fi

  if [[ -r "$EZA_THEME_PATH" ]] && cmp -s "$fetched" "$EZA_THEME_PATH"; then
    echo "OK       $EZA_THEME_PATH is up to date"
    return 0
  fi

  local theme_changes
  theme_changes="$(git -C "$REPO_DIR" status --porcelain -- config/eza/theme.yml)"
  if [[ -n "$theme_changes" ]]; then
    echo "SKIP     $EZA_THEME_PATH has local changes"
    return 0
  fi

  if [[ "$dry_run" -eq 1 ]]; then
    echo "UPDATE   New eza theme changes available at $EZA_THEME_URL"
    return 0
  fi

  mkdir -p "$(dirname "$EZA_THEME_PATH")"
  cp "$fetched" "$EZA_THEME_PATH"
  echo "UPDATED  $EZA_THEME_PATH"
}

update_nvim() {
  local dry_run="$1"
  echo ""
  echo "== Update: Neovim Plugins =="

  if ! command -v nvim >/dev/null 2>&1; then
    echo "ERROR: nvim not found." >&2
    return 1
  fi

  if [[ "$dry_run" -eq 1 ]]; then
    echo "UPDATE   nvim --headless \"+Lazy! sync\" +qa"
    return 0
  fi

  nvim --headless "+Lazy! sync" +qa
  echo "UPDATED  Neovim plugins synced via Lazy"
}

update_tools() {
  local dry_run="$1" headless="$2"
  echo ""
  echo "== Update: OS CLI Tools =="

  local pkgs=(git starship eza neovim fastfetch)
  if [[ "$headless" -eq 0 ]] && ! is_wsl; then
    pkgs+=(kitty)
  fi

  if command -v pacman >/dev/null 2>&1; then
    if [[ "$dry_run" -eq 1 ]]; then
      echo "UPGRADE  sudo pacman -Syu"
    else
      sudo pacman -Syu
    fi
  elif command -v apt-get >/dev/null 2>&1; then
    if [[ "$dry_run" -eq 1 ]]; then
      echo "UPGRADE  sudo apt-get update && sudo apt-get install --only-upgrade -y ${pkgs[*]}"
    else
      sudo apt-get update
      sudo apt-get install --only-upgrade -y "${pkgs[@]}"
    fi
  elif command -v dnf >/dev/null 2>&1; then
    if [[ "$dry_run" -eq 1 ]]; then
      echo "UPGRADE  sudo dnf upgrade -y ${pkgs[*]}"
    else
      sudo dnf upgrade -y "${pkgs[@]}"
    fi
  elif command -v brew >/dev/null 2>&1; then
    local brew_cli=(git starship eza neovim fastfetch)
    if [[ "$dry_run" -eq 1 ]]; then
      echo "UPGRADE  brew upgrade ${brew_cli[*]}"
      if [[ "$headless" -eq 0 ]] && ! is_wsl; then
        echo "UPGRADE  brew upgrade --cask kitty"
      fi
    else
      brew upgrade "${brew_cli[@]}"
      if [[ "$headless" -eq 0 ]] && ! is_wsl; then
        brew upgrade --cask kitty
      fi
    fi
  else
    echo "WARN     No supported package manager found; skipping OS tool upgrade"
  fi
}

main() {
  local do_dotfiles=0
  local do_forks=0
  local do_plugins=0
  local do_theme=0
  local do_nvim=0
  local do_tools=0
  local any_scope=0
  local dry_run=0
  local headless=0
  local run_check=1

  while [[ $# -gt 0 ]]; do
    case "$1" in
    --all)
      do_dotfiles=1
      do_forks=1
      do_plugins=1
      do_theme=1
      do_nvim=1
      do_tools=1
      any_scope=1
      ;;
    --dotfiles)
      do_dotfiles=1
      any_scope=1
      ;;
    --forks)
      do_forks=1
      any_scope=1
      ;;
    --plugins)
      do_plugins=1
      any_scope=1
      ;;
    --theme)
      do_theme=1
      any_scope=1
      ;;
    --nvim)
      do_nvim=1
      any_scope=1
      ;;
    --tools)
      do_tools=1
      any_scope=1
      ;;
    --dry-run)
      dry_run=1
      ;;
    --headless)
      headless=1
      ;;
    --no-check)
      run_check=0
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

  if [[ "$any_scope" -eq 0 ]]; then
    do_dotfiles=1
    do_forks=1
    do_plugins=1
    do_theme=1
  fi

  [[ "$do_dotfiles" -eq 1 ]] && update_dotfiles "$dry_run"
  [[ "$do_forks" -eq 1 ]] && update_forks "$dry_run"
  [[ "$do_plugins" -eq 1 ]] && update_plugins "$dry_run"
  [[ "$do_theme" -eq 1 ]] && update_theme "$dry_run"
  [[ "$do_nvim" -eq 1 ]] && update_nvim "$dry_run"
  [[ "$do_tools" -eq 1 ]] && update_tools "$dry_run" "$headless"

  if [[ "$dry_run" -eq 0 && "$run_check" -eq 1 ]]; then
    local check_args=(--check)
    [[ "$headless" -eq 1 ]] && check_args+=(--headless)
    bash "$SCRIPT_DIR/install.sh" "${check_args[@]}"
  fi
}

main "$@"
