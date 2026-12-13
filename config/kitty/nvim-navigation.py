def on_set_user_var(boss, window, data):
    if data['key'] != 'nvim_focus_neighbor' or boss.active_window is not window:
        return
    if window.user_vars.get('nvim_navigation') != '1':
        return
    direction = data['value']
    if direction in ('left', 'bottom', 'top', 'right') and boss.active_tab is not None:
        boss.active_tab.neighboring_window(direction)
