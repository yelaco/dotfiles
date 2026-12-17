# Environment variables, PATH helpers, and machine-local env hook.

# Prepend a directory to PATH if it exists and is not already present.
path_prepend() {
  local dir="$1"
  [[ -d "$dir" ]] || return 0
  case ":$PATH:" in
  *":$dir:"*) ;;
  *) PATH="$dir${PATH:+:$PATH}" ;;
  esac
}

# Append a directory to PATH if it exists and is not already present.
path_append() {
  local dir="$1"
  [[ -d "$dir" ]] || return 0
  case ":$PATH:" in
  *":$dir:"*) ;;
  *) PATH="${PATH:+$PATH:}$dir" ;;
  esac
}

# WSLg runtime directory detection.
if [[ -n "${WSL_DISTRO_NAME:-}" || -r /proc/sys/fs/binfmt_misc/WSLInterop ]]; then
  if [[ -z "${XDG_RUNTIME_DIR:-}" && -d /mnt/wslg/runtime-dir ]]; then
    export XDG_RUNTIME_DIR="/mnt/wslg/runtime-dir"
  fi
fi

# Language toolchains and user binary paths.
export GOBIN="${GOBIN:-$HOME/go/bin}"
path_prepend "$HOME/.local/bin"
path_append "$GOBIN"
path_append "/usr/local/go/bin"
path_append "$HOME/.cargo/bin"
path_append "/opt/nvim-linux64/bin"
path_append "$HOME/.spicetify"
export PATH

# envman integration if installed.
if [[ -s "${XDG_CONFIG_HOME:-$HOME/.config}/envman/load.sh" ]]; then
  source "${XDG_CONFIG_HOME:-$HOME/.config}/envman/load.sh"
fi

# Default editor preference.
if command -v nvim >/dev/null 2>&1; then
  export EDITOR="nvim"
  export VISUAL="nvim"
elif command -v vim >/dev/null 2>&1; then
  export EDITOR="vim"
  export VISUAL="vim"
fi

# eza theme directory (prefers ~/.config/eza if present, else repo config/eza).
if [[ -z "${EZA_CONFIG_DIR:-}" ]]; then
  if [[ -r "${XDG_CONFIG_HOME:-$HOME/.config}/eza/theme.yml" ]]; then
    export EZA_CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/eza"
  elif [[ -n "${BASH_CONFIG_DIR:-}" && -r "$BASH_CONFIG_DIR/../config/eza/theme.yml" ]]; then
    export EZA_CONFIG_DIR
    EZA_CONFIG_DIR="$(cd -P -- "$BASH_CONFIG_DIR/../config/eza" && pwd)"
  fi
fi

# Optional early machine-local environment variables and feature flags.
if [[ -r "$HOME/.bash_env.local" ]]; then
  source "$HOME/.bash_env.local"
fi
