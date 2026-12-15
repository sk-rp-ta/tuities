"""The interface every market data source implements."""

from __future__ import annotations

from datetime import date, datetime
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
    ``bars`` returns an empty list when the range holds no bars and raises
    :class:`~tuities.data.errors.MarketDataError` subclasses otherwise.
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

    def bars(self, symbol: str, interval: str, start: datetime | None) -> list[PriceBar]:
        """Bars of a stored interval (see :mod:`tuities.data.intervals`) from ``start``
        (None: all available history) until now, oldest first."""
        ...

    def candles(self, ticker: str, period: str, interval: str) -> Candles:
        """OHLC candles for a chart. Empty if unknown."""
        ...
