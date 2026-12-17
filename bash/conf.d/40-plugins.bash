# Optional third-party shell plugins (managed from https://github.com/yelaco/Awesome-Bash-Aliases).

# Load awesome-bash-alias while preserving history settings from 10-options.bash,
# since 00-core.aliases.bash unconditionally resets HISTCONTROL, HISTSIZE, and
# HISTFILESIZE.
if [[ "${BASH_ENABLE_AWESOME_ALIASES:-1}" == "1" && -r "$HOME/.awesome-bash-alias/aliases.sh" ]]; then
  _aba_histcontrol="${HISTCONTROL-}"
  _aba_histsize="${HISTSIZE-}"
  _aba_histfilesize="${HISTFILESIZE-}"
  source "$HOME/.awesome-bash-alias/aliases.sh"
  [[ -n "$_aba_histcontrol" ]] && export HISTCONTROL="$_aba_histcontrol"
  [[ -n "$_aba_histsize" ]] && export HISTSIZE="$_aba_histsize"
  [[ -n "$_aba_histfilesize" ]] && export HISTFILESIZE="$_aba_histfilesize"
  unset _aba_histcontrol _aba_histsize _aba_histfilesize
fi
