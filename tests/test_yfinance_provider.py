"""YFinanceProvider tests with a stubbed ``yfinance.Ticker`` (offline)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import pandas as pd
import pytest
from yfinance import exceptions as yf_errors

from tuities.data import (
    DataUnavailableError,
    MarketDataProvider,
    RateLimitError,
    TickerNotFoundError,
    YFinanceProvider,
)

NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)


@dataclass
class StubFastInfo:
    last_price: float | None = 190.0
    previous_close: float | None = 187.5
    currency: str | None = "USD"


@dataclass
class StubTicker:
    fast_info_value: Any = field(default_factory=StubFastInfo)
    history_frame: pd.DataFrame | None = None
    error: Exception | None = None
    history_kwargs: dict[str, Any] = field(default_factory=dict)

    @property
    def fast_info(self) -> Any:
        if self.error:
            raise self.error
        return self.fast_info_value

    def history(self, **kwargs: Any) -> pd.DataFrame:
        self.history_kwargs = kwargs
        if self.error:
            raise self.error
        assert self.history_frame is not None
        return self.history_frame


def make_frame(closes: list[float | None]) -> pd.DataFrame:
    index = pd.date_range("2026-02-02", periods=len(closes), freq="D", tz="America/New_York")
    return pd.DataFrame(
        {
            "Open": [c or 0.0 for c in closes],
            "High": [(c or 0.0) + 1 for c in closes],
            "Low": [(c or 0.0) - 1 for c in closes],
            "Close": closes,
            "Volume": [1000] * len(closes),
        },
        index=index,
    )


def provider_for(ticker: StubTicker, seen: list[str] | None = None) -> YFinanceProvider:
    def factory(symbol: str) -> StubTicker:
        if seen is not None:
            seen.append(symbol)
        return ticker

    return YFinanceProvider(ticker_factory=factory, clock=lambda: NOW)


def test_conforms_to_protocol() -> None:
    assert isinstance(YFinanceProvider(), MarketDataProvider)


def test_quote_maps_fast_info_and_normalizes_symbol() -> None:
    seen: list[str] = []
    q = provider_for(StubTicker(), seen).quote(" aapl ")
    assert seen == ["AAPL"]
    assert (q.symbol, q.price, q.previous_close, q.currency, q.timestamp) == (
        "AAPL",
        190.0,
        187.5,
        "USD",
        NOW,
    )


@pytest.mark.parametrize("price", [None, float("nan")])
def test_quote_without_price_is_unknown_ticker(price: float | None) -> None:
    ticker = StubTicker(fast_info_value=StubFastInfo(last_price=price))
    with pytest.raises(TickerNotFoundError):
        provider_for(ticker).quote("XYZ")


def test_quote_missing_previous_close() -> None:
    ticker = StubTicker(fast_info_value=StubFastInfo(previous_close=float("nan")))
    assert provider_for(ticker).quote("AAPL").previous_close is None


@pytest.mark.parametrize(
    ("raised", "expected"),
    [
        (yf_errors.YFRateLimitError(), RateLimitError),
        (yf_errors.YFTickerMissingError("XYZ", "no data"), TickerNotFoundError),
        (yf_errors.YFPricesMissingError("XYZ", ""), TickerNotFoundError),
        (KeyError("currentTradingPeriod"), TickerNotFoundError),
        (ConnectionError("offline"), DataUnavailableError),
        (yf_errors.YFException("weird"), DataUnavailableError),
    ],
)
@pytest.mark.parametrize("method", ["quote", "history"])
def test_errors_are_translated(raised: Exception, expected: type, method: str) -> None:
    provider = provider_for(StubTicker(error=raised))
    with pytest.raises(expected) as info:
        getattr(provider, method)("XYZ")
    assert info.value.__cause__ is raised


def test_history_converts_frame() -> None:
    ticker = StubTicker(history_frame=make_frame([10.0, 11.0, 12.0]))
    bars = provider_for(ticker).history("aapl", "5d")
    assert ticker.history_kwargs == {"period": "5d", "auto_adjust": True, "raise_errors": True}
    assert [b.close for b in bars] == [10.0, 11.0, 12.0]
    assert bars[0].high == 11.0 and bars[0].low == 9.0 and bars[0].volume == 1000
    assert bars[0].timestamp.tzinfo is not None


def test_history_drops_rows_without_close() -> None:
    ticker = StubTicker(history_frame=make_frame([10.0, None, 12.0]))
    assert [b.close for b in provider_for(ticker).history("AAPL")] == [10.0, 12.0]


def test_empty_history_is_unknown_ticker() -> None:
    ticker = StubTicker(history_frame=make_frame([]))
    with pytest.raises(TickerNotFoundError):
        provider_for(ticker).history("XYZ")


def test_history_rejects_bad_period_before_network() -> None:
    seen: list[str] = []
    with pytest.raises(ValueError):
        provider_for(StubTicker(), seen).history("AAPL", "7d")  # type: ignore[arg-type]
    assert seen == []


@pytest.mark.network
def test_live_yahoo_quote_and_history() -> None:
    provider = YFinanceProvider()
    q = provider.quote("AAPL")
    assert q.price > 0 and q.currency == "USD"
    bars = provider.history("AAPL", "5d")
    assert 1 <= len(bars) <= 5
    with pytest.raises(TickerNotFoundError):
        provider.quote("THIS-TICKER-DOES-NOT-EXIST-123")


class WindowedTicker:
    """Answers ``history(start=..., end=...)`` with a daily-spaced bar inside the window."""

    def __init__(self, tz: str = "Europe/Warsaw", missing: bool = False) -> None:
        self.tz = tz
        self.missing = missing
        self.calls: list[dict[str, Any]] = []

    def history(self, **kwargs: Any) -> pd.DataFrame:
        self.calls.append(kwargs)
        if self.missing:
            raise yf_errors.YFPricesMissingError("X", "no data")
        if "period" in kwargs:
            index = pd.date_range("2026-01-05", periods=3, freq="D", tz=self.tz)
        else:
            index = pd.date_range(kwargs["start"], kwargs["end"], freq="1D", inclusive="left")
            index = index.tz_convert(self.tz)
        return pd.DataFrame(
            {"Open": 1.0, "High": 2.0, "Low": 0.5, "Close": 1.5, "Volume": 10}, index=index
        )


def windowed(ticker: WindowedTicker) -> YFinanceProvider:
    return YFinanceProvider(ticker_factory=lambda _: ticker, clock=lambda: NOW)


def test_bars_minute_requests_are_split_into_week_windows() -> None:
    ticker = WindowedTicker()
    bars = windowed(ticker).bars("aapl", "1m", NOW - timedelta(days=20))
    assert len(ticker.calls) == 3
    assert ticker.calls[0]["start"] == NOW - timedelta(days=20)
    assert all(c["end"] - c["start"] <= timedelta(days=7) for c in ticker.calls)
    assert all(c["interval"] == "1m" and c["auto_adjust"] for c in ticker.calls)
    assert len(bars) == 21  # one a day in this stub, both ends included
    assert all(b.timestamp.tzinfo == UTC for b in bars)


def test_bars_intraday_times_are_utc() -> None:
    ticker = WindowedTicker()
    [first, *_] = windowed(ticker).bars("PKO.WA", "1h", NOW - timedelta(days=2))
    assert first.timestamp == NOW - timedelta(days=2)
    assert len(ticker.calls) == 1


def test_bars_daily_are_stamped_at_utc_midnight_of_the_local_day() -> None:
    ticker = WindowedTicker(tz="Europe/Warsaw")  # midnight in Warsaw is 23:00 UTC the day before
    bars = windowed(ticker).bars("PKO.WA", "1d", None)
    assert ticker.calls[0]["period"] == "max"
    assert [b.timestamp for b in bars] == [datetime(2026, 1, d, tzinfo=UTC) for d in (5, 6, 7)]


def test_bars_window_without_prices_is_empty() -> None:
    assert windowed(WindowedTicker(missing=True)).bars("AAPL", "1m", NOW - timedelta(days=1)) == []


def test_bars_errors_are_translated() -> None:
    ticker = StubTicker(error=yf_errors.YFRateLimitError())
    with pytest.raises(RateLimitError):
        provider_for(ticker).bars("AAPL", "1d", None)


def test_bars_only_for_stored_intervals() -> None:
    with pytest.raises(ValueError, match="only fetched"):
        windowed(WindowedTicker()).bars("AAPL", "5m", None)


@pytest.mark.network
def test_live_yahoo_bars() -> None:
    provider = YFinanceProvider()
    now = datetime.now(UTC)
    minutes = provider.bars("AAPL", "1m", now - timedelta(days=10))
    assert minutes and all(b.timestamp.tzinfo == UTC for b in minutes)
    assert len(provider.bars("PKO.WA", "1h", now - timedelta(days=10))) > 10
    daily = provider.bars("PKO.WA", "1d", now - timedelta(days=30))
    assert daily and all(b.timestamp.hour == 0 for b in daily)
    assert provider.bars("AAPL", "1wk", now - timedelta(days=60))
