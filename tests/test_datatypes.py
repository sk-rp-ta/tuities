from datetime import date

import pytest

from tuities.datatypes import Currency, Operation, OperationType, Wallet
from tuities.datatypes.operation import from_timestamp, to_timestamp


def test_timestamp_roundtrip_is_portable() -> None:
    assert from_timestamp(to_timestamp(date(2025, 1, 21))) == date(2025, 1, 21)


@pytest.mark.parametrize(
    ("type_", "delta"),
    [
        (OperationType.BUY, 3.5),
        (OperationType.SELL, -3.5),
        (OperationType.DIVIDEND, 0.0),  # used to reduce the share count
        (OperationType.DEPOSIT, 0.0),
        (OperationType.WITHDRAW, 0.0),
    ],
)
def test_quantity_delta(type_: OperationType, delta: float) -> None:
    op = Operation(None, 1, "AAPL", type_, 3.5, 100.0, 0)
    assert op.quantity_delta == delta


def test_operation_row_roundtrip_keeps_fractional_amount() -> None:
    op = Operation(7, 1, "XTB.WA", OperationType.BUY, 0.25, 60.5, to_timestamp(date(2025, 3, 1)))
    row = (op.id, *op.to_row()[:2], op.type.value, op.amount, op.price, op.timestamp)
    assert Operation.from_row(row) == op
    assert op.total == pytest.approx(15.125)


def test_wallet_label() -> None:
    assert Wallet(1, "XTB", Currency.USD).label == "XTB (USD)"
