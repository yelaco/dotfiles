#!/bin/bash
# Source this file once to update ~/.bashrc and this shell's environment.
# Defaults go before the early return for non-interactive shells.
if python3 - <<'PY'
from pathlib import Path
from datetime import datetime
import re, shutil
path = Path.home() / '.bashrc'
text = path.read_text() if path.exists() else ''
backup = path.with_name('.bashrc.before-defaults-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
if path.exists():
    shutil.copy2(path, backup)
text = re.sub(r'^# Default editor and terminal\n(?:export (?:EDITOR|VISUAL|TERMINAL)=.*\n){3}\n?', '', text, flags=re.M)
text = re.sub(r'^export (?:EDITOR|VISUAL|TERMINAL)=.*\n?', '', text, flags=re.M)
block = '# Default editor and terminal\nexport EDITOR=nvim\nexport VISUAL=nvim\nexport TERMINAL=kitty\n\n'
path.write_text(block + text)
print('Updated', path)
print('Backup:', backup)
PY
then
    export EDITOR=nvim
    export VISUAL=nvim
    export TERMINAL=kitty
    hyprctl reload
fi
