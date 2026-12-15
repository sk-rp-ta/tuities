from datetime import date, timedelta

import pytest

from tuities.data import (
    PERIODS,
    FakeProvider,
    MarketDataProvider,
    RateLimitError,
    TickerNotFoundError,
)


def test_conforms_to_protocol(provider: FakeProvider) -> None:
    assert isinstance(provider, MarketDataProvider)


def test_quote(provider: FakeProvider) -> None:
    q = provider.quote(" aapl ")
    assert q.symbol == "AAPL"
    assert q.price == 190.0
    assert q.previous_close == 187.5
    assert q.currency == "USD"


@pytest.mark.parametrize("period", PERIODS)
def test_history_is_ordered_and_ends_at_price(provider: FakeProvider, period: str) -> None:
    bars = provider.history("MSFT", period)  # type: ignore[arg-type]
    assert bars
    assert [b.timestamp for b in bars] == sorted(b.timestamp for b in bars)
    assert bars[-1].close == 410.0
    assert all(b.low <= b.close <= b.high for b in bars)


def test_unknown_ticker(provider: FakeProvider) -> None:
    with pytest.raises(TickerNotFoundError) as info:
        provider.quote("NOPE")
    assert info.value.symbol == "NOPE"
    with pytest.raises(TickerNotFoundError):
        provider.history("NOPE")


def test_injected_failure_and_clear(provider: FakeProvider) -> None:
    provider.fail_with("aapl", RateLimitError("slow down"))
    with pytest.raises(RateLimitError):
        provider.quote("AAPL")
    provider.clear_failures()
    assert provider.quote("AAPL").price == 190.0


def test_set_price_keeps_currency(provider: FakeProvider) -> None:
    provider.set_price("cdr.wa", 160.0, previous_close=150.0)
    q = provider.quote("CDR.WA")
    assert (q.price, q.previous_close, q.currency) == (160.0, 150.0, "PLN")


def test_records_calls(provider: FakeProvider) -> None:
    provider.quote("aapl")
    provider.history("msft", "5d")
    assert provider.calls == [("quote", "AAPL"), ("history", "MSFT")]


def test_bad_period(provider: FakeProvider) -> None:
    with pytest.raises(ValueError):
        provider.history("AAPL", "7d")  # type: ignore[arg-type]


def test_daily_closes_and_candles() -> None:
    provider = FakeProvider.from_prices({"aapl": 100.0})
    start = date.today() - timedelta(days=2)
    assert provider.daily_closes("AAPL", start) == [
        (start + timedelta(days=i), 100.0) for i in range(3)
    ]
    assert provider.candles("AAPL", "1y", "1d").close == [100.0, 100.0]


def test_daily_closes_and_candles_are_empty_for_unknown_ticker(provider: FakeProvider) -> None:
    assert provider.daily_closes("NOPE", date.today()) == []
    assert provider.candles("NOPE", "1y", "1d").dates == []


def test_bars_cover_start_to_now() -> None:
    provider = FakeProvider.with_defaults()
    bars = provider.bars("aapl", "1h", provider.now - timedelta(hours=3))
    assert [b.timestamp for b in bars] == [provider.now - timedelta(hours=h) for h in (3, 2, 1, 0)]
    assert len(provider.bars("AAPL", "1d", None)) == 101
    assert provider.calls[-1] == ("bars", "AAPL")
    with pytest.raises(ValueError):
        provider.bars("AAPL", "5m", None)
