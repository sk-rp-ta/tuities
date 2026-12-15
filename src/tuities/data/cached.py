"""A provider wrapper that keeps daily closes in the database and only fetches what's missing."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta

from tuities.data.base import MarketDataProvider
from tuities.data.models import Candles, Period, PriceBar, Quote, normalize_symbol
from tuities.services.database import Database, PriceCoverage
from tuities.services.logger import get_logger


class CachedProvider:
    """:class:`~tuities.data.base.MarketDataProvider` that stores every ticker's daily closes.

    The first ``daily_closes`` call for a ticker downloads its history and saves it. Later
    calls are answered from the database and only fetch the days after the last stored one
    (that day is fetched again, since its close may have been intraday). Asking for an earlier
    ``start`` than is stored backfills the gap. If a fetch fails, the stored prices are used.

    ``quote``, ``history`` and ``candles`` are passed through unchanged.
    """

    def __init__(
        self,
        inner: MarketDataProvider,
        db: Database,
        *,
        max_age: timedelta = timedelta(minutes=15),
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self.inner = inner
        self.db = db
        self.max_age = max_age
        self._clock = clock

    def quote(self, symbol: str) -> Quote:
        return self.inner.quote(symbol)

    def history(self, symbol: str, period: Period = "1mo") -> list[PriceBar]:
        return self.inner.history(symbol, period)

    def candles(self, ticker: str, period: str, interval: str) -> Candles:
        return self.inner.candles(ticker, period, interval)

    def daily_closes(self, ticker: str, start: date) -> list[tuple[date, float]]:
        key = normalize_symbol(ticker)
        now = self._clock()
        today = now.date()
        coverage = self.db.get_price_coverage(key)

        fetch_from: date | None = None
        if coverage is None or start < coverage.start:
            fetch_from = start
        elif coverage.end < today or now - coverage.fetched_at > self.max_age:
            fetch_from = coverage.end

        if fetch_from is not None:
            self._fetch(key, fetch_from, coverage, now)
        return self.db.get_daily_closes(key, start)

    def _fetch(self, key: str, start: date, coverage: PriceCoverage | None, now: datetime) -> None:
        try:
            closes = self.inner.daily_closes(key, start)
        except Exception:  # keep serving what's stored when the source is down
            get_logger().exception("Fetching daily closes for %s failed", key)
            return
        self.db.save_daily_closes(key, closes)
        if coverage is not None:
            start = min(start, coverage.start)
        self.db.set_price_coverage(key, PriceCoverage(start, now.date(), now))
