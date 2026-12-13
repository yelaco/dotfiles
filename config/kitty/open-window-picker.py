import json

from kittens.tui.handler import result_handler


def clean(text):
    return ''.join(char for char in text.expandtabs(4) if char.isprintable())


def preview(window):
    if window is None:
        return None

    screen = window.screen
    colors = screen.color_profile
    palette = colors.basic_colors()
    lines = []
    remaining_chars = 32_768
    for y in range(screen.lines - 1, -1, -1):
        ansi = screen.visual_line(y).as_ansi()
        if not ansi and not lines:
            continue
        if len(lines) >= 48 or remaining_chars < len(ansi):
            break
        lines.append(ansi)
        remaining_chars -= len(ansi)
    return {
        'foreground': int(colors.default_fg), 'background': int(colors.default_bg),
        'palette': [palette[f'color{i}'] for i in range(16)], 'lines': lines[::-1],
    }


def tab_title(tab):
    return tab.effective_title or 'Untitled tab'


def choices(boss, source_window, source_tab, mode):
    if mode == 'panes':
        entries = []
        for index, group in enumerate(source_tab.windows.iter_all_layoutable_groups(), 1):
            window = boss.window_id_map.get(group.main_window_id)
            if window is not None:
                entries.append((window.id, f'{index}  {window.title}', window))
        return 'Pick a pane', source_window.id, entries
    if mode == 'move-tab':
        entries = []
        for index, (os_id, manager) in enumerate(boss.os_window_map.items(), 1):
            tab = manager.active_tab
            if os_id != source_tab.os_window_id and tab is not None:
                entries.append((os_id, f'Window {index}  {tab_title(tab)}', tab.active_window_for_cwd))
        entries.append(('new', 'New desktop window', None))
        return 'Move tab to a desktop window', None, entries

    entries = [
        (tab.id, tab_title(tab), tab.active_window_for_cwd)
        for tab in boss.all_tabs if mode != 'move-pane' or tab is not source_tab
    ]
    if mode == 'move-pane':
        entries.extend((('new-tab', 'New tab', None), ('new-window', 'New desktop window', None)))
        return 'Move pane to a tab or desktop window', None, entries
    return 'Pick a tab', source_tab.id, entries


def choose(boss, source_window, source_tab, mode, target):
    if mode == 'panes':
        window = boss.window_id_map.get(target)
        if window is not None and window.tabref() is source_tab:
            boss.set_active_window(window)
    elif mode == 'tabs':
        tab = boss.tab_for_id(target)
        if tab is not None and (window := tab.active_window_for_cwd) is not None:
            boss.set_active_window(window, switch_os_window_if_needed=True)
    elif mode == 'move-tab':
        if target == 'new' or target in boss.os_window_map:
            boss._move_tab_to(tab=source_tab, target_os_window_id=None if target == 'new' else target)
    elif target == 'new-window':
        boss._move_window_to(source_window, target_os_window_id='new')
    elif target == 'new-tab' or boss.tab_for_id(target) is not None:
        boss._move_window_to(source_window, target_tab_id='new' if target == 'new-tab' else target)


def main(args):
    return None


@result_handler(no_ui=True)
def handle_result(args, answer, target_window_id, boss):
    mode = args[1] if len(args) > 1 else 'tabs'
    if mode not in ('tabs', 'panes', 'move-tab', 'move-pane'):
        return
    source_window = boss.window_id_map.get(target_window_id)
    if source_window is None or (source_tab := source_window.tabref()) is None:
        return

    title, active, entries = choices(boss, source_window, source_tab, mode)
    if not entries:
        return
    data = {
        'title': title,
        'mode': mode,
        'selected': next((index for index, entry in enumerate(entries) if entry[0] == active), 0),
        'entries': [(clean(label), preview(window)) for _, label, window in entries],
    }
    selected = None

    def remember(index, window_id, kitty_boss):
        nonlocal selected
        if type(index) is int and 0 <= index < len(entries):
            selected = entries[index][0]

    def finish(window_id, kitty_boss):
        if selected is not None and boss.window_id_map.get(target_window_id) is source_window:
            if source_window.tabref() is source_tab:
                choose(boss, source_window, source_tab, mode, selected)

    boss.run_kitten_with_metadata(
        'window-picker.py', input_data=json.dumps(data, ensure_ascii=False), window=source_window,
        custom_callback=remember, action_on_removal=finish,
    )
