"""In-memory provider for tests and offline development.

Usage::

    provider = FakeProvider.with_defaults()          # AAPL, MSFT, ... with fake prices
    provider.fail_with("AAPL", RateLimitError())     # make one symbol misbehave
    provider.calls                                    # [("quote", "AAPL"), ...]
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from tuities.data.errors import MarketDataError, TickerNotFoundError
from tuities.data.models import (
    Candles,
    Period,
    PriceBar,
    Quote,
    normalize_symbol,
    validate_period,
)

_PERIOD_DAYS: dict[str, int] = {
    "1d": 1,
    "5d": 5,
    "1mo": 21,
    "3mo": 63,
    "6mo": 126,
    "1y": 252,
    "2y": 504,
    "5y": 1260,
    "ytd": 230,
    "max": 2520,
}

_BAR_STEPS: dict[str, timedelta] = {
    "1m": timedelta(minutes=1),
    "1h": timedelta(hours=1),
    "1d": timedelta(days=1),
    "1wk": timedelta(weeks=1),
}

_EPOCH = datetime(2026, 1, 2, 21, 0, tzinfo=UTC)


@dataclass
class FakeInstrument:
    price: float
    previous_close: float | None = None
    currency: str = "USD"


@dataclass
class FakeProvider:
    """Deterministic :class:`~tuities.data.base.MarketDataProvider`."""

    instruments: dict[str, FakeInstrument] = field(default_factory=dict)
    now: datetime = _EPOCH
    calls: list[tuple[str, str]] = field(default_factory=list)
    _failures: dict[str, MarketDataError] = field(default_factory=dict)

    @classmethod
    def with_defaults(cls) -> FakeProvider:
        return cls(
            instruments={
                "AAPL": FakeInstrument(price=190.0, previous_close=187.5),
                "MSFT": FakeInstrument(price=410.0, previous_close=415.0),
                "NVDA": FakeInstrument(price=120.0, previous_close=120.0),
                "CDR.WA": FakeInstrument(price=150.0, previous_close=148.0, currency="PLN"),
            }
        )

    @classmethod
    def from_prices(cls, prices: dict[str, float]) -> FakeProvider:
        """Instruments with a constant price, e.g. ``{"AAPL": 100}``."""
        return cls({normalize_symbol(s): FakeInstrument(price) for s, price in prices.items()})

    # --- test helpers -----------------------------------------------------------------

    def set_price(self, symbol: str, price: float, previous_close: float | None = None) -> None:
        key = normalize_symbol(symbol)
        current = self.instruments.get(key)
        currency = current.currency if current else "USD"
        self.instruments[key] = FakeInstrument(price, previous_close, currency)

    def fail_with(self, symbol: str, error: MarketDataError) -> None:
        """Make every call for ``symbol`` raise ``error``."""
        self._failures[normalize_symbol(symbol)] = error

    def clear_failures(self) -> None:
        self._failures.clear()

    # --- MarketDataProvider -----------------------------------------------------------

    def _lookup(self, method: str, symbol: str) -> tuple[str, FakeInstrument]:
        key = normalize_symbol(symbol)
        self.calls.append((method, key))
        if key in self._failures:
            raise self._failures[key]
        if key not in self.instruments:
            raise TickerNotFoundError(key)
        return key, self.instruments[key]

    def quote(self, symbol: str) -> Quote:
        key, inst = self._lookup("quote", symbol)
        return Quote(
            symbol=key,
            price=inst.price,
            previous_close=inst.previous_close,
            currency=inst.currency,
            timestamp=self.now,
        )

    def history(self, symbol: str, period: Period = "1mo") -> list[PriceBar]:
        validate_period(period)
        _, inst = self._lookup("history", symbol)
        days = _PERIOD_DAYS[period]
        start = inst.previous_close if inst.previous_close is not None else inst.price
        bars: list[PriceBar] = []
        for i in range(days):
            # Linear walk from `start` to `price` with a small deterministic wiggle.
            frac = i / max(days - 1, 1)
            close = start + (inst.price - start) * frac + (0.5 if i % 2 else -0.5)
            if i == days - 1:
                close = inst.price
            bars.append(
                PriceBar(
                    timestamp=self.now - timedelta(days=days - 1 - i),
                    open=close - 0.25,
                    high=close + 1.0,
                    low=close - 1.0,
                    close=close,
                    volume=1_000_000 + i * 1_000,
                )
            )
        return bars

    def daily_closes(self, ticker: str, start: date) -> list[tuple[date, float]]:
        """The current price on every calendar day from ``start`` until today."""
        try:
            _, inst = self._lookup("daily_closes", ticker)
        except TickerNotFoundError:
            return []
        days = (date.today() - start).days + 1
        return [(start + timedelta(days=i), inst.price) for i in range(max(days, 0))]

    def bars(self, symbol: str, interval: str, start: datetime | None) -> list[PriceBar]:
        """A bar every ``interval`` from ``start`` (default: 100 bars back) until ``now``."""
        if interval not in _BAR_STEPS:
            raise ValueError(f"unsupported bar interval {interval!r}")
        _, inst = self._lookup("bars", symbol)
        step = _BAR_STEPS[interval]
        if start is None:
            start = self.now - 100 * step
        count = int((self.now - start) / step) + 1
        return [
            PriceBar(
                timestamp=start + i * step,
                open=inst.price,
                high=inst.price + 1,
                low=inst.price - 1,
                close=inst.price,
                volume=1_000,
            )
            for i in range(max(count, 0))
        ]

    def candles(self, ticker: str, period: str, interval: str) -> Candles:
        try:
            _, inst = self._lookup("candles", ticker)
        except TickerNotFoundError:
            return Candles()
        price = inst.price
        return Candles(
            dates=["01/12/2026", "02/12/2026"],
            open=[price, price],
            high=[price + 1, price + 1],
            low=[price - 1, price - 1],
            close=[price, price],
        )
