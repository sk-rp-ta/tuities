"""A provider wrapper that keeps price bars in the database and only fetches what's missing."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

from tuities.data.base import MarketDataProvider
from tuities.data.errors import TickerNotFoundError
from tuities.data.intervals import (
    StoredInterval,
    available_since,
    compose,
    last_trading_days,
    period_start,
    stored_interval,
    to_candles,
)
from tuities.data.models import Candles, Period, PriceBar, Quote, normalize_symbol
from tuities.services.database import BEGINNING, BarCoverage, Database
from tuities.services.logger import get_logger

# How long the newest bars count as fresh before they're fetched again.
MAX_AGE: dict[StoredInterval, timedelta] = {
    "1m": timedelta(minutes=1),
    "1h": timedelta(minutes=5),
    "1d": timedelta(minutes=15),
    "1wk": timedelta(minutes=15),
}


class CachedProvider:
    """:class:`~tuities.data.base.MarketDataProvider` that stores every bar it fetches.

    ``1m``, ``1h``, ``1d`` and ``1wk`` bars are kept per ticker in the database; every
    other chart interval is composed from them (see :mod:`tuities.data.intervals`).

    The first request for a ticker and interval downloads the bars from ``start`` and saves
    them. Later requests are answered from the database and only fetch from the newest stored
    bar on (it is fetched again, since it may not have closed yet), once it is older than
    ``MAX_AGE``. An earlier ``start`` than is stored backfills the gap, as far back as the
    source still has data. If a fetch fails, the stored bars are used.

    ``quote`` and ``history`` are passed through unchanged.
    """

    def __init__(
        self,
        inner: MarketDataProvider,
        db: Database,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.inner = inner
        self.db = db
        self._clock = clock

    def quote(self, symbol: str) -> Quote:
        return self.inner.quote(symbol)

    def history(self, symbol: str, period: Period = "1mo") -> list[PriceBar]:
        return self.inner.history(symbol, period)

    def bars(self, symbol: str, interval: str, start: datetime | None) -> list[PriceBar]:
        stored = stored_interval(interval)
        key = normalize_symbol(symbol)
        self._sync(key, stored, start)
        return self.db.get_bars(key, stored, start)

    def daily_closes(self, ticker: str, start: date) -> list[tuple[date, float]]:
        since = datetime(start.year, start.month, start.day, tzinfo=UTC)
        return [(b.timestamp.date(), b.close) for b in self.bars(ticker, "1d", since)]

    def candles(self, ticker: str, period: str, interval: str) -> Candles:
        bars = self.bars(ticker, interval, period_start(period, self._clock()))
        return to_candles(compose(last_trading_days(bars, period), interval), interval)

    def _sync(self, key: str, interval: StoredInterval, start: datetime | None) -> None:
        now = self._clock()
        coverage = self.db.get_bar_coverage(key, interval)
        earliest = available_since(interval, now)
        wanted = start if start is not None else BEGINNING
        if earliest is not None:
            wanted = max(wanted, earliest)

        if coverage is None or wanted < coverage.start:
            fetch_from = wanted
        elif now - coverage.fetched_at > MAX_AGE[interval]:
            fetch_from = self.db.last_bar_time(key, interval) or coverage.fetched_at
            if earliest is not None:
                fetch_from = max(fetch_from, earliest)
        else:
            return

        try:
            bars = self.inner.bars(key, interval, None if fetch_from <= BEGINNING else fetch_from)
        except TickerNotFoundError:
            bars = []  # remember it's unknown, so it isn't asked for again right away
        except Exception:  # keep serving what's stored when the source is down
            get_logger().exception("Fetching %s bars for %s failed", interval, key)
            return
        self.db.save_bars(key, interval, bars)
        covered_from = wanted if coverage is None else min(wanted, coverage.start)
        self.db.set_bar_coverage(key, interval, BarCoverage(covered_from, now))
