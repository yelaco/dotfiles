from pathlib import Path

from kittens.tui.loop import Loop
from kittens.tui.operations import styled
from kitty.constants import config_dir

from picker_ui import ACCENT, MUTED, SELECTED, SplitPicker, fit, text_rows


def read_sections(path):
    source = path.read_text().splitlines()
    sections = {}
    heading = None
    for line in source[1:]:
        line = line.rstrip()
        if line and line.isupper():
            heading = line.title()
            sections[heading] = []
        elif heading is not None:
            sections[heading].append(line)
    return {name: '\n'.join(lines).strip('\n').splitlines() for name, lines in sections.items()}


class ShortcutSheet(SplitPicker):
    title = 'Kitty shortcut cheat sheet'
    group_name = 'Sections'
    footer = 'Ctrl+P/N  Section    PgUp/PgDn  Scroll    /  Search    Esc  Close'
    small_footer = 'Ctrl+P/N · PgUp/PgDn · / · Esc'
    query = None

    def __init__(self, sections):
        super().__init__()
        self.sections = sections
        self.section_names = list(sections)

    @property
    def labels(self):
        return ['Search results'] if self.query is not None else self.section_names

    def detail_rows(self, width):
        if self.query is None:
            name = self.section_names[self.selected]
            return name, text_rows(self.sections[name], width)

        query = self.query.strip().casefold()
        if not query:
            return 'Search', text_rows(['Type a shortcut or action name.'], width)
        lines = []
        for name, section in self.sections.items():
            matches = [line for line in section if query in line.casefold()]
            if matches:
                lines.extend([name, *matches, ''])
        return f'Search · {self.query}', text_rows(lines or ['No matches'], width)

    def draw_body(self, labels, width, height):
        if width >= 8 and height >= 4:
            if self.query is None:
                names = ('Custom', 'Without prefix', 'Which Key', 'Built-ins')
                if width >= 49 and len(names) == len(labels):
                    bar = ' '.join(styled(f' {name} ', fg=ACCENT if index == self.selected else MUTED,
                                          bg=SELECTED if index == self.selected else None)
                                   for index, name in enumerate(names))
                else:
                    bar = styled(fit(f'‹ {labels[self.selected]} ›', width), fg=ACCENT)
                self.paint(0, 1, bar)
                self.details_panel(0, 2, width, height - 1)
            else:
                self.details_panel(0, 1, width, height)
        elif height >= 1:
            self.paint(0, 1, fit(labels[self.selected], width))

    def accept(self):
        if self.detail_height:
            self.detail_offset += self.detail_height
            self.draw()

    def on_text(self, text, in_bracketed_paste=False):
        if self.query is not None:
            self.query += ''.join(char for char in text if char.isprintable())
            self.detail_offset = 0
            self.draw()
        elif not in_bracketed_paste and text == '/':
            self.previous_section = self.selected
            self.query = ''
            self.highlight(0)
        elif not in_bracketed_paste and text == 'q':
            self.quit_loop(0)

    def on_key(self, event):
        if self.query is not None and event.matches('backspace'):
            self.query = self.query[:-1]
            self.detail_offset = 0
            self.draw()
        elif self.query is not None and event.matches('esc'):
            self.query = None
            self.highlight(self.previous_section)
        else:
            super().on_key(event)


def main(args):
    sections = read_sections(Path(config_dir) / 'shortcuts.txt')
    Loop().loop(ShortcutSheet(sections))
