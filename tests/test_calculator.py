from datetime import date, timedelta

import pytest

from tuities.data import FakeProvider
from tuities.datatypes import Operation, OperationType
from tuities.datatypes.operation import to_timestamp
from tuities.services.calculator import Calculator

D0 = date.today() - timedelta(days=5)


def op(ticker: str, type_: OperationType, amount: float, day: date = D0) -> Operation:
    return Operation(None, 1, ticker, type_, amount, 1.0, to_timestamp(day))


def test_quantities_respect_sells_and_ignore_dividends() -> None:
    ops = [
        op("AAPL", OperationType.BUY, 10),
        op("AAPL", OperationType.DIVIDEND, 3),
        op("AAPL", OperationType.SELL, 4, D0 + timedelta(days=2)),
        op("PKN.WA", OperationType.BUY, 1, D0 + timedelta(days=3)),
    ]
    calc = Calculator(ops, FakeProvider())
    assert calc.quantities(D0) == {"AAPL": 10}
    assert calc.quantities() == {"AAPL": 6, "PKN.WA": 1}


def test_fully_sold_position_disappears() -> None:
    ops = [op("AAPL", OperationType.BUY, 2), op("AAPL", OperationType.SELL, 2)]
    assert Calculator(ops, FakeProvider()).quantities() == {}


def test_portfolio_values_daily_from_first_buy() -> None:
    ops = [
        op("AAPL", OperationType.BUY, 2),
        op("PKN.WA", OperationType.BUY, 10, D0 + timedelta(days=1)),
    ]
    values = Calculator(
        ops, FakeProvider.from_prices({"AAPL": 100, "PKN.WA": 5})
    ).portfolio_values()
    assert values[0] == (D0, 200)
    assert values[1] == (D0 + timedelta(days=1), 250)
    assert values[-1][0] == date.today()


def test_no_operations_means_no_values() -> None:
    calc = Calculator([], FakeProvider())
    assert calc.portfolio_values() == []
    assert calc.weights() == {}


def test_weights() -> None:
    ops = [op("AAPL", OperationType.BUY, 3), op("PKN.WA", OperationType.BUY, 1)]
    weights = Calculator(ops, FakeProvider.from_prices({"AAPL": 100, "PKN.WA": 100})).weights()
    assert weights == pytest.approx({"AAPL": 75, "PKN.WA": 25})


def test_unknown_ticker_is_skipped() -> None:
    ops = [op("NOPE", OperationType.BUY, 3)]
    assert Calculator(ops, FakeProvider()).portfolio_values()[0][1] == 0
