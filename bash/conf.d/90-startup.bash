# Interactive session startup hooks (run after ~/.bashrc.local overrides).

# System summary on interactive TTY login/shell start.
if [[ "${BASH_FASTFETCH:-1}" == "1" && -t 1 ]] && command -v fastfetch >/dev/null 2>&1; then
  fastfetch
fi
