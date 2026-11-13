#!/bin/bash
# Back up and install the version-compatible vi cursor configuration.
python3 - <<'PY'
from pathlib import Path
from datetime import datetime
import shutil
source = Path.home() / '.config/hypr/bash/blerc'
target = Path.home() / '.blerc'
if target.exists():
    backup = target.with_name('.blerc.before-cursor-fix-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    shutil.copy2(target, backup)
    print('Backup:', backup)
shutil.copy2(source, target)
print('Installed blinking insert cursor / block command cursor configuration.')
PY
