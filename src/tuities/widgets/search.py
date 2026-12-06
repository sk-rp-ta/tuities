from __future__ import annotations

from textual import events
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.message import Message
from textual.widgets import Input, ListItem, ListView, Static


class SearchSelect(Vertical):
    """An input that filters a list of options; Enter picks the highlighted one."""

    class Chosen(Message):
        def __init__(self, value: str) -> None:
            self.value = value
            super().__init__()

    def __init__(self, options: list[str]) -> None:
        super().__init__()
        self.options = options
        self.filtered_options = options.copy()
        self.selected_index = 0

    def compose(self) -> ComposeResult:
        yield Input(placeholder="Szukaj...")
        yield ListView()

    def on_mount(self) -> None:
        self.update_list()

    def update_list(self) -> None:
        list_view = self.query_one(ListView)
        list_view.clear()
        for i, option in enumerate(self.filtered_options):
            item = ListItem(Static(option))
            if i == self.selected_index:
                item.styles.border = ("heavy", "blue")
            list_view.append(item)

    def on_input_changed(self, event: Input.Changed) -> None:
        text = event.value.lower()
        self.filtered_options = [opt for opt in self.options if text in opt.lower()]
        self.selected_index = 0
        self.update_list()

    def on_key(self, event: events.Key) -> None:
        if not self.filtered_options:
            return
        if event.key == "down":
            self.selected_index = min(self.selected_index + 1, len(self.filtered_options) - 1)
        elif event.key == "up":
            self.selected_index = max(self.selected_index - 1, 0)
        elif event.key == "enter":
            chosen = self.filtered_options[self.selected_index]
            self.query_one(Input).value = chosen
            self.post_message(self.Chosen(chosen))
        else:
            return
        event.stop()
        self.update_list()
