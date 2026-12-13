from textwrap import wrap

from kittens.tui.handler import Handler
from kittens.tui.loop import MouseButton
from kittens.tui.operations import MouseTracking, styled
from kitty.fast_data_types import truncate_point_for_length, wcswidth
from kitty.rgb import to_color


ACCENT = to_color('#89b4fa')
BORDER = to_color('#585b70')
MUTED = to_color('#a6adc8')
SELECTED = to_color('#313a55')


def fit(text, width):
    return text[:truncate_point_for_length(text, max(0, width))]


def padded(text, width):
    text = fit(text, width)
    return text + ' ' * max(0, width - wcswidth(text))


def text_rows(lines, width):
    plain_lines = (''.join(char for char in line.expandtabs(4) if char.isprintable()) for line in lines)
    return [padded(row, width) for line in plain_lines for row in (wrap(line, max(1, width)) or [''])]


class SplitPicker(Handler):
    mouse_tracking = MouseTracking.buttons_only
    details_from_end = False
    footer = 'Ctrl+P/N  Navigate    Enter  Select    Esc  Close    PgUp/PgDn  Preview'
    small_footer = 'Ctrl+P/N · Enter · Esc · PgUp/PgDn'

    def __init__(self, selected=0):
        self.selected = selected
        self.result = None
        self.detail_offset = 0
        self.detail_height = 0
        self.click_rows = {}

    def initialize(self):
        self.cmd.set_cursor_visible(False)
        self.draw()

    def on_resize(self, new_size):
        super().on_resize(new_size)
        self.draw()

    def paint(self, x, y, text):
        self.cmd.set_cursor_position(x, y)
        self.write(text)

    def frame(self, x, y, width, height, title, rows):
        inside = width - 2
        caption = fit(f' {title} ', inside)
        rule = '─' * max(0, inside - wcswidth(caption))
        self.paint(x, y, styled('╭', fg=BORDER) + styled(caption, fg=ACCENT, bold=True) + styled(rule + '╮', fg=BORDER))
        edge = styled('│', fg=BORDER)
        for line in range(height - 2):
            middle = rows[line] if line < len(rows) else ' ' * inside
            self.paint(x, y + line + 1, edge + middle + edge)
        self.paint(x, y + height - 1, styled('╰' + '─' * inside + '╯', fg=BORDER))

    def targets(self, labels, x, y, width, height):
        capacity = height - 2
        first = min(max(0, self.selected - capacity // 2), max(0, len(labels) - capacity))
        rows = []
        for index in range(first, min(first + capacity, len(labels))):
            active = index == self.selected
            row = padded((' › ' if active else '   ') + labels[index], width - 2)
            rows.append(styled(row, fg=ACCENT, bg=SELECTED, bold=True) if active else row)
            self.click_rows[y + len(rows)] = (x + 1, x + width - 1, index)
        self.frame(x, y, width, height, self.group_name, rows)

    def details_panel(self, x, y, width, height):
        self.detail_height = height - 2
        title, rows = self.detail_page(width - 2)
        self.frame(x, y, width, height, title, rows)

    def detail_start(self, row_count):
        maximum = max(0, row_count - self.detail_height)
        self.detail_offset = min(self.detail_offset, maximum)
        return maximum - self.detail_offset if self.details_from_end else self.detail_offset

    def detail_page(self, width):
        title, rows = self.detail_rows(width)
        first = self.detail_start(len(rows))
        return title, rows[first:first + self.detail_height]

    def draw_body(self, labels, width, height):
        if width >= 62 and height >= 3:
            sidebar = min(32, max(20, width // 3))
            self.targets(labels, 0, 1, sidebar, height)
            self.details_panel(sidebar + 2, 1, width - sidebar - 2, height)
        elif width >= 8 and height >= 7:
            list_height = min(max(3, len(labels) + 2), height // 2)
            self.targets(labels, 0, 1, width, list_height)
            self.details_panel(0, 1 + list_height, width, height - list_height)
        elif width >= 8 and height >= 3:
            self.targets(labels, 0, 1, width, height)
        elif height >= 1:
            self.paint(0, 1, fit(labels[self.selected], width))

    @Handler.atomic_update
    def draw(self):
        labels = self.labels
        height = self.screen_size.rows
        width = max(1, self.screen_size.cols - 1)
        self.click_rows.clear()
        self.detail_height = 0
        self.cmd.clear_screen()
        count = f'{self.selected + 1}/{len(labels)}'
        title_width = max(1, width - len(count) - 1)
        self.paint(0, 0, styled(padded(self.title, title_width), fg=ACCENT, bold=True))
        if width > len(count) + 2:
            self.paint(width - len(count), 0, styled(count, fg=MUTED))

        self.draw_body(labels, width, height - 2)

        if height >= 2:
            hint = self.footer if width >= wcswidth(self.footer) else self.small_footer
            self.paint(0, height - 1, styled(fit(hint, width), fg=MUTED))

    def highlight(self, index):
        self.selected = index % len(self.labels)
        self.detail_offset = 0
        self.draw()

    def accept(self):
        self.result = self.selected
        self.quit_loop(0)

    def on_key(self, event):
        if event.matches('ctrl+p') or event.matches('up'):
            self.highlight(self.selected - 1)
        elif event.matches('ctrl+n') or event.matches('down'):
            self.highlight(self.selected + 1)
        elif event.matches('enter'):
            self.accept()
        elif event.matches('esc'):
            self.quit_loop(0)
        elif self.detail_height and (event.matches('page_up') or event.matches('page_down')):
            forward = event.matches('page_down') != self.details_from_end
            step = self.detail_height if forward else -self.detail_height
            self.detail_offset = max(0, self.detail_offset + step)
            self.draw()

    def on_click(self, event):
        target = self.click_rows.get(event.cell_y)
        if target and event.buttons == MouseButton.LEFT:
            left, right, index = target
            if left <= event.cell_x < right:
                self.highlight(index)

    def on_interrupt(self):
        self.quit_loop(0)
