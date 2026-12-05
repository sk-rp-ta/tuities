from __future__ import annotations

from typing import TYPE_CHECKING, cast

from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Button, Select, Static

from tuities.datatypes.operation import Operation, to_timestamp
from tuities.datatypes.wallet import Wallet
from tuities.services.logger import get_logger
from tuities.views.wallets.data_table import WalletDataTable
from tuities.views.wallets.operation_add_modal import OperationAddModal
from tuities.views.wallets.wallet_add_modal import WalletAddModal

if TYPE_CHECKING:
    from tuities.tuities import Tuities


class WalletsView(Container):
    DEFAULT_CSS = """
    #wallet_controls { height: auto; dock: top; }
    #wallet_select { width: 1fr; }
    #wallet_table { height: 1fr; width: 1fr; margin: 1; }
    #operation_controls { width: auto; height: auto; }
    .margin-horizontal { margin-left: 1; margin-right: 1; }
    .divider { height: 1; margin: 1 1 0 1; background: $panel; }
    .button { margin: 1; }
    """

    def __init__(self) -> None:
        super().__init__()
        self.wallets: list[Wallet] = []
        self.wallet_index: int | None = None

    @staticmethod
    def title() -> str:
        return "💼 Wallets"

    @property
    def tuities(self) -> Tuities:
        return cast("Tuities", self.app)

    @property
    def current_wallet(self) -> Wallet | None:
        if self.wallet_index is None or not self.wallets:
            return None
        return self.wallets[self.wallet_index]

    def compose(self):
        with Vertical():
            with Horizontal(id="wallet_controls"):
                yield Select([], id="wallet_select", prompt="No wallets")
                yield Button(
                    "Add", id="add_wallet_btn", variant="success", classes="margin-horizontal"
                )
                yield Button(
                    "Remove", id="remove_wallet_btn", variant="error", classes="margin-horizontal"
                )
            yield Static("", classes="divider")
            with Horizontal():
                yield WalletDataTable(id="wallet_table")
                with Vertical(id="operation_controls"):
                    yield Button("Add", id="add_operation_btn", variant="success", classes="button")
                    yield Button(
                        "Remove", id="remove_operation_btn", variant="error", classes="button"
                    )

    def on_mount(self) -> None:
        self.refresh_wallets()

    def refresh_wallets(self, select_last: bool = True) -> None:
        self.wallets = self.tuities.db.get_wallets()
        select = self.query_one("#wallet_select", Select)
        select.set_options([(w.label, str(i)) for i, w in enumerate(self.wallets)])
        if self.wallets:
            if select_last or self.wallet_index is None:
                self.wallet_index = len(self.wallets) - 1
            self.wallet_index = min(self.wallet_index, len(self.wallets) - 1)
            select.value = str(self.wallet_index)
        else:
            self.wallet_index = None
        self.update_table()

    def update_table(self) -> None:
        table = self.query_one(WalletDataTable)
        wallet = self.current_wallet
        if wallet is None or wallet.id is None:
            table.clear()
            return
        table.update_operations(self.tuities.db.get_operations(wallet.id))

    # Modal callbacks

    def add_wallet_from_modal(self, result: dict | None) -> None:
        if not result:
            return
        wallet = Wallet(id=None, name=result["wallet_name"], currency=result["currency"])
        get_logger().info("Adding wallet: %s", wallet.label)
        self.tuities.db.add_wallet(wallet)
        self.refresh_wallets()

    def add_operation_from_modal(self, result: dict | None) -> None:
        wallet = self.current_wallet
        if not result or wallet is None or wallet.id is None:
            return
        self.tuities.db.add_operation(
            Operation(
                id=None,
                wallet_id=wallet.id,
                ticker=result["ticker"],
                type=result["type"],
                amount=result["amount"],
                price=result["price"],
                timestamp=to_timestamp(result["day"]),
            )
        )
        self.update_table()

    # Events

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id != "wallet_select":
            return
        if isinstance(event.value, str) and event.value.isdigit():
            self.wallet_index = int(event.value)
        self.update_table()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id
        wallet = self.current_wallet
        if button_id == "add_wallet_btn":
            self.app.push_screen(WalletAddModal(), self.add_wallet_from_modal)
        elif button_id == "remove_wallet_btn" and wallet is not None and wallet.id is not None:
            get_logger().info("Removing wallet: %s", wallet.label)
            self.tuities.db.delete_wallet(wallet.id)
            self.refresh_wallets()
        elif button_id == "add_operation_btn" and wallet is not None:
            self.app.push_screen(OperationAddModal(), self.add_operation_from_modal)
        elif button_id == "remove_operation_btn":
            op_id = self.query_one(WalletDataTable).selected_operation_id()
            if op_id is not None:
                self.tuities.db.delete_operation(op_id)
                self.update_table()
