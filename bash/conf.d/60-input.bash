# Line editing and terminal input behavior.

set -o vi
[[ -t 0 ]] && stty time 0 2>/dev/null || true
bind 'set keyseq-timeout 1' 2>/dev/null || true
