#!/bin/bash
# Repair the old ble.sh path without installing packages or altering shell defaults.
python3 - <<'PY'
from pathlib import Path
from datetime import datetime
import shutil
path = Path.home() / '.bashrc'
text = path.read_text()
old_lines = {
    'source ~/.local/share/blesh/ble.sh --noattach',
    'source -- ~/.local/share/blesh/ble.sh',
}
block = '''# Load the installed Bash line editor, if available.
if [[ -r /usr/share/blesh/ble.sh && ! ${BLE_VERSION-} ]]; then
    source /usr/share/blesh/ble.sh --noattach
fi'''
lines = text.splitlines()
result = []
inserted = False
for line in lines:
    if line.strip() in old_lines:
        if not inserted:
            result.append(block)
            inserted = True
    else:
        result.append(line)
if not inserted:
    print('No stale ble.sh source lines found; no changes needed.')
else:
    backup = path.with_name('.bashrc.before-blesh-fix-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    shutil.copy2(path, backup)
    path.write_text('\n'.join(result) + '\n')
    print('Fixed ble.sh path and removed duplicate initialization.')
    print('Backup:', backup)
PY
