from textual.widgets import DataTable

from tuities.datatypes.operation import Operation


class WalletDataTable(DataTable):
    def on_mount(self) -> None:
        self.cursor_type = "row"
        self.add_columns("Date", "Ticker", "Type", "Amount", "Price", "Total")

    def update_operations(self, operations: list[Operation]) -> None:
        self.clear()
        for op in operations:
            self.add_row(
                op.day.isoformat(),
                op.ticker,
                op.type.value,
                f"{op.amount:g}",
                f"{op.price:.2f}",
                f"{op.total:.2f}",
                key=str(op.id),
            )

    def selected_operation_id(self) -> int | None:
        if self.row_count == 0:
            return None
        row_key, _ = self.coordinate_to_cell_key(self.cursor_coordinate)
        return int(row_key.value) if row_key.value is not None else None
