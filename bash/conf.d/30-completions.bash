# Programmable bash completions.

if ! shopt -oq posix; then
  if [[ -r /usr/share/bash-completion/bash_completion ]]; then
    source /usr/share/bash-completion/bash_completion
  elif [[ -r /etc/bash_completion ]]; then
    source /etc/bash_completion
  fi
fi

if [[ -d "$HOME/.bash_completion" ]]; then
  for _comp_file in "$HOME/.bash_completion/"*; do
    if [[ -r "$_comp_file" && ! -d "$_comp_file" ]]; then
      source "$_comp_file"
    fi
  done
  unset _comp_file
fi
