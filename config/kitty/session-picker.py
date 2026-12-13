from functools import partial
from itertools import islice
from pathlib import Path

from kittens.tui.handler import result_handler
from kittens.tui.loop import Loop
from kitty.fast_data_types import add_timer
from kitty.session import has_session_extension, session_arg_to_name

from picker_ui import SplitPicker, text_rows


def session_files(directory):
    try:
        paths = [path for path in directory.iterdir() if path.is_file() and has_session_extension(path.name)]
    except OSError:
        return []
    return sorted(paths, key=lambda path: path.name.casefold())


def session_label(path):
    name = session_arg_to_name(path.name).expandtabs(4)
    return ''.join(char for char in name if char.isprintable())


class SessionPicker(SplitPicker):
    title = 'Open a saved session'
    group_name = 'Sessions'

    def __init__(self, directory):
        super().__init__()
        self.paths = session_files(directory)
        self.labels = [session_label(path) for path in self.paths] or ['No saved sessions']
        self.preview_cache = {}

    def detail_rows(self, width):
        if not self.paths:
            return 'Preview', text_rows(['Save your current layout with Ctrl+A, then Shift+S.'], width)
        path = self.paths[self.selected]
        if path not in self.preview_cache:
            try:
                with path.open(errors='replace') as source:
                    commands = []
                    for line in islice(source, 200):
                        fields = line.split(maxsplit=1)
                        if fields and fields[0] in ('new_tab', 'new_os_window', 'layout', 'cd'):
                            commands.append(line.strip())
            except OSError:
                commands = ['Session preview is unavailable.']
            self.preview_cache[path] = commands
        lines = [path.name, '', *self.preview_cache[path]]
        return 'Session layout', text_rows(lines, width)

    def accept(self):
        if self.paths:
            self.result = self.paths[self.selected].name
            self.quit_loop(0)


def main(args):
    picker = SessionPicker(Path(args[1]).expanduser())
    Loop().loop(picker)
    return picker.result


def open_session(boss, window_id, path, timer_id):
    window = boss.window_id_map.get(window_id)
    if window is not None and boss.active_window is window:
        boss.goto_session(str(path))


@result_handler()
def handle_result(args, name, window_id, boss):
    if not name or Path(name).name != name or not has_session_extension(name):
        return
    path = Path(args[1]).expanduser() / name
    if path.is_file():
        add_timer(partial(open_session, boss, window_id, path), 0, False)
