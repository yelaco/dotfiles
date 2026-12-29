"""DDC/CI controls shared by the Kitty overlay and the user timer."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor

DRM = Path('/sys/class/drm')
CONFIG = Path(os.getenv('XDG_STATE_HOME', Path.home() / '.local/state')) / 'kitty/monitor-presets.json'
RUNTIME = Path(os.getenv('XDG_RUNTIME_DIR', Path.home() / '.cache')) / 'kitty-monitors'
TIMER = 'kitty-monitors.timer'
NAMES = {'10': 'Brightness', '12': 'Contrast', '14': 'Color preset'}
COLORS = {1: 'sRGB', 2: 'Native', 3: '4000 K', 4: '5000 K', 5: '6500 K',
          6: '7500 K', 7: '8200 K', 8: '9300 K', 9: '10000 K', 10: '11500 K',
          11: 'User 1', 12: 'User 2', 13: 'User 3'}


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as f:
        json.dump(data, f, indent=2)
        f.write('\n')
    os.replace(f.name, path)


def presets():
    if CONFIG.exists():
        return json.loads(CONFIG.read_text())
    return {'Day': {'start': 480, 'brightness': 65, 'devices': {}},
            'Night': {'start': 1200, 'brightness': 25, 'devices': {}}}


def connector_buses(path):
    # Native DisplayPort uses AUX. Passive DP-to-HDMI adapters use the
    # ordinary DDC link. Never try a bus from an unrelated connector.
    direct = (path / 'ddc').resolve()
    children = sorted(path.glob('i2c-*'))
    paths = [*children, direct] if '-DP-' in path.name else [direct, *children]
    return tuple(dict.fromkeys(m[1] for p in paths if (m := re.fullmatch(r'i2c-(\d+)', p.name))))


def discover(routes=None):
    displays = []
    for path in sorted(DRM.glob('card*-*')):
        try:
            if (path / 'status').read_text().strip() != 'connected':
                continue
            edid = (path / 'edid').read_bytes()
        except OSError:
            continue
        output = path.name.split('-', 1)[1]
        model = next((edid[i+5:i+18].decode('ascii', 'ignore').strip()
                      for i in range(54, 126, 18) if edid[i:i+4] == b'\0\0\0\xfc'), '')
        model = ''.join(c for c in model if c.isprintable())
        buses = connector_buses(path)
        if routes is not None:
            routes[(output, buses[0] if buses else "")] = buses
        # Ignore extension blocks, which can differ between HDMI and DP.
        uid = hashlib.sha256(edid[:128]).hexdigest()[:20] if len(edid) >= 128 else ''
        displays.append((output, model or 'Display', buses[0] if buses else '', uid))
    # Some panels supply identical EDIDs. Disambiguate those by connector.
    ids = [d[3] for d in displays]
    return [(out, model, bus, uid + '-' + out if uid and ids.count(uid) > 1 else uid)
            for out, model, bus, uid in displays]


# Only a successful read may select a fallback bus for subsequent writes.
_working_bus = {}


def ddc(device, *args, bus=None):
    routes = {}
    bus = bus or _working_bus.get(device, device[2])
    if device not in discover(routes) or bus not in routes.get((device[0], device[2]), ()):
        raise ValueError('Display changed. Refresh with r.')
    result = subprocess.run(['ddcutil', '--bus', bus, *args], capture_output=True,
                            text=True, errors='replace', timeout=12, env=dict(os.environ, LC_ALL='C'))
    if result.returncode and ("getvcp" not in args or "VCP " not in result.stdout):
        raise ValueError('DDC request failed. Check DDC/CI and I²C access.')
    return result.stdout


def probe(device):
    if not device[2] or not device[3]:
        return {}, {}, 'No DDC bus or EDID'
    routes = {}
    if device not in discover(routes):
        return {}, {}, 'Display changed. Refresh with r.'
    buses = routes[(device[0], device[2])]
    errors = []
    for bus in buses:
        if not os.access('/dev/i2c-' + bus, os.R_OK | os.W_OK):
            errors.append(f'i2c-{bus} denied')
            continue
        values, limits, error = read_controls(device, bus)
        if values:
            _working_bus[device] = bus
            return values, limits, error
        errors.append(f'i2c-{bus} no response')
    _working_bus.pop(device, None)
    return {}, {}, ' · '.join(errors)


def read_controls(device, bus):
    values, limits = {}, {}
    try:
        raw = ddc(device, '--terse', 'getvcp', *NAMES, bus=bus)
        for code, now, maximum in re.findall(r'VCP (10|12) C (\d+) (\d+)', raw):
            if 0 <= int(now) <= int(maximum) and int(maximum):
                values[code], limits[code] = int(now), int(maximum)
        color = re.search(r'VCP 14 (?:SNC|CNC) (?:x\w+ )*x([\da-fA-F]+)', raw)
        if color:
            caps = ddc(device, '--terse', 'capabilities', bus=bus)
            match = re.search(r'(?i)\bvcp\s*\(.*?\b14\s*\(([^()]*)\)', caps, re.S)
            if match:
                choices = sorted({int(v, 16) for v in match[1].split()
                                  if re.fullmatch('[a-fA-F0-9]{1,2}', v)} & COLORS.keys())
                if len(choices) > 1 and int(color[1], 16) in choices:
                    values['14'], limits['14'] = int(color[1], 16), choices
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        return values, limits, str(exc)
    return values, limits, '' if values else 'No readable controls. Check DDC/CI.'


def scan(devices):
    if not devices:
        return {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(zip(devices, pool.map(probe, devices)))


def write(device, changes, limits):
    errors = []
    # Color modes can reset brightness, so apply them first.
    for code in ('14', '12', '10'):
        if code not in changes or code not in limits:
            continue
        value = changes[code]
        if type(value) is not int or not (value in limits[code] if code == '14' else 0 <= value <= limits[code]):
            errors.append(NAMES[code])
            continue
        try:
            ddc(device, '--verify', 'setvcp', code, str(value))
        except (ValueError, OSError, subprocess.TimeoutExpired):
            errors.append(NAMES[code])
    return errors


def target(profile, device, limits):
    saved = profile['devices'].get(device[3], {'10': profile['brightness']})
    return {k: v if k == '14' else round(v * limits[k] / 100)
            for k, v in saved.items() if k in limits and (k != '14' or v in limits[k])}


def apply(profile, devices):
    messages = []
    done = []
    for dev, (values, limits, error) in scan(devices).items():
        wanted = target(profile, dev, limits)
        changes = {k: v for k, v in wanted.items() if values[k] != v}
        if '14' in changes:
            changes = wanted
        failed = write(dev, changes, limits)
        if not wanted or failed:
            messages.append(dev[0] + ' ' + (', '.join(failed) or error or 'no matching controls'))
        else:
            done.append(dev)
    return done, messages


def current(profiles, now):
    starts = []
    for name, profile in profiles.items():
        start = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(minutes=profile['start'])
        if start > now:
            start -= timedelta(days=1)
        starts.append((start, name))
    return max(starts)


def scheduled():
    profiles = presets()
    start, name = current(profiles, datetime.now())
    RUNTIME.mkdir(parents=True, exist_ok=True)
    path = RUNTIME / 'applied.json'
    previous = json.loads(path.read_text()) if path.exists() else {}
    devices = discover()
    stamp = f'{start.isoformat()}-{name}'
    # Drop disconnected displays. Do not undo manual edits between transitions.
    state = {}
    now = datetime.now().timestamp()
    for device in devices:
        key = str(device)
        entry = previous.get(key)
        if entry == stamp or (isinstance(entry, dict) and entry['stamp'] == stamp and entry['retry'] > now):
            state[key] = entry
    pending = [d for d in devices if str(d) not in state and d[2] and d[3]]
    done, errors = apply(profiles[name], pending)
    # Back off on sleeping or unsupported displays instead of polling DDC every minute.
    for device in pending:
        state[str(device)] = stamp if device in done else {'stamp': stamp, 'retry': now + 900}
    if state != previous:
        save(path, state)
    for message in errors:
        print(message)


if __name__ == '__main__':
    scheduled()
