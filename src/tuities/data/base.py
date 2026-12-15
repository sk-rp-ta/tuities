"""The interface every market data source implements."""

from __future__ import annotations

from datetime import date
from typing import Protocol, runtime_checkable

from tuities.data.models import Candles, Period, PriceBar, Quote


@runtime_checkable
class MarketDataProvider(Protocol):
    """Source of quotes and price history.

    Methods are synchronous and may block on network I/O, so the UI must call
    them from a Textual worker (``@work(thread=True)``), never the event loop.

    ``quote`` and ``history`` must:
    - accept symbols in any case / with surrounding whitespace,
    - raise only :class:`tuities.data.errors.MarketDataError` subclasses
      (plus ``ValueError`` for an empty symbol or an unsupported period).

    ``daily_closes`` and ``candles`` return an empty result for an unknown symbol instead.
    """

    def quote(self, symbol: str) -> Quote:
        """Return the latest quote for ``symbol``."""
        ...

    def history(self, symbol: str, period: Period = "1mo") -> list[PriceBar]:
        """Return daily-or-finer bars for ``period``, oldest first. Never empty."""
        ...

    def daily_closes(self, ticker: str, start: date) -> list[tuple[date, float]]:
        """Closing prices from ``start`` until today, oldest first. Empty if unknown."""
        ...

    def candles(self, ticker: str, period: str, interval: str) -> Candles:
        """OHLC candles for a chart. Empty if unknown."""
        ...
