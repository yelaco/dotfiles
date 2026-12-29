import json
import subprocess

from kittens.tui.handler import Handler, result_handler
from kittens.tui.loop import Loop, MouseButton
from kittens.tui.operations import MouseTracking, styled
from kitty.fast_data_types import wcswidth
from kitty.rgb import to_color
from picker_ui import fit, padded
from datetime import datetime
from functools import partial
import monitor_control as hw


def timer(action=None):
    cmd = ['systemctl', '--user']
    if action:
        if action == 'enable':
            subprocess.run(cmd + ['daemon-reload'], check=True, capture_output=True, timeout=12)
        subprocess.run(cmd + [action, '--now', hw.TIMER], check=True, capture_output=True, timeout=12)
    result = subprocess.run(cmd + ['is-active', hw.TIMER], capture_output=True, text=True, timeout=5)
    return {'active': 'On', 'inactive': 'Off'}.get(result.stdout.strip(), 'Unavailable')


def time_label(minutes):
    return f'{minutes // 60:02}:{minutes % 60:02}'



BLUE, INK, TEXT, DIM, SURFACE, FOCUS, GOLD, LILAC, GREEN = map(to_color, (
    '#89b4fa', '#11111b', '#cdd6f4', '#939fbd', '#25283b', '#323c55',
    '#f9cf91', '#cba6f7', '#94e2cf'))


class Panel(Handler):
    mouse_tracking = MouseTracking.buttons_only

    def __init__(self):
        super().__init__()
        self.devices = []
        self.readings = {}
        self.drafts = {}
        self.tab = self.page = self.selected = 0
        self.all_displays = False
        self.editing = None
        self.prompt = None
        self.custom_path = hw.CONFIG.with_name('monitor-custom.json')
        self.custom = json.loads(self.custom_path.read_text()) if self.custom_path.exists() else {}
        self.profiles = hw.presets()
        self.schedule = 'Checking'
        self.closed = self.busy = False
        self.status = ''
        self.hits = []

    @property
    def device(self):
        return self.devices[self.tab] if self.devices else None

    @property
    def reading(self):
        return self.readings.get(self.device, ({}, {}, ''))

    @property
    def draft(self):
        if self.editing is not None:
            return self.edit_values
        return self.drafts.get(self.device, {})

    @property
    def limits(self):
        return self.edit_limits if self.editing is not None else self.reading[1]

    @property
    def items(self):
        if self.editing is not None:
            return list(self.edit_limits)
        if self.page == 0:
            return list(self.draft)
        if self.page == 1:
            return ['Day', 'Night', *self.local_presets]
        return ['Schedule', 'Day start', 'Night start']

    @property
    def local_presets(self):
        if self.all_displays or not self.device:
            return {}
        return self.custom.get(self.device[3], {})

    def profile(self, name):
        if name in self.profiles:
            return self.profiles[name]
        return {'devices': {self.device[3]: self.local_presets[name]}, 'brightness': 0}

    @property
    def targets(self):
        return self.devices if self.all_displays else self.devices[self.tab:self.tab+1]

    def initialize(self):
        self.cmd.set_cursor_visible(False)
        self.refresh()
        self.watch()

    def finalize(self):
        self.closed = True

    def refresh_if_idle(self):
        if not self.closed and not self.busy and self.draft == self.reading[0]:
            self.refresh()

    def watch(self):
        if self.closed:
            return
        if not self.busy and hw.discover() != self.devices:
            self.refresh('Displays changed')
        self.asyncio_loop.call_later(3, self.watch)

    def run(self, message, work, finish):
        self.busy = True
        self.status = message
        self.draw()

        def complete(future):
            if self.closed:
                return
            self.busy = False
            try:
                finish(future.result())
            except Exception as exc:
                self.status = str(exc)
            self.draw()

        future = self.asyncio_loop.run_in_executor(None, work)
        def poll():
            if future.done():
                complete(future)
            elif not self.closed:
                self.asyncio_loop.call_later(0.08, poll)
        poll()

    def refresh(self, message='', reset=()):
        old = self.device
        devices = hw.discover()

        def finish(result):
            readings, self.schedule = result
            drafts = {}
            for d, (values, limits, _) in readings.items():
                drafts[d] = values.copy()
                if d not in reset and d in self.readings and limits == self.readings[d][1]:
                    for k, v in self.drafts[d].items():
                        if self.readings[d][0].get(k) != v and k in values:
                            drafts[d][k] = v
            self.readings, self.drafts, self.devices = readings, drafts, devices
            if old not in devices:
                self.editing = None
                self.prompt = None
                self.selected = 0
            self.tab = devices.index(old) if old in devices else 0
            self.selected = max(0, min(self.selected, len(self.items) - 1))
            self.status = message

        self.run('Reading displays…', lambda: (hw.scan(devices), timer()), finish)

    def navigate(self, page, index=None):
        if page == 1:
            self.all_displays = False
        self.page = page
        if index is not None and self.devices:
            self.tab = index % len(self.devices)
        self.select(0)

    def select(self, index):
        self.selected = index % max(1, len(self.items))
        self.status = ''
        self.draw()

    def cycle(self, delta):
        if self.page == 2:
            self.select(self.selected + delta)
        elif self.page == 1:
            scope = (0 if self.all_displays else self.tab + 1)
            self.scope((scope + delta) % (len(self.devices) + 1))
        else:
            self.navigate(0, self.tab + delta)

    def scope(self, index):
        self.all_displays = index == 0
        if index:
            self.tab = index - 1
        self.select(self.selected if self.selected < 2 else 0)

    def put(self, x, y, text, color=TEXT, bg=None, bold=False, action=None):
        if not 0 <= y < self.height or x >= self.width:
            return
        text = fit(text, self.width - x)
        self.cmd.set_cursor_position(self.left + x, self.top + y)
        self.write(styled(text, fg=color, bg=bg, bold=bold))
        if action:
            self.hits.append((x, x + wcswidth(text), y, action))

    def buttons(self, y, specs):
        x = 0
        for label, action, active in specs:
            self.put(x, y, label, INK if active else TEXT, BLUE if active else SURFACE, True, action)
            x += wcswidth(label) + 1

    @Handler.atomic_update
    def draw(self):
        self.cmd.clear_screen()
        self.hits.clear()
        cols, rows = self.screen_size.cols, self.screen_size.rows
        self.width = w = min(94, max(1, cols - (6 if cols >= 62 else 2)))
        self.height = h = min(25, rows)
        self.left, self.top = (cols - w) // 2, (rows - h) // 2
        if w < 32 or h < 12:
            self.put(0, 0, 'Resize to 34 × 12 or larger')
            return
        self.roomy = h >= 20
        if self.editing is not None:
            self.editor_view()
            return
        self.put(0, 0, '◉  Monitor studio' if w >= 50 else 'Displays', TEXT, bold=True)
        badge = 'Schedule ' + self.schedule.lower()
        self.put(w - len(badge), 0, badge, GREEN if self.schedule == 'On' else DIM,
                 action=partial(self.navigate, 2))
        y = 2 if self.roomy else 1
        pages = [' m  Controls ', ' p  Presets ', ' t  Schedule '] if w >= 42 else [' m Adjust ', ' p Presets ', ' t Timer ']
        self.buttons(y, [(label, partial(self.navigate, i), self.page == i) for i, label in enumerate(pages)])
        start = y + (2 if h >= 16 else 1)
        if self.page == 0:
            self.controls(start)
        elif self.page == 1:
            self.presets_view(start)
        else:
            self.schedule_view(start)
        if self.prompt is not None:
            question = 'Name  ' + self.prompt + '▏' if self.prompt is not False else 'Delete ' + self.items[self.selected] + '?'
            self.put(0, h-4, padded(question, w), INK, GOLD, True)
        if self.status:
            self.put(0, h-3, self.status, GOLD, bold=True)
        if h >= 15:
            self.put(0, h-2, '─' * w, FOCUS)
        hint = ['Tab display   ↑↓ select   ←→ adjust   Enter apply   r reset   Esc close',
                'Tab display   ↑↓ select   Enter apply   e edit   n new   s capture   d delete   Esc back',
                '↑↓ select   ←→ change by 15 min   Enter toggle   Esc back'][self.page]
        if w < len(hint):
            hint = ['Tab · ↑↓ · ←→ · Enter · r · Esc', 'Tab · ↑↓ · Enter · e edit · n',
                    '↑↓ · ←→ 15m · Enter · Esc'][self.page]
        if self.prompt is not None:
            hint = 'Enter confirm · Esc cancel'
        self.put(0, h-1, hint, DIM)

    def controls(self, y):
        w, h = self.width, self.height
        if not self.devices:
            self.put(0, y+1, 'Detecting displays…' if self.busy else 'No connected displays', DIM)
            self.buttons(y+3, [(' r  Scan again ', self.reset, True)])
            return
        count = len(self.devices)
        visible = min(count, max(1, (w+1)//19))
        first = min(max(0, self.tab - visible//2), count-visible)
        cell = (w+1)//visible-1
        for j in range(visible):
            i = first+j
            d = self.devices[i]
            x = j*(cell+1)
            active = i == self.tab
            bg = FOCUS if active else SURFACE
            click = partial(self.navigate, 0, i)
            label = f' {i+1}  {d[1]}'
            if visible == 1 and count > 1:
                label = f' ‹ {i+1}/{count}  {d[1]} ›'
            self.put(x, y, padded(label, cell), BLUE if active else TEXT, bg, active, click)
            if h >= 15:
                state = 'edited' if self.drafts[d] != self.readings[d][0] else ('ready' if self.drafts[d] else 'no DDC')
                self.put(x, y+1, padded(f'    {d[0]} · {state}', cell), DIM, bg, action=click)
            if self.roomy:
                self.put(x, y+2, '━'*cell, BLUE if active else SURFACE, action=click)
        y += 5 if self.roomy else (3 if h >= 15 else 2)
        if not self.draft:
            self.put(0, y, 'Hardware controls unavailable', GOLD, bold=True)
            self.put(0, y+1, self.reading[2], TEXT)
            if h >= 16:
                self.put(0, y+3, 'Enable DDC/CI in the monitor menu, then check I²C permissions.', DIM)
            self.buttons(h-4, [(' r  Retry ', self.reset, True)])
            return
        gap = min(3, max(1, (h-5-y)//3))
        for i, key in enumerate(self.items):
            self.slider(y + gap*i, i, key)
        dirty = self.draft != self.reading[0]
        if h >= 17 and not self.status:
            note = 'Changes pending on ' + self.device[1] if dirty else self.reading[2] or 'Only controls reported by this display are shown.'
            self.put(0, h-3, note, GOLD if dirty else DIM)
        self.buttons(h-4, [(' Enter  Apply ', self.accept, dirty), (' r  Reset ' if dirty else ' r  Refresh ', self.reset, False)])

    def slider(self, y, i, key):
        w = self.width
        active = self.selected == i
        bg = FOCUS if active else SURFACE
        shade = {'10': GOLD, '12': BLUE, '14': LILAC}[key]
        width = 18 if w >= 50 else 14
        label = hw.NAMES[key] if w >= 50 or key != '14' else 'Color'
        self.put(0, y, padded((' › ' if active else '   ') + label, w), TEXT, bg, active, partial(self.select, i))
        limit = self.limits[key]
        if key not in self.draft:
            self.put(width, y, '‹ Keep current ›' if w >= 42 else '‹ Unchanged ›', DIM, bg,
                     action=partial(self.step, i, 1))
            return
        value = self.draft[key]
        if key == '14':
            label = hw.COLORS[value]
            self.put(width, y, ' ‹ ', shade, bg, True, partial(self.step, i, -1))
            self.put(width+3, y, label.center(w-width-6), shade, bg, True, partial(self.step, i, 1))
            self.put(w-3, y, ' › ', shade, bg, True, partial(self.step, i, 1))
        else:
            size = w-width-7
            pos = round((size-1)*value/limit)
            self.put(width, y, '━'*pos+'●', shade, bg)
            self.put(width+pos+1, y, '─'*(size-pos-1), DIM, bg)
            self.put(w-6, y, f'{value/limit:5.0%} ', shade, bg, True)
            self.hits.append((width, width+size, y, lambda: self.set_level(i, key, round(limit*(self.click_x-width)/(size-1)))))

    def presets_view(self, y):
        w, h = self.width, self.height
        scope = 'All displays' if self.all_displays or not self.device else self.device[1] + ' · ' + self.device[0]
        self.put(0, y, padded(' ‹  '+scope+'  ›', w), BLUE, SURFACE, True, partial(self.cycle, 1))
        self.hits.append((0, 3, y, partial(self.cycle, -1)))
        if w >= 50:
            self.put(w-15, y, 'Tab to change', DIM, SURFACE)
        y += 2 if h >= 15 else 1
        names = self.items
        capacity = max(2, min(7, h-y-8))
        first = max(0, min(self.selected - capacity//2, len(names)-capacity))
        visible = names[first:first+capacity]
        for line, name in enumerate(visible, y):
            i = first + line - y
            active = self.selected == i
            bg = FOCUS if active else SURFACE
            tint = GOLD if i == 0 else LILAC if i == 1 else GREEN
            self.put(0, line, padded((' › ' if active else '   ') + fit(name, w-17), w),
                     tint, bg, True, partial(self.select, i))
            if i < 2:
                profile = self.profiles[name]
                if w >= 45:
                    custom = self.device and not self.all_displays and self.device[3] in profile['devices']
                    label = 'Personalized' if custom else f'{profile["brightness"]}% default'
                    self.put(12, line, label, TEXT, bg)
                detail = 'from ' + time_label(profile['start'])
            else:
                detail = 'Manual'
            self.put(w-13, line, detail, DIM, bg)
        name = names[self.selected]
        profile = self.profile(name)
        table = y + len(visible) + 1
        if h-5-table >= 2:
            column = min(24, max(14, w//3))
            heading = padded('Display', column) + ('Brightness   Contrast    Color' if w >= 52 else 'Light   Contrast')
            self.put(0, table, heading, DIM)
            for row, d in enumerate(self.targets[:h-5-table], 1):
                saved = profile['devices'].get(d[3], {'10': profile['brightness']})
                vals = []
                for k in hw.NAMES:
                    if k not in saved:
                        vals.append('—')
                    else:
                        vals.append(hw.COLORS[saved[k]] if k == '14' else f'{saved[k]:g}%')
                model = padded(d[1], column-1) + ' '
                fmt = '{:<13}{:<12}{}' if w >= 52 else '{:<8}{}'
                self.put(0, table+row, model + fmt.format(*vals), TEXT)
        if self.prompt is None:
            if h >= 18 and not self.status:
                hint = 'Edit default brightness for displays without overrides.' if self.all_displays else 'Edit saved values · Capture copies the Controls sliders.'
                self.put(0, h-3, hint, DIM)
            buttons = [(' Enter Apply ', self.accept, True), (' e Edit ', self.edit_profile, False)]
            if self.device and not self.all_displays:
                buttons.append((' n New ', self.new_preset, False))
            if w >= 44:
                buttons.append((' s Capture ', self.save_profile, False))
            if w >= 56 and name in self.local_presets:
                buttons.append((' d Delete ', self.delete_preset, False))
            self.buttons(h-4, buttons)

    def edit_profile(self):
        name = self.items[self.selected]
        profile = self.profile(name)
        if not self.all_displays and (not self.device or not self.device[3]):
            self.status = 'Select an identified display first'
            self.draw()
            return
        self.editing = name
        self.edit_values = {'10': profile['brightness']}
        self.edit_limits = {'10': 100}
        if not self.all_displays:
            self.edit_values = profile['devices'].get(self.device[3], self.edit_values).copy()
            if '12' in self.reading[1] or '12' in self.edit_values:
                self.edit_limits['12'] = 100
            if '14' in self.reading[1]:
                self.edit_limits['14'] = self.reading[1]['14']
        self.select(0)

    def editor_view(self):
        w, h = self.width, self.height
        scope = 'Default · no personal override' if self.all_displays else self.device[1] + ' · ' + self.device[0]
        self.put(0, 0, 'Edit · ' + self.editing, BLUE, bold=True)
        self.put(0, 1, scope, TEXT)
        start = 5 if self.roomy else 3
        gap = min(3, max(1, (h-4-start)//3))
        for i, key in enumerate(self.items):
            self.slider(start+i*gap, i, key)
        self.buttons(h-4, [(' s Save ', self.commit_edit, True), (' Esc Cancel ', self.cancel_edit, False)])
        self.put(0, h-3, self.status or 'Saving leaves the live display unchanged.', GOLD if self.status else DIM)
        hint = '↑↓ select   ←→ adjust   −/+ 5%   x leave unchanged   Enter save   Esc cancel'
        self.put(0, h-1, hint if w >= len(hint) else '↑↓ · ←→ · +/- · Enter · Esc', DIM)

    def cancel_edit(self):
        name, self.editing = self.editing, None
        self.select(self.items.index(name))

    def commit_edit(self):
        name = self.editing
        if not self.edit_values:
            self.status = 'Set at least one control'
            self.draw()
            return
        if name in self.profiles:
            if self.all_displays:
                self.profiles[name]['brightness'] = self.edit_values['10']
            else:
                self.profiles[name]['devices'][self.device[3]] = self.edit_values.copy()
            hw.save(hw.CONFIG, self.profiles)
        else:
            self.local_presets[name] = self.edit_values.copy()
            hw.save(self.custom_path, self.custom)
        self.editing = None
        self.selected = self.items.index(name)
        self.status = 'Saved ' + name + ' · Enter to apply'
        self.draw()

    def edit_key(self, key):
        if key == 'esc':
            self.cancel_edit()
        elif key in ('s', 'enter'):
            self.commit_edit()
        elif key in ('up', 'ctrl+p', 'k', 'shift+tab'):
            self.select(self.selected - 1)
        elif key in ('down', 'ctrl+n', 'j', 'tab'):
            self.select(self.selected + 1)
        elif key in ('left', 'h', 'right', 'l', '-', '+', '='):
            delta = -1 if key in ('left', 'h', '-') else 1
            if key in ('-', '+', '=') and self.items[self.selected] != '14':
                delta *= 5
            self.step(self.selected, delta)
        elif key == 'x' and not self.all_displays:
            self.edit_values.pop(self.items[self.selected], None)
            self.select(self.selected)

    def schedule_view(self, y):
        w, h = self.width, self.height
        now = datetime.now()
        active = hw.current(self.profiles, now)[1]
        if h >= 17:
            self.put(0, y, 'Daily · all displays', TEXT, bold=True)
            self.put(w-11, y, now.strftime('%H:%M')+' local' if w >= 42 else now.strftime('%H:%M'), DIM)
            y += 1
            for x in range(w):
                minute = x*1440//w
                day, night = (self.profiles[k]['start'] for k in ('Day','Night'))
                daylight = (minute-day)%1440 < (night-day)%1440
                self.put(x, y, '●' if x == (now.hour*60+now.minute)*w//1440 else '━', GOLD if daylight else LILAC)
            self.put(0, y+1, '00'+'06'.rjust(w//4)+'12'.rjust(w//4)+'18'.rjust(w//4)+'24'.rjust(w-2-3*(w//4)), DIM)
            y += 3
        gap = 2 if h >= 19 or 14 <= h < 17 else 1
        for i, key in enumerate(self.items):
            line = y + i*gap
            bg = FOCUS if i == self.selected else SURFACE
            label = 'Automatic' if i == 0 else key
            self.put(0, line, padded((' › ' if i == self.selected else '   ')+label, w), TEXT, bg, True, partial(self.select, i))
            if not i:
                self.put(w-15, line, self.schedule.center(15), GREEN if self.schedule == 'On' else DIM, bg, True, self.toggle)
            else:
                self.put(w-15, line, '  ‹  ', BLUE, bg, True, partial(self.step, i, -1))
                self.put(w-10, line, time_label(self.profiles[key.split()[0]]['start']), GOLD if i == 1 else LILAC, bg, True)
                self.put(w-5, line, '  ›  ', BLUE, bg, True, partial(self.step, i, 1))
        if h >= 21:
            self.put(0, h-7, 'Local time · Changes save automatically.', DIM)
            if w >= 55:
                self.put(0, h-6, 'Manual adjustments last until the next transition.', DIM)
        if self.schedule == 'Unavailable':
            hint = 'User timer unavailable'
        elif self.schedule == 'On':
            hint = active + ' is scheduled now'
        else:
            hint = 'Enabling applies ' + active + ' to all displays'
        self.put(0, h-4, hint, DIM)

    def set_level(self, i, key, value):
        self.draft[key] = value
        self.select(i)

    def step(self, i, delta):
        if not self.items:
            return
        key = self.items[i]
        self.selected = i
        if self.editing is not None:
            limit = self.edit_limits[key]
            if key == '14':
                current = self.edit_values.get(key, self.reading[0][key])
                value = limit[(limit.index(current) + delta) % len(limit)] if current in limit else limit[0]
            else:
                current = self.edit_values.get(key)
                if current is None:
                    current = self.snapshot(self.device).get(key, 50)
                value = max(0, min(100, round(current) + delta))
            self.set_level(i, key, value)
        elif self.page == 1:
            self.cycle(delta)
        elif self.page == 0:
            limit = self.reading[1][key]
            if key == '14':
                value = limit[(limit.index(self.draft[key]) + delta) % len(limit)]
            else:
                value = max(0, min(limit, self.draft[key] + delta * max(1, round(limit / 20))))
            self.set_level(i, key, value)
        elif i:
            profile = self.profiles[key.split()[0]]
            minutes = (profile['start'] + delta * 15) % 1440
            if minutes in [p['start'] for p in self.profiles.values()]:
                self.status = 'Choose different start times'
            else:
                profile['start'] = minutes
                hw.save(hw.CONFIG, self.profiles)
                self.status = 'Start time saved'
            self.draw()

    def reset(self):
        self.refresh(reset=[self.device])

    def snapshot(self, device):
        limits = self.readings[device][1]
        return {k: v if k == '14' else round(v * 100 / limits[k], 2)
                for k, v in self.drafts[device].items()}

    def new_preset(self):
        if self.all_displays:
            self.status = 'Select one display with Tab first'
        elif not self.draft:
            self.status = 'No readable controls'
        else:
            self.prompt = ''
            self.status = ''
        self.draw()

    def delete_preset(self):
        if self.items[self.selected] in self.local_presets:
            self.prompt = False
            self.status = ''
            self.draw()

    def confirm_prompt(self):
        if self.prompt is False:
            name = self.items[self.selected]
            del self.local_presets[name]
            self.selected -= 1
            self.status = 'Deleted ' + name
        else:
            name = self.prompt.strip()
            if not name or any(n.casefold() == name.casefold() for n in self.items):
                self.status = 'Choose a unique name'
                self.draw()
                return
            self.custom.setdefault(self.device[3], {})[name] = self.snapshot(self.device)
            self.selected = self.items.index(name)
            self.status = f'Saved {name} · {self.device[1]}'
        hw.save(self.custom_path, self.custom)
        self.prompt = None
        self.draw()

    def save_profile(self):
        name = self.items[self.selected]
        if name in self.local_presets:
            if self.draft:
                self.local_presets[name] = self.snapshot(self.device)
                hw.save(self.custom_path, self.custom)
                self.status = f'Updated {name} · {self.device[1]}'
            else:
                self.status = 'No readable controls'
        else:
            values = {d[3]: self.snapshot(d) for d in self.targets if self.drafts[d]}
            if values:
                self.profiles[name]['devices'].update(values)
                hw.save(hw.CONFIG, self.profiles)
            self.status = f'{name} saved for {len(values)} display(s)' if values else 'No readable controls'
        self.draw()

    def accept(self):
        if self.page == 2:
            if self.selected == 0:
                self.toggle()
            else:
                self.status = 'Use ← → to adjust. Times save automatically.'
                self.draw()
        elif self.page == 1:
            name = self.items[self.selected]
            devices = self.targets
            profile = self.profile(name)
            def finish(result):
                done, errors = result
                self.refresh(f'{name} · {len(done)} applied  ' + ' · '.join(errors), reset=done)
            self.run('Applying ' + name + '…', lambda: hw.apply(profile, devices), finish)
        elif self.draft:
            device = self.device
            changes = {k: v for k, v in self.draft.items() if self.reading[0][k] != v}
            if changes:
                self.run('Applying…', lambda: hw.write(device, changes, self.reading[1]),
                         lambda failed: self.refresh('Failed · ' + ', '.join(failed) if failed else 'Applied',
                                                     reset=[] if failed else [device]))
            else:
                self.status = 'No changes to apply'
                self.draw()
        else:
            self.refresh()

    def toggle(self):
        def work():
            if self.schedule == 'On':
                return timer('disable')
            (hw.RUNTIME / 'applied.json').unlink(missing_ok=True)
            return timer('enable')
        def finish(state):
            self.schedule = state
            self.status = 'Schedule ' + state
            if state == 'On':
                self.asyncio_loop.call_later(6, self.refresh_if_idle)
        self.run('Updating timer…', work, finish)

    def on_resize(self, new_size):
        super().on_resize(new_size)
        self.draw()

    def on_click(self, event):
        if not self.busy and self.prompt is None and event.buttons == MouseButton.LEFT:
            self.click_x = event.cell_x - self.left
            for start, stop, y, action in reversed(self.hits):
                if start <= self.click_x < stop and event.cell_y - self.top == y:
                    action()
                    return

    def on_key(self, event):
        if self.editing is not None:
            if not self.busy:
                for key in ('esc', 'enter', 'up', 'down', 'ctrl+p', 'ctrl+n', 'left', 'right', 'tab', 'shift+tab'):
                    if event.matches(key):
                        self.edit_key(key)
                        break
            return
        if self.prompt is not None:
            if event.matches('esc'):
                self.prompt = None
                self.status = ''
            elif event.matches('enter'):
                self.confirm_prompt()
                return
            elif event.matches('backspace') and self.prompt:
                self.prompt = self.prompt[:-1]
            self.draw()
            return
        if event.matches('esc'):
            if self.page and not self.busy:
                self.navigate(0)
            else:
                self.quit_loop(0)
        elif not self.busy:
            if event.matches('tab') or event.matches('shift+tab'):
                self.cycle(1 if event.matches('tab') else -1)
            elif event.matches('left') or event.matches('right'):
                self.step(self.selected, 1 if event.matches('right') else -1)
            elif event.matches('up') or event.matches('ctrl+p'):
                self.select(self.selected-1)
            elif event.matches('down') or event.matches('ctrl+n'):
                self.select(self.selected+1)
            elif event.matches('enter'):
                self.accept()

    def on_text(self, text, in_bracketed_paste=False):
        if self.prompt is not None:
            if isinstance(self.prompt, str):
                for char in text:
                    if char.isprintable() and wcswidth(self.prompt + char) <= 24:
                        self.prompt += char
                self.status = ''
                self.draw()
            return
        if in_bracketed_paste or len(text) != 1:
            return
        if self.editing is not None:
            if not self.busy:
                self.edit_key(text)
            return
        if text == 'q':
            self.quit_loop(0)
        elif not self.busy:
            if text in 'mpt':
                self.navigate('mpt'.index(text))
            elif text == 'r':
                self.reset()
            elif text == 'e' and self.page == 1:
                self.edit_profile()
            elif text == 'n' and self.page == 1:
                self.new_preset()
            elif text == 'd' and self.page == 1:
                self.delete_preset()
            elif text == 's' and self.page == 1:
                self.save_profile()
            elif text in '123456789' and int(text) <= len(self.devices):
                if self.page == 1:
                    self.scope(int(text))
                else:
                    self.navigate(0, int(text)-1)
            elif text in 'jk':
                self.select(self.selected + (1 if text == 'j' else -1))
            elif text in 'hl':
                self.step(self.selected, 1 if text == 'l' else -1)

    def on_interrupt(self):
        self.quit_loop(0)


def main(args):
    Loop().loop(Panel())


@result_handler()
def handle_result(args, answer, target_window_id, boss):
    pass
