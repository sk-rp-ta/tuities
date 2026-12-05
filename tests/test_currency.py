from datetime import date

import pytest

from tests.fakes import FakeRates
from tuities.services.currency import CurrencyService
from tuities.services.database import Database

DAY = date(2025, 1, 2)


def test_same_currency_is_identity(db: Database) -> None:
    rates = FakeRates()
    assert CurrencyService(db, rates).convert(10, "PLN", "PLN", DAY) == 10
    assert rates.calls == 0


def test_rate_is_fetched_once_then_cached(db: Database) -> None:
    rates = FakeRates()
    service = CurrencyService(db, rates)
    assert service.convert(10, "USD", "PLN", DAY) == 40
    assert service.convert(5, "USD", "PLN", DAY) == 20
    assert rates.calls == 1


def test_reverse_cached_rate_is_used(db: Database) -> None:
    db.add_exchange_rate(DAY.isoformat(), "PLN", "USD", 0.25)
    rates = FakeRates({})
    assert CurrencyService(db, rates).convert(1, "USD", "PLN", DAY) == pytest.approx(4)
    assert rates.calls == 0


def test_missing_rate_raises(db: Database) -> None:
    with pytest.raises(LookupError):
        CurrencyService(db, FakeRates({})).convert(1, "USD", "JPY", DAY)
