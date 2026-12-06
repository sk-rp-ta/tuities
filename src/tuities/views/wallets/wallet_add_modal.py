from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Select, Static

from tuities.datatypes.currency import Currency


class WalletAddModal(ModalScreen[dict | None]):
    """Returns ``{"wallet_name": str, "currency": Currency}`` or ``None`` when cancelled."""

    DEFAULT_CSS = """
    WalletAddModal { align: center middle; }
    WalletAddModal > Vertical { width: 50; height: auto; border: thick $primary; padding: 1; }
    WalletAddModal Horizontal { height: auto; }
    """

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static("+ Add New Wallet")
            yield Input(placeholder="Wallet name", id="wallet_name")
            yield Select([(c.value, c.value) for c in Currency], id="currency_select")
            with Horizontal():
                yield Button("Save", id="save_btn", variant="success")
                yield Button("Cancel", id="cancel_btn", variant="error")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "cancel_btn":
            self.dismiss(None)
            return
        name = self.query_one("#wallet_name", Input).value.strip()
        currency = self.query_one("#currency_select", Select).value
        if name and isinstance(currency, str):
            self.dismiss({"wallet_name": name, "currency": Currency(currency)})
