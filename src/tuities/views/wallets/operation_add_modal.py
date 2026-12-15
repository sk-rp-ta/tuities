from datetime import date

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Select, Static

from tuities.datatypes.operation import OperationType


class OperationAddModal(ModalScreen[dict | None]):
    """Returns ``{"ticker", "type", "amount", "price", "day"}`` or ``None`` when cancelled."""

    DEFAULT_CSS = """
    OperationAddModal { align: center middle; }
    OperationAddModal > Vertical { width: 50; height: auto; border: thick $primary; padding: 1; }
    OperationAddModal Horizontal { height: auto; }
    """

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static("+ Add Operation")
            yield Input(placeholder="Ticker (e.g. PKN.WA, AAPL)", id="ticker")
            yield Select(
                [(t.value, t.value) for t in OperationType],
                value=OperationType.BUY.value,
                allow_blank=False,
                id="type",
            )
            yield Input(placeholder="Amount", id="amount", type="number")
            yield Input(placeholder="Price", id="price", type="number")
            yield Input(value=date.today().isoformat(), placeholder="YYYY-MM-DD", id="day")
            yield Static("", id="error")
            with Horizontal():
                yield Button("Save", id="save_btn", variant="success")
                yield Button("Cancel", id="cancel_btn", variant="error")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "cancel_btn":
            self.dismiss(None)
            return
        try:
            result = {
                "ticker": self.query_one("#ticker", Input).value.strip().upper(),
                "type": OperationType(self.query_one("#type", Select).value),
                "amount": float(self.query_one("#amount", Input).value),
                "price": float(self.query_one("#price", Input).value or 0),
                "day": date.fromisoformat(self.query_one("#day", Input).value.strip()),
            }
        except ValueError as exc:
            self.query_one("#error", Static).update(f"[red]{exc}[/red]")
            return
        if not result["ticker"]:
            self.query_one("#error", Static).update("[red]Ticker is required[/red]")
            return
        self.dismiss(result)
