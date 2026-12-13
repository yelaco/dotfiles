import json
import re
import sys
from functools import lru_cache

from kittens.tui.loop import Loop
from kittens.tui.operations import styled
from kitty.fast_data_types import wcswidth

from picker_ui import MUTED, SplitPicker, fit, padded


GROUP_NAMES = {'tabs': 'Tabs', 'panes': 'Panes', 'move-tab': 'Desktop windows', 'move-pane': 'Destinations'}


SGR = re.compile(r'\x1b\[([0-9:;]*)m')
CONTROL = re.compile(r'[\x00-\x1f\x7f-\x9f]')


def truecolor(base, rgb):
    return f'{base}:2:{rgb >> 16 & 255}:{rgb >> 8 & 255}:{rgb & 255}'


def palette_sgr(parameter, defaults, palette):
    if parameter in ('', '0'):
        return defaults
    if parameter == '39':
        return defaults[1]
    if parameter == '49':
        return defaults[2]
    if parameter.isdecimal():
        value = int(parameter)
        for start, base, offset in ((30, 38, 0), (40, 48, 0), (90, 38, 8), (100, 48, 8)):
            if start <= value < start + 8:
                return truecolor(base, palette[offset + value - start])
    elif parameter.startswith(('38:5:', '48:5:')):
        index = parameter[5:]
        if index.isdecimal() and int(index) < len(palette):
            return truecolor(parameter[:2], palette[int(index)])
    return parameter


def terminal_row(ansi, width, snapshot):
    default_fg = truecolor(38, snapshot['foreground'])
    default_bg = truecolor(48, snapshot['background'])
    defaults = ('0', default_fg, default_bg)
    parts = ['\x1b[' + ';'.join(defaults) + 'm']
    remaining = width
    for index, chunk in enumerate(SGR.split(ansi)):
        if index % 2:
            converted = []
            for parameter in chunk.split(';'):
                item = palette_sgr(parameter, defaults, snapshot['palette'])
                converted.extend(item if isinstance(item, tuple) else (item,))
            parts.append('\x1b[' + ';'.join(converted) + 'm')
        else:
            text = CONTROL.sub('', chunk)
            clipped = fit(text, remaining)
            remaining -= wcswidth(clipped)
            parts.append(clipped)
            if len(clipped) < len(text) or remaining <= 0:
                break
    parts.extend((f'\x1b[0;{default_bg}m', ' ' * remaining, '\x1b[0m'))
    return ''.join(parts)


class WindowPicker(SplitPicker):
    details_from_end = True

    def __init__(self, data):
        super().__init__(data['selected'])
        self.title = data['title']
        self.group_name = GROUP_NAMES[data['mode']]
        self.entries = data['entries']
        self.labels = [name for name, _ in self.entries]

    @lru_cache(maxsize=128)
    def preview_row(self, index, line, width):
        snapshot = self.entries[index][1]
        return terminal_row(snapshot['lines'][line], width, snapshot)

    def detail_page(self, width):
        name, snapshot = self.entries[self.selected]
        lines = snapshot['lines'] if snapshot else []
        if lines:
            first = self.detail_start(len(lines))
            rows = [self.preview_row(self.selected, line, width)
                    for line in range(first, min(len(lines), first + self.detail_height))]
        else:
            message = 'New destination' if snapshot is None else 'No terminal output'
            self.detail_start(1)
            rows = [styled(padded(' ' + message, width), fg=MUTED)]
        return f'Preview · {name}', rows


def main(args):
    picker = WindowPicker(json.load(sys.stdin))
    Loop().loop(picker)
    return picker.result


def handle_result(args, answer, target_window_id, boss):
    # The opener consumes the selection after Kitty removes the overlay.
    pass
