from datetime import UTC, datetime

import pytest

from tuities.data.models import PERIODS, Quote, normalize_symbol, validate_period

NOW = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize(("raw", "expected"), [("aapl", "AAPL"), ("  cdr.wa ", "CDR.WA")])
def test_normalize_symbol(raw: str, expected: str) -> None:
    assert normalize_symbol(raw) == expected


@pytest.mark.parametrize("raw", ["", "   "])
def test_normalize_symbol_rejects_empty(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize_symbol(raw)


def test_validate_period() -> None:
    for period in PERIODS:
        assert validate_period(period) == period
    with pytest.raises(ValueError, match="unsupported period"):
        validate_period("7d")


def test_quote_change() -> None:
    q = Quote("AAPL", price=110.0, previous_close=100.0, currency="USD", timestamp=NOW)
    assert q.change == pytest.approx(10.0)
    assert q.change_percent == pytest.approx(10.0)


def test_quote_negative_change() -> None:
    q = Quote("AAPL", price=90.0, previous_close=100.0, currency="USD", timestamp=NOW)
    assert q.change == pytest.approx(-10.0)
    assert q.change_percent == pytest.approx(-10.0)


@pytest.mark.parametrize("previous_close", [None, 0.0])
def test_quote_change_without_reference(previous_close: float | None) -> None:
    q = Quote("X", price=1.0, previous_close=previous_close, currency=None, timestamp=NOW)
    assert q.change_percent is None
    if previous_close is None:
        assert q.change is None
