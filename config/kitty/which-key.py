from functools import partial

from kittens.tui.handler import result_handler
from kittens.tui.loop import Loop

from picker_ui import SplitPicker, fit


# Each row has a menu key, a label, and a shortcut after Ctrl+A.
# @ opens a submenu. ! runs a Kitty action available directly from the menu.
MENUS = {
    '': (
        ('w', 'Windows and tabs', '@Windows and tabs'),
        ('p', 'Panes', '@Panes'),
        ('b', 'Scrollback', '@Scrollback'),
        ('y', 'Copy and links', '@Copy and links'),
        ('s', 'Sessions', '@Sessions'),
        ('c', 'New tab', 'c'),
        ('%', 'Split side by side', 'shift+5'),
        ('"', 'Split top and bottom', 'shift+apostrophe'),
        ('P', 'Toggle floating terminal', 'shift+p'),
        ('?', 'Show shortcut cheat sheet', 'shift+slash'),
        ('A', 'Browse shell aliases', 'a'),
        ('m', 'Monitor studio · controls, presets and schedule', 'm'),
        ('a', 'Search all Kitty actions', '!command_palette'),
    ),
    'Windows and tabs': (
        ('c', 'New tab in this directory', 'c'),
        ('w', 'Pick a tab', 'w'),
        ('n', 'Next tab', 'n'),
        ('p', 'Previous tab', 'p'),
        ('l', 'Last active tab', '!goto_tab -1'),
        (',', 'Rename this tab', 'comma'),
        ('<', 'Move tab left', '!move_tab_backward'),
        ('>', 'Move tab right', '!move_tab_forward'),
        ('m', 'Move tab to another desktop window', '!kitten open-window-picker.py move-tab'),
        ('d', 'Pop tab out into its own window', '!detach_tab new'),
        ('N', 'Open a new desktop window', '!new_os_window_with_cwd'),
        ('L', 'Last active desktop window', '!nth_os_window -1'),
        ('x', 'Close this tab', '!close_tab'),
    ),
    'Panes': (
        ('%', 'Split side by side', 'shift+5'),
        ('"', 'Split top and bottom', 'shift+apostrophe'),
        ('p', 'Pick a pane with a preview', '!kitten open-window-picker.py panes'),
        ('h', 'Focus left', 'h'),
        ('j', 'Focus down', 'j'),
        ('k', 'Focus up', 'k'),
        ('l', 'Focus right', 'l'),
        ('o', 'Focus next pane', 'o'),
        ('r', 'Resize interactively', '!start_resizing_window'),
        ('=', 'Reset pane sizes', '!reset_window_sizes'),
        ('m', 'Move or swap a pane', '@Move pane'),
        ('a', 'Change layout', '@Layouts'),
        ('z', 'Toggle pane zoom', 'z'),
        ('x', 'Close pane with confirmation', 'x'),
    ),
    'Move pane': (
        ('s', 'Swap with a pane you pick', '!swap_with_window'),
        ('h', 'Move left', '!move_window left'),
        ('j', 'Move down', '!move_window bottom'),
        ('k', 'Move up', '!move_window top'),
        ('l', 'Move right', '!move_window right'),
        ('t', 'Move to a tab or desktop window', '!kitten open-window-picker.py move-pane'),
        ('b', 'Break pane out into a new tab', '!detach_window new-tab'),
    ),
    'Layouts': (
        ('s', 'Splits', '!goto_layout splits'),
        ('g', 'Tiled grid', '!goto_layout grid'),
        ('h', 'Side-by-side columns', '!goto_layout horizontal'),
        ('v', 'Top-to-bottom rows', '!goto_layout vertical'),
        ('t', 'Large pane with smaller panes beside it', '!goto_layout tall'),
        ('p', 'Previous layout', '!last_used_layout'),
    ),
    'Scrollback': (
        ('v', 'Select and copy output in Vim mode', 'v'),
        ('/', 'Search output', 'slash'),
        ('[', 'Jump to previous prompt', 'bracketleft'),
        (']', 'Jump to next prompt', 'bracketright'),
    ),
    'Copy and links': (
        ('y', 'Copy a word', 'y'),
        ('F', 'Copy several words', 'shift+f'),
        ('p', 'Copy a file path', '!kitten hints --type=path --program=@'),
        ('h', 'Copy a Git hash', '!kitten hints --type=hash --program=@'),
        ('i', 'Copy an IP address', '!kitten hints --type=ip --program=@'),
        ('l', 'Copy a line', '!kitten hints --type=line --program=@'),
        ('u', 'Open a visible URL', 'u'),
        ('U', 'Find a URL in scrollback', 'shift+u'),
        ('k', 'Open a terminal hyperlink', '!kitten hints --type=hyperlink'),
    ),
    'Sessions': (
        ('s', 'Open a saved session', 's'),
        ('S', 'Save the current layout', 'shift+s'),
    ),
}


class WhichKey(SplitPicker):
    menu = ''
    group_name = 'Actions'
    shortcut = None
    footer = 'Ctrl+P/N  Navigate    Enter  Select    Backspace  Back    Esc  Close'
    small_footer = 'Ctrl+P/N · Enter · Backspace · Esc'

    def initialize(self):
        self.history = [('', 0)] if self.menu else []
        super().initialize()

    @property
    def title(self):
        return self.menu or 'Kitty shortcuts'

    @property
    def labels(self):
        return [f'{key}  {label}' + ('  ›' if destination.startswith('@') else '')
                for key, label, destination in MENUS[self.menu]]

    def draw_body(self, labels, width, height):
        if width >= 8 and height >= 3:
            self.targets(labels, 0, 1, width, min(height, len(labels) + 2))
        elif height >= 1:
            self.paint(0, 1, fit(labels[self.selected], width))

    def choose(self, destination):
        if destination.startswith('@'):
            self.history.append((self.menu, self.selected))
            self.menu = destination[1:]
            self.highlight(0)
        else:
            self.shortcut = destination
            self.quit_loop(0)

    def on_text(self, text, in_bracketed_paste=False):
        if not in_bracketed_paste:
            for key, _, destination in MENUS[self.menu]:
                if text == key:
                    self.choose(destination)
                    break

    def on_key(self, event):
        if event.matches('backspace') and self.history:
            self.menu, index = self.history.pop()
            self.highlight(index)
        else:
            super().on_key(event)

    def accept(self):
        self.choose(MENUS[self.menu][self.selected][2])


def main(args):
    menu = WhichKey()
    if len(args) > 1 and args[1] in MENUS:
        menu.menu = args[1]
    Loop().loop(menu)
    return menu.shortcut


def mapped_action(shortcut, options):
    from kitty.options.utils import parse_shortcut

    if shortcut.startswith('!'):
        return shortcut[1:]
    key = 'ctrl+a>' + shortcut
    first, *rest = map(parse_shortcut, key.split('>'))
    candidates = options.keyboard_modes[''].keymap.get(first, ())
    for mapping in reversed(candidates):
        if mapping.rest == tuple(rest) and not mapping.options.when_focus_on:
            return mapping.definition
    return None


def run_action(boss, target_window_id, action, timer_id):
    # A kitten result arrives before its overlay is removed. Dispatch once the
    # original pane has focus again, including for actions that open an overlay.
    window = boss.window_id_map.get(target_window_id)
    if window is not None and boss.active_window is window:
        boss.combine(action, window_for_dispatch=window)


@result_handler()
def handle_result(args, shortcut, target_window_id, boss):
    from kitty.fast_data_types import add_timer, get_options

    destinations = (destination for rows in MENUS.values() for _, _, destination in rows)
    if shortcut and not shortcut.startswith('@') and shortcut in destinations:
        if action := mapped_action(shortcut, get_options()):
            add_timer(partial(run_action, boss, target_window_id, action), 0, False)
