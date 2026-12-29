from functools import partial
import importlib.util
from pathlib import Path

from kittens.tui.handler import result_handler
from kittens.tui.loop import Loop, MouseButton
from kittens.tui.operations import styled
from kitty.constants import config_dir
from kitty.fast_data_types import add_timer, wcswidth

from picker_ui import ACCENT, MUTED, SELECTED, SplitPicker, fit, padded, text_rows


def _load_alias_module():
    path = Path(config_dir) / 'alias-picker.py'
    if not path.is_file() and '__file__' in globals():
        path = Path(__file__).with_name('alias-picker.py')
    spec = importlib.util.spec_from_file_location('alias_picker_shared', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_ALIAS_MOD = _load_alias_module()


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


def read_apps(directory):
    apps = {}
    for path in sorted(directory.glob('*.txt'), key=lambda p: p.name.casefold()):
        if path.name.startswith('.') or not path.is_file():
            continue
        name = ''.join(c for c in path.stem if c.isprintable())
        try:
            lines = path.read_text(encoding='utf-8').splitlines()
        except (OSError, UnicodeError):
            lines = ['Could not read this sheet. Check file permissions and UTF-8 encoding.']
        apps[name] = lines or ['This sheet is empty.']
    return apps


class ShortcutSheet(SplitPicker):
    title = 'Kitty shortcut cheat sheet'
    group_name = 'Aliases'
    shortcut_footer = '←/→ or 1-6  Tab    Ctrl+P/N  Section    PgUp/PgDn  Scroll    /  Search    Esc  Close'
    shortcut_small_footer = '←/→ or 1-6 · Ctrl+P/N · PgUp/PgDn · / · Esc'
    alias_footer = 'Ctrl+P/N  Alias    Tab  Category    /  Filter    Enter  Insert    Ctrl+E  Command    ←/→  Tab    Esc  Close'
    alias_small_footer = 'Ctrl+P/N · Tab: Cat · /: Filter · Enter/Ctrl+E · ←/→ · Esc'
    query = None

    def __init__(self, sections, initial_section=0):
        super().__init__()
        self.sections = sections
        self.shortcut_section_names = list(sections)
        self.section_names = [*self.shortcut_section_names, 'Aliases', 'Third-party']
        self.apps = read_apps(Path(config_dir) / 'cheatsheets' / 'third-party')
        self.app_names = list(self.apps)
        self.app_index = 0
        self.section_index = max(0, min(initial_section, len(self.section_names) - 1))
        self.previous_section = 0
        self.top_tab_clicks = []
        self.subtab_clicks = []

        self.alias_loaded = False
        self.alias_entries = []
        self.alias_categories = ['All']
        self.alias_load_error = ''
        self.alias_category_index = 0
        self.alias_query = ''
        self.alias_searching = False
        self.alias_filtered = []
        self.alias_selected = 0

        if self.is_alias_tab:
            self._ensure_aliases_loaded()
        else:
            self.selected = self.section_index

    @property
    def is_alias_tab(self):
        return self.section_index == len(self.shortcut_section_names)

    @property
    def is_app_tab(self):
        return self.section_index == len(self.shortcut_section_names) + 1

    @property
    def footer(self):
        if self.is_app_tab and self.query is None:
            return 'Tab / Shift+Tab  App    ←/→ or 1-6  Section    PgUp/PgDn  Scroll    /  Search    Esc  Close'
        return self.alias_footer if self.is_alias_tab else self.shortcut_footer

    @property
    def small_footer(self):
        if self.is_app_tab and self.query is None:
            return 'Tab: App · ←/→ · PgUp/PgDn · / · Esc'
        return self.alias_small_footer if self.is_alias_tab else self.shortcut_small_footer

    @property
    def active_alias_category(self):
        return self.alias_categories[self.alias_category_index]

    @property
    def labels(self):
        if self.is_alias_tab:
            if not self.alias_filtered:
                return ['No matching aliases']
            if self.active_alias_category == 'All':
                return [f'{e.name}  [{e.category}]' for e in self.alias_filtered]
            return [e.name for e in self.alias_filtered]
        return ['Search results'] if self.query is not None else self.shortcut_section_names

    def _ensure_aliases_loaded(self):
        if self.alias_loaded:
            return
        self.alias_entries, self.alias_categories, self.alias_load_error = _ALIAS_MOD.load_aliases()
        self.alias_loaded = True
        self._apply_alias_filter(reset_selection=True)

    def _apply_alias_filter(self, reset_selection=True):
        cat = self.active_alias_category
        pool = self.alias_entries if cat == 'All' else [e for e in self.alias_entries if e.category == cat]
        tokens = self.alias_query.strip().casefold().split()
        if not tokens:
            self.alias_filtered = list(pool)
        else:
            scored = []
            for entry in pool:
                rank = _ALIAS_MOD.score_entry(entry, tokens)
                if rank is not None:
                    scored.append((rank, entry))
            scored.sort(key=lambda pair: pair[0])
            self.alias_filtered = [entry for _, entry in scored]

        if reset_selection or not self.alias_filtered:
            self.alias_selected = 0
        else:
            self.alias_selected = min(self.alias_selected, len(self.alias_filtered) - 1)
        if self.is_alias_tab:
            self.selected = self.alias_selected
        self.detail_offset = 0

    def _alias_category_counts(self):
        counts = {'All': len(self.alias_entries)}
        for entry in self.alias_entries:
            counts[entry.category] = counts.get(entry.category, 0) + 1
        return counts

    def _render_tab_bar(self, y, tab_specs, active_idx, width, click_list):
        click_list.clear()
        if not tab_specs or width < 1:
            return

        total_width = sum(w for _, _, w in tab_specs) + max(0, len(tab_specs) - 1)
        if total_width <= width:
            visible = tab_specs
        else:
            visible = [tab_specs[active_idx]]
            used = visible[0][2]
            left = active_idx - 1
            right = active_idx + 1
            while left >= 0 or right < len(tab_specs):
                progressed = False
                if right < len(tab_specs):
                    cand = tab_specs[right]
                    if used + 1 + cand[2] <= width - 4:
                        visible.append(cand)
                        used += 1 + cand[2]
                        right += 1
                        progressed = True
                if left >= 0:
                    cand = tab_specs[left]
                    if used + 1 + cand[2] <= width - 4:
                        visible.insert(0, cand)
                        used += 1 + cand[2]
                        left -= 1
                        progressed = True
                if not progressed:
                    break

        x = 0
        if visible[0][0] > 0 and x + 2 <= width:
            self.paint(x, y, styled('‹ ', fg=MUTED))
            x += 2
        for pos_idx, (idx, label, w) in enumerate(visible):
            if pos_idx > 0:
                if x + 1 > width:
                    break
                self.paint(x, y, ' ')
                x += 1
            if x + w > width:
                short = fit(label, width - x)
                if short:
                    sw = wcswidth(short)
                    if idx == active_idx:
                        self.paint(x, y, styled(short, fg=ACCENT, bg=SELECTED, bold=True))
                    else:
                        self.paint(x, y, styled(short, fg=MUTED))
                    click_list.append((x, x + sw, idx))
                    x += sw
                break
            if idx == active_idx:
                self.paint(x, y, styled(label, fg=ACCENT, bg=SELECTED, bold=True))
            else:
                self.paint(x, y, styled(label, fg=MUTED))
            click_list.append((x, x + w, idx))
            x += w
        if visible[-1][0] < len(tab_specs) - 1 and x + 2 <= width:
            self.paint(x, y, styled(' ›', fg=MUTED))

    def _draw_top_tabs(self, width):
        specs = []
        for idx, name in enumerate(self.section_names):
            label = f' {idx + 1}:{name} '
            specs.append((idx, label, wcswidth(label)))
        self._render_tab_bar(1, specs, self.section_index, width, self.top_tab_clicks)

    def _draw_alias_subtabs(self, width):
        counts = self._alias_category_counts()
        specs = []
        for idx, cat in enumerate(self.alias_categories):
            label = f' {cat} ({counts.get(cat, 0)}) '
            specs.append((idx, label, wcswidth(label)))
        self._render_tab_bar(2, specs, self.alias_category_index, width, self.subtab_clicks)

    def _draw_alias_search_bar(self, width):
        prompt = ' / '
        if width <= len(prompt):
            self.paint(0, 3, styled(fit(prompt, width), fg=ACCENT, bold=True))
            return
        self.paint(0, 3, styled(prompt, fg=ACCENT, bold=True))
        avail = width - len(prompt)
        if self.alias_searching:
            shown = fit(self.alias_query, max(0, avail - 1))
            self.paint(len(prompt), 3, styled(shown, bold=True) + styled('▏', fg=ACCENT))
        elif self.alias_query:
            text = fit(f'{self.alias_query}  (/ to edit, Esc to clear)', avail)
            self.paint(len(prompt), 3, styled(text, fg=ACCENT))
        else:
            placeholder = fit('Press / to filter aliases, Tab for category, Enter to insert...', avail)
            self.paint(len(prompt), 3, styled(placeholder, fg=MUTED))

    def detail_rows(self, width):
        if self.is_alias_tab:
            return self._alias_detail_rows(width)

        if self.query is None:
            if self.is_app_tab:
                if not self.app_names:
                    return 'Third-party', text_rows(['Add a .txt file in ~/.config/kitty/cheatsheets/third-party/'], width)
                name = self.app_names[self.app_index]
                return name, text_rows(self.apps[name], width)
            name = self.shortcut_section_names[self.section_index]
            return name, text_rows(self.sections[name], width)

        query = self.query.strip().casefold()
        if not query:
            return 'Search', text_rows(['Type a shortcut or action name.'], width)
        lines = []
        for name, section in self.sections.items():
            matches = [line for line in section if query in line.casefold()]
            if matches:
                lines.extend([name, *matches, ''])
        for name, section in self.apps.items():
            matches = section if query in name.casefold() else [line for line in section if query in line.casefold()]
            if matches:
                lines.extend([f'Third-party · {name}', *matches, ''])
        return f'Search · {self.query}', text_rows(lines or ['No matches'], width)

    def _alias_detail_rows(self, width):
        width = max(1, width)
        if not self.alias_filtered:
            lines = [self.alias_load_error] if self.alias_load_error else [
                'No aliases match the current filter.',
                '',
                'Press Ctrl+U or Esc to clear the search query, or Tab to switch category.',
            ]
            return 'Details', text_rows(lines, width)

        entry = self.alias_filtered[self.alias_selected]
        rows = []

        def add_kv(label, value, highlight_val=False):
            if width >= 16:
                prefix = padded(f'{label}:', 10)
                val_lines = _ALIAS_MOD.wrapped_lines(value, width - 10)
                first = styled(prefix, fg=MUTED) + (
                    styled(padded(val_lines[0], width - 10), fg=ACCENT, bold=True)
                    if highlight_val else padded(val_lines[0], width - 10)
                )
                rows.append(first)
                indent = ' ' * 10
                for cont in val_lines[1:]:
                    rows.append(indent + padded(cont, width - 10))
            else:
                rows.extend(text_rows([f'{label}: {value}'], width))

        add_kv('Category', entry.category, highlight_val=True)
        add_kv('Source', entry.source)
        rows.append(' ' * width)

        if entry.description:
            rows.append(styled(padded('Description', width), fg=ACCENT, bold=True))
            rows.extend(text_rows([entry.description], width))
            rows.append(' ' * width)

        rows.append(styled(padded('Expansion', width), fg=ACCENT, bold=True))
        rows.extend(text_rows([entry.command], width))
        rows.append(' ' * width)

        rows.append(styled(padded('Actions', width), fg=ACCENT, bold=True))
        for hint in (
            'Enter   Insert alias name into shell',
            'Ctrl+E  Insert expanded command into shell',
        ):
            for line in _ALIAS_MOD.wrapped_lines(hint, width):
                rows.append(styled(padded(line, width), fg=MUTED))

        return entry.name, rows

    @SplitPicker.atomic_update
    def draw(self):
        labels = self.labels
        height = self.screen_size.rows
        width = max(1, self.screen_size.cols - 1)
        self.click_rows.clear()
        self.top_tab_clicks.clear()
        self.subtab_clicks.clear()
        self.detail_height = 0
        self.cmd.clear_screen()

        if self.is_alias_tab:
            header_title = f'{self.title} · Aliases'
            count = f'{self.alias_selected + 1}/{len(self.alias_filtered)}' if self.alias_filtered else '0/0'
        else:
            header_title = self.title
            count = 'Search' if self.query is not None else f'{self.section_index + 1}/{len(self.section_names)}'

        title_width = max(1, width - len(count) - 1)
        self.paint(0, 0, styled(padded(header_title, title_width), fg=ACCENT, bold=True))
        if width > len(count) + 2:
            self.paint(width - len(count), 0, styled(count, fg=MUTED))

        self.draw_body(labels, width, height - 2)

        if height >= 2:
            hint = self.footer if width >= wcswidth(self.footer) else self.small_footer
            self.paint(0, height - 1, styled(fit(hint, width), fg=MUTED))

    def draw_body(self, labels, width, height):
        if width < 1 or height < 1:
            return

        if not self.is_alias_tab:
            if width >= 8 and height >= 4:
                if self.query is None:
                    self._draw_top_tabs(width)
                    if self.is_app_tab and len(self.app_names) > 1 and height >= 5:
                        specs = [(i, f' {name} ', wcswidth(name) + 2) for i, name in enumerate(self.app_names)]
                        self._render_tab_bar(2, specs, self.app_index, width, self.subtab_clicks)
                        self.details_panel(0, 3, width, height - 2)
                    else:
                        self.details_panel(0, 2, width, height - 1)
                else:
                    self.details_panel(0, 1, width, height)
            elif height >= 1:
                self.paint(0, 1, fit(self.section_names[self.section_index], width))
            return

        if height >= 2:
            self._draw_top_tabs(width)
        if height >= 3:
            self._draw_alias_subtabs(width)
        if height >= 4:
            self._draw_alias_search_bar(width)

        body_y = 4
        body_height = height - 3
        if width >= 62 and body_height >= 3:
            sidebar = min(34, max(22, width // 3))
            self.targets(labels, 0, body_y, sidebar, body_height)
            self.details_panel(sidebar + 2, body_y, width - sidebar - 2, body_height)
        elif width >= 8 and body_height >= 7:
            list_height = min(max(3, len(labels) + 2), body_height // 2)
            self.targets(labels, 0, body_y, width, list_height)
            self.details_panel(0, body_y + list_height, width, body_height - list_height)
        elif width >= 8 and body_height >= 3:
            self.targets(labels, 0, body_y, width, body_height)
        elif body_height >= 1:
            self.paint(0, body_y, fit(labels[self.selected], width))

    def set_section(self, index):
        if not (0 <= index < len(self.section_names)):
            return
        self.section_index = index
        self.query = None
        self.detail_offset = 0
        if self.is_alias_tab:
            self._ensure_aliases_loaded()
            self.selected = self.alias_selected
        else:
            self.alias_searching = False
            self.selected = index
        self.draw()

    def highlight(self, index):
        if self.is_alias_tab:
            self.selected = index % len(self.labels)
            self.alias_selected = self.selected
            self.detail_offset = 0
            self.draw()
        else:
            self.set_section(index % len(self.section_names))

    def set_app(self, index):
        if self.app_names:
            self.app_index = index % len(self.app_names)
            self.detail_offset = 0
            self.draw()

    def switch_alias_category(self, delta):
        if not self.alias_categories:
            return
        self.alias_category_index = (self.alias_category_index + delta) % len(self.alias_categories)
        self._apply_alias_filter(reset_selection=True)
        self.draw()

    def set_alias_category(self, index):
        if 0 <= index < len(self.alias_categories):
            self.alias_category_index = index
            self._apply_alias_filter(reset_selection=True)
            self.draw()

    def accept(self):
        if self.is_alias_tab:
            if self.alias_filtered:
                self.result = self.alias_filtered[self.alias_selected].name
                self.quit_loop(0)
        elif self.detail_height:
            self.detail_offset += self.detail_height
            self.draw()

    def accept_expanded(self):
        if self.is_alias_tab and self.alias_filtered:
            self.result = self.alias_filtered[self.alias_selected].command
            self.quit_loop(0)

    def on_text(self, text, in_bracketed_paste=False):
        if self.is_alias_tab:
            if self.alias_searching:
                added = ''.join(ch for ch in text if ch.isprintable() and ch not in '\r\n\t')
                if added:
                    self.alias_query += added
                    self._apply_alias_filter(reset_selection=True)
                    self.draw()
            elif not in_bracketed_paste:
                if text == '/':
                    self.alias_searching = True
                    self.draw()
                elif text == 'q':
                    self.quit_loop(0)
                elif text in ('1', '2', '3', '4', '5', '6'):
                    self.set_section(int(text) - 1)
            return

        if self.query is not None:
            self.query += ''.join(char for char in text if char.isprintable())
            self.detail_offset = 0
            self.draw()
        elif not in_bracketed_paste:
            if text == '/':
                self.previous_section = self.section_index
                self.query = ''
                self.selected = 0
                self.detail_offset = 0
                self.draw()
            elif text == 'q':
                self.quit_loop(0)
            elif text in ('1', '2', '3', '4', '5', '6'):
                self.set_section(int(text) - 1)

    def on_key(self, event):
        if self.is_alias_tab:
            if event.matches('tab'):
                self.switch_alias_category(1)
            elif event.matches('shift+tab'):
                self.switch_alias_category(-1)
            elif event.matches('ctrl+e'):
                self.accept_expanded()
            elif event.matches('ctrl+u'):
                if self.alias_query:
                    self.alias_query = ''
                    self._apply_alias_filter(reset_selection=True)
                    self.draw()
            elif event.matches('backspace'):
                if self.alias_query:
                    self.alias_query = self.alias_query[:-1]
                    self._apply_alias_filter(reset_selection=True)
                    self.draw()
            elif event.matches('esc'):
                if self.alias_query:
                    self.alias_query = ''
                    self._apply_alias_filter(reset_selection=True)
                    self.draw()
                elif self.alias_searching:
                    self.alias_searching = False
                    self.draw()
                else:
                    self.quit_loop(0)
            elif not self.alias_searching and event.matches('left'):
                self.set_section((self.section_index - 1) % len(self.section_names))
            elif not self.alias_searching and event.matches('right'):
                self.set_section((self.section_index + 1) % len(self.section_names))
            else:
                super().on_key(event)
            return

        if self.is_app_tab and self.query is None and event.matches('tab'):
            self.set_app(self.app_index + 1)
        elif self.is_app_tab and self.query is None and event.matches('shift+tab'):
            self.set_app(self.app_index - 1)
        elif self.query is not None and event.matches('backspace'):
            self.query = self.query[:-1]
            self.detail_offset = 0
            self.draw()
        elif self.query is not None and event.matches('esc'):
            self.query = None
            self.set_section(self.previous_section)
        elif self.query is None and event.matches('left'):
            self.set_section((self.section_index - 1) % len(self.section_names))
        elif self.query is None and event.matches('right'):
            self.set_section((self.section_index + 1) % len(self.section_names))
        else:
            super().on_key(event)

    def on_click(self, event):
        if event.buttons == MouseButton.LEFT:
            if event.cell_y == 1 and (self.is_alias_tab or self.query is None):
                for left, right, tab_idx in self.top_tab_clicks:
                    if left <= event.cell_x < right:
                        self.set_section(tab_idx)
                        return
            elif event.cell_y == 2:
                for left, right, cat_idx in self.subtab_clicks:
                    if left <= event.cell_x < right:
                        if self.is_alias_tab:
                            self.set_alias_category(cat_idx)
                        else:
                            self.set_app(cat_idx)
                        return
        super().on_click(event)


def main(args):
    sections = read_sections(Path(config_dir) / 'shortcuts.txt')
    initial_section = len(sections) if len(args) > 1 and args[1] == 'aliases' else 0
    sheet = ShortcutSheet(sections, initial_section=initial_section)
    Loop().loop(sheet)
    return sheet.result


@result_handler()
def handle_result(args, selected_text, target_window_id, boss):
    if selected_text:
        add_timer(partial(_ALIAS_MOD.insert_text, boss, target_window_id, selected_text), 0, False)
