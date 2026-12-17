from dataclasses import dataclass
from functools import partial
import json
import os
from pathlib import Path
import re
import subprocess
from textwrap import wrap

from kittens.tui.handler import result_handler
from kittens.tui.loop import Loop, MouseButton
from kittens.tui.operations import styled
from kitty.fast_data_types import add_timer, wcswidth

from picker_ui import ACCENT, MUTED, SELECTED, SplitPicker, fit, padded, text_rows


SENTINEL = '__KITTY_ALIAS_BEGIN__'
ALIAS_DEF_RE = re.compile(r'\balias\s+(?:--\s+)?([^\s=]+)=')

PERSONAL_DESCRIPTIONS = {
    'ls': 'List directory contents with eza (icons, directories first).',
    'l': 'Long listing with eza, icons, and git status.',
    'll': 'Long listing with human-readable sizes and git status.',
    'la': 'Long listing including hidden files and git status.',
    'lla': 'Long listing with human-readable sizes, hidden files, and git status.',
    'lt': 'Two-level directory tree view with eza.',
    'lta': 'Two-level directory tree view including hidden files.',
    'oldls': 'Invoke standard GNU ls with color output.',
    'vim': 'Launch Neovim.',
    'vi': 'Launch Neovim.',
    'v': 'Launch Neovim.',
    'oldvim': 'Launch classic Vim.',
    'grep': 'Search text with colorized match highlights.',
    'fgrep': 'Search fixed strings with colorized match highlights.',
    'egrep': 'Search extended regular expressions with colorized highlights.',
    'alert': 'Send a desktop notification when a long-running command finishes.',
    'pacman': 'Run pacman with colorized output.',
    'tree': 'Display directory tree with directories listed first.',
    'dmesg': 'Print kernel ring buffer with human timestamps and colors.',
    'free': 'Show memory usage in human-readable units with totals.',
    'sudo': 'Run a command as root while preserving shell alias expansion.',
}


@dataclass(frozen=True)
class AliasEntry:
    name: str
    command: str
    category: str
    description: str
    source: str


def parse_bash_aliases(output):
    """Parse Bash `alias` output after SENTINEL into an ordered {name: command} dict."""
    marker = f'{SENTINEL}\n'
    idx = output.find(marker)
    if idx != -1:
        text = output[idx + len(marker):]
    elif SENTINEL in output:
        text = output.split(SENTINEL, 1)[1].lstrip('\r\n')
    else:
        text = output

    aliases = {}
    pos = 0
    length = len(text)
    while pos < length:
        if text[pos] == '\n':
            pos += 1
            continue
        if not text.startswith('alias ', pos):
            next_nl = text.find('\n', pos)
            if next_nl == -1:
                break
            pos = next_nl + 1
            continue

        pos += len('alias ')
        if text.startswith('-- ', pos):
            pos += len('-- ')

        eq_pos = text.find('=', pos)
        if eq_pos == -1:
            break
        name = text[pos:eq_pos].strip()
        pos = eq_pos + 1

        if pos < length and text[pos] == "'":
            pos += 1
            chars = []
            while pos < length:
                if text.startswith("'\\''", pos):
                    chars.append("'")
                    pos += 4
                elif text[pos] == "'":
                    pos += 1
                    break
                else:
                    chars.append(text[pos])
                    pos += 1
            value = ''.join(chars)
            next_nl = text.find('\n', pos)
            pos = length if next_nl == -1 else next_nl + 1
        else:
            next_nl = text.find('\n', pos)
            if next_nl == -1:
                value = text[pos:]
                pos = length
            else:
                value = text[pos:next_nl]
                pos = next_nl + 1

        if name:
            aliases[name] = value

    return aliases


def load_live_aliases():
    """Query an interactive Bash subshell for all currently defined aliases."""
    env = os.environ.copy()
    env['BASH_FASTFETCH'] = '0'
    env['BASH_AUTO_TMUX'] = '0'
    env['TERM'] = 'xterm-256color'
    try:
        proc = subprocess.run(
            ['bash', '-ic', f'printf "\\n{SENTINEL}\\n"; alias'],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=5,
            env=env,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {}, f'Failed to load aliases from bash: {exc}'

    aliases = parse_bash_aliases(proc.stdout)
    if not aliases and proc.returncode != 0:
        err = (proc.stderr or '').strip()
        return {}, err or f'bash exited with status {proc.returncode}'
    return aliases, ''


def load_aba_metadata():
    """Load alias category/description metadata from ~/.awesome-bash-alias/metadata.json."""
    meta_path = Path.home() / '.awesome-bash-alias' / 'metadata.json'
    try:
        data = json.loads(meta_path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return {}

    result = {}
    for item in data:
        if isinstance(item, dict) and item.get('type') == 'alias' and item.get('name'):
            result[item['name']] = item
    return result


def load_personal_sources():
    """Map alias names defined in personal bash config files to display source paths."""
    sources = {}
    candidates = []

    bashrc_path = Path.home() / '.bashrc'
    try:
        resolved_bashrc = bashrc_path.resolve()
    except OSError:
        resolved_bashrc = bashrc_path

    conf_dir = resolved_bashrc.parent / 'conf.d'
    if conf_dir.is_dir():
        for path in sorted(conf_dir.glob('*.bash')):
            if path.name == '40-plugins.bash':
                continue
            label = f'bash/conf.d/{path.name}'
            candidates.append((path, label))

    for name in ('.bash_aliases', '.bashrc.local'):
        candidates.append((Path.home() / name, f'~/{name}'))

    for path, label in candidates:
        try:
            lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
        except OSError:
            continue
        for line in lines:
            stripped = line.lstrip()
            if not stripped or stripped.startswith('#'):
                continue
            for match in ALIAS_DEF_RE.finditer(line):
                alias_name = match.group(1).strip("'\"")
                if alias_name:
                    sources[alias_name] = label

    return sources


def load_aliases():
    """Build sorted AliasEntry objects and category tabs from live bash + metadata."""
    live, load_error = load_live_aliases()
    aba_meta = load_aba_metadata()
    personal_sources = load_personal_sources()

    entries = []
    other_categories = set()
    for name, command in live.items():
        if name in personal_sources:
            category = 'Personal'
            source = personal_sources[name]
            description = PERSONAL_DESCRIPTIONS.get(name, f'Defined in {source}.')
        elif name in aba_meta:
            meta = aba_meta[name]
            category = meta.get('category') or 'Other'
            description = meta.get('description') or ''
            rel_file = meta.get('file') or 'aliases.sh'
            source = f'~/.awesome-bash-alias/{rel_file}'
            other_categories.add(category)
        else:
            category = 'Personal'
            source = 'Interactive shell'
            description = PERSONAL_DESCRIPTIONS.get(name, 'Defined in interactive shell.')

        entries.append(AliasEntry(
            name=name,
            command=command,
            category=category,
            description=description,
            source=source,
        ))

    entries.sort(key=lambda e: (e.category != 'Personal', e.name.casefold()))

    categories = ['All']
    if any(e.category == 'Personal' for e in entries):
        categories.append('Personal')
    for cat in sorted(other_categories, key=str.casefold):
        if cat not in categories:
            categories.append(cat)

    return entries, categories, load_error


def score_entry(entry, tokens):
    """Return match priority tuple (lower is better), or None if tokens do not match."""
    name_cf = entry.name.casefold()
    cmd_cf = entry.command.casefold()
    cat_cf = entry.category.casefold()
    desc_cf = entry.description.casefold()
    haystack = f'{name_cf} {cmd_cf} {cat_cf} {desc_cf}'

    if not all(tok in haystack for tok in tokens):
        return None

    joined = ' '.join(tokens)
    if name_cf == joined:
        rank = 0
    elif name_cf.startswith(joined):
        rank = 1
    elif joined in name_cf:
        rank = 2
    elif all(tok in name_cf for tok in tokens):
        rank = 3
    else:
        rank = 4
    return (rank, entry.category != 'Personal', name_cf)


def wrapped_lines(text, width):
    """Wrap text into plain lines of at most `width` columns while preserving newlines."""
    width = max(1, width)
    out = []
    for raw in text.splitlines() or ['']:
        clean = ''.join(ch for ch in raw.expandtabs(4) if ch.isprintable())
        out.extend(wrap(clean, width) or [''])
    return out


class AliasPicker(SplitPicker):
    title = 'Bash aliases'
    group_name = 'Aliases'
    footer = 'Type  Filter    Ctrl+P/N  Move    Tab  Category    Enter  Insert alias    Ctrl+E  Insert command    Esc  Clear/Close'
    small_footer = 'Type: Filter · Ctrl+P/N · Tab: Cat · Enter/Ctrl+E · Esc'

    def __init__(self, entries, categories, load_error=''):
        super().__init__()
        self.entries = entries
        self.categories = categories
        self.load_error = load_error
        self.category_index = 0
        self.query = ''
        self.filtered = list(entries)
        self.tab_clicks = []
        self._apply_filter(reset_selection=True)

    @property
    def active_category(self):
        return self.categories[self.category_index]

    @property
    def labels(self):
        if not self.filtered:
            return ['No matching aliases']
        if self.active_category == 'All':
            return [f'{e.name}  [{e.category}]' for e in self.filtered]
        return [e.name for e in self.filtered]

    def _category_pool(self):
        cat = self.active_category
        if cat == 'All':
            return self.entries
        return [e for e in self.entries if e.category == cat]

    def _apply_filter(self, reset_selection=True):
        pool = self._category_pool()
        tokens = self.query.strip().casefold().split()
        if not tokens:
            self.filtered = list(pool)
        else:
            scored = []
            for entry in pool:
                rank = score_entry(entry, tokens)
                if rank is not None:
                    scored.append((rank, entry))
            scored.sort(key=lambda pair: pair[0])
            self.filtered = [entry for _, entry in scored]

        if reset_selection or not self.filtered:
            self.selected = 0
        else:
            self.selected = min(self.selected, len(self.filtered) - 1)
        self.detail_offset = 0

    def _category_counts(self):
        counts = {'All': len(self.entries)}
        for entry in self.entries:
            counts[entry.category] = counts.get(entry.category, 0) + 1
        return counts

    def draw_tabs(self, width):
        self.tab_clicks.clear()
        counts = self._category_counts()
        tab_specs = []
        for idx, cat in enumerate(self.categories):
            text = f' {cat} ({counts.get(cat, 0)}) '
            tab_specs.append((idx, text, wcswidth(text)))

        total_width = sum(w for _, _, w in tab_specs) + max(0, len(tab_specs) - 1)
        if total_width <= width:
            visible = tab_specs
        else:
            visible = [tab_specs[self.category_index]]
            used = visible[0][2]
            left = self.category_index - 1
            right = self.category_index + 1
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
            self.paint(x, 1, styled('‹ ', fg=MUTED))
            x += 2
        for pos_idx, (cat_idx, label, w) in enumerate(visible):
            if pos_idx > 0:
                if x + 1 > width:
                    break
                self.paint(x, 1, ' ')
                x += 1
            if x + w > width:
                short = fit(label, width - x)
                if short:
                    sw = wcswidth(short)
                    if cat_idx == self.category_index:
                        self.paint(x, 1, styled(short, fg=ACCENT, bg=SELECTED, bold=True))
                    else:
                        self.paint(x, 1, styled(short, fg=MUTED))
                    self.tab_clicks.append((x, x + sw, cat_idx))
                    x += sw
                break
            if cat_idx == self.category_index:
                self.paint(x, 1, styled(label, fg=ACCENT, bg=SELECTED, bold=True))
            else:
                self.paint(x, 1, styled(label, fg=MUTED))
            self.tab_clicks.append((x, x + w, cat_idx))
            x += w
        if visible[-1][0] < len(tab_specs) - 1 and x + 2 <= width:
            self.paint(x, 1, styled(' ›', fg=MUTED))

    def draw_search_bar(self, width):
        prompt = ' / '
        if width <= len(prompt):
            self.paint(0, 2, styled(fit(prompt, width), fg=ACCENT, bold=True))
            return
        self.paint(0, 2, styled(prompt, fg=ACCENT, bold=True))
        avail = width - len(prompt)
        if self.query:
            shown = fit(self.query, max(0, avail - 1))
            self.paint(len(prompt), 2, styled(shown, bold=True) + styled('▏', fg=ACCENT))
        else:
            placeholder = fit('Type to filter by name, command, or description...', avail)
            self.paint(len(prompt), 2, styled(placeholder, fg=MUTED))

    @SplitPicker.atomic_update
    def draw(self):
        labels = self.labels
        height = self.screen_size.rows
        width = max(1, self.screen_size.cols - 1)
        self.click_rows.clear()
        self.tab_clicks.clear()
        self.detail_height = 0
        self.cmd.clear_screen()

        count = f'{self.selected + 1}/{len(self.filtered)}' if self.filtered else '0/0'
        title_width = max(1, width - len(count) - 1)
        self.paint(0, 0, styled(padded(self.title, title_width), fg=ACCENT, bold=True))
        if width > len(count) + 2:
            self.paint(width - len(count), 0, styled(count, fg=MUTED))

        self.draw_body(labels, width, height - 2)

        if height >= 2:
            hint = self.footer if width >= wcswidth(self.footer) else self.small_footer
            self.paint(0, height - 1, styled(fit(hint, width), fg=MUTED))

    def draw_body(self, labels, width, height):
        if height < 1 or width < 1:
            return
        if height >= 2:
            self.draw_tabs(width)
        if height >= 3:
            self.draw_search_bar(width)

        body_y = 3
        body_height = height - 2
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

    def detail_rows(self, width):
        width = max(1, width)
        if not self.filtered:
            lines = [self.load_error] if self.load_error else [
                'No aliases match the current filter.',
                '',
                'Press Ctrl+U or Esc to clear the search query, or Tab to switch category.',
            ]
            return 'Details', text_rows(lines, width)

        entry = self.filtered[self.selected]
        rows = []

        def add_kv(label, value, highlight_val=False):
            if width >= 16:
                prefix = padded(f'{label}:', 10)
                val_lines = wrapped_lines(value, width - 10)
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
            for line in wrapped_lines(hint, width):
                rows.append(styled(padded(line, width), fg=MUTED))

        return entry.name, rows

    def switch_category(self, delta):
        if not self.categories:
            return
        self.category_index = (self.category_index + delta) % len(self.categories)
        self._apply_filter(reset_selection=True)
        self.draw()

    def set_category(self, index):
        if 0 <= index < len(self.categories):
            self.category_index = index
            self._apply_filter(reset_selection=True)
            self.draw()

    def accept(self):
        if self.filtered:
            self.result = self.filtered[self.selected].name
            self.quit_loop(0)

    def accept_expanded(self):
        if self.filtered:
            self.result = self.filtered[self.selected].command
            self.quit_loop(0)

    def on_text(self, text, in_bracketed_paste=False):
        added = ''.join(ch for ch in text if ch.isprintable() and ch not in '\r\n\t')
        if added:
            self.query += added
            self._apply_filter(reset_selection=True)
            self.draw()

    def on_key(self, event):
        if event.matches('tab') or event.matches('right'):
            self.switch_category(1)
        elif event.matches('shift+tab') or event.matches('left'):
            self.switch_category(-1)
        elif event.matches('backspace'):
            if self.query:
                self.query = self.query[:-1]
                self._apply_filter(reset_selection=True)
                self.draw()
        elif event.matches('ctrl+u'):
            if self.query:
                self.query = ''
                self._apply_filter(reset_selection=True)
                self.draw()
        elif event.matches('ctrl+e'):
            self.accept_expanded()
        elif event.matches('esc'):
            if self.query:
                self.query = ''
                self._apply_filter(reset_selection=True)
                self.draw()
            else:
                self.quit_loop(0)
        else:
            super().on_key(event)

    def on_click(self, event):
        if event.buttons == MouseButton.LEFT and event.cell_y == 1:
            for left, right, cat_idx in self.tab_clicks:
                if left <= event.cell_x < right:
                    self.set_category(cat_idx)
                    return
        super().on_click(event)


def main(args):
    entries, categories, load_error = load_aliases()
    picker = AliasPicker(entries, categories, load_error)
    Loop().loop(picker)
    return picker.result


def insert_text(boss, window_id, text, timer_id):
    window = boss.window_id_map.get(window_id)
    if window is not None and boss.active_window is window:
        window.paste_text(text)


@result_handler()
def handle_result(args, selected_text, target_window_id, boss):
    if selected_text:
        add_timer(partial(insert_text, boss, target_window_id, selected_text), 0, False)
