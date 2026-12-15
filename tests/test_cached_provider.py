from datetime import UTC, date, datetime, timedelta

import pytest

from tuities.data import (
    CachedProvider,
    DataUnavailableError,
    FakeProvider,
    MarketDataProvider,
    PriceBar,
    TickerNotFoundError,
)
from tuities.services.database import Database

NOW = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)
TODAY = NOW.date()
STEPS = {
    "1m": timedelta(minutes=1),
    "1h": timedelta(hours=1),
    "1d": timedelta(days=1),
    "1wk": timedelta(weeks=1),
}


def midnight(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=UTC)


class StubSource:
    """A bar every interval step from ``start`` (or ``origin``) until ``now``."""

    def __init__(self) -> None:
        self.now = NOW
        self.origin = midnight(date(2025, 1, 1))
        self.price = 100.0
        self.requests: list[tuple[str, str, datetime | None]] = []
        self.fail = False
        self.known = {"AAPL", "MSFT"}

    def bars(self, symbol: str, interval: str, start: datetime | None) -> list[PriceBar]:
        self.requests.append((symbol, interval, start))
        if self.fail:
            raise DataUnavailableError("offline")
        if symbol not in self.known:
            raise TickerNotFoundError(symbol)
        step = STEPS[interval]
        t = start or self.origin
        if interval in ("1d", "1wk"):  # daily+ bars sit at midnight
            t = midnight(t.date())
        bars = []
        while t <= self.now:
            p = self.price
            bars.append(PriceBar(t, p, p + 1, p - 1, p, 10))
            t += step
        return bars


class Clock:
    def __init__(self, source: StubSource) -> None:
        self.source = source

    def __call__(self) -> datetime:
        return self.source.now

    def advance(self, **kwargs: float) -> None:
        self.source.now += timedelta(**kwargs)


@pytest.fixture
def source() -> StubSource:
    return StubSource()


@pytest.fixture
def clock(source: StubSource) -> Clock:
    return Clock(source)


@pytest.fixture
def cached(source: StubSource, db: Database, clock: Clock) -> CachedProvider:
    return CachedProvider(source, db, clock=clock)  # type: ignore[arg-type]


def test_conforms_to_protocol(cached: CachedProvider) -> None:
    assert isinstance(cached, MarketDataProvider)


def test_first_call_fetches_and_stores(cached: CachedProvider, source, db: Database) -> None:
    closes = cached.daily_closes(" aapl ", date(2026, 3, 1))
    assert closes == [(date(2026, 3, d), 100.0) for d in range(1, 11)]
    assert source.requests == [("AAPL", "1d", midnight(date(2026, 3, 1)))]
    assert len(db.get_bars("AAPL", "1d", None)) == 10


def test_repeat_call_is_served_from_the_database(cached: CachedProvider, source) -> None:
    first = cached.daily_closes("AAPL", date(2026, 3, 1))
    assert cached.daily_closes("AAPL", date(2026, 3, 5)) == first[4:]
    assert len(source.requests) == 1


def test_later_call_fetches_only_from_the_newest_stored_bar(
    cached: CachedProvider, source, clock: Clock
) -> None:
    cached.daily_closes("AAPL", date(2026, 3, 1))
    clock.advance(days=1)
    source.price = 105.0
    closes = cached.daily_closes("AAPL", date(2026, 3, 1))
    assert source.requests[-1] == ("AAPL", "1d", midnight(TODAY))  # its close may have moved
    assert closes[-2:] == [(TODAY, 105.0), (TODAY + timedelta(days=1), 105.0)]
    assert closes[0] == (date(2026, 3, 1), 100.0)


@pytest.mark.parametrize(
    ("interval", "fresh", "stale"),
    [("1m", 0.5, 2), ("1h", 4, 6), ("1d", 10, 20), ("1wk", 10, 20)],
)
def test_newest_bars_are_refreshed_after_max_age(
    cached: CachedProvider, source, clock: Clock, interval: str, fresh: float, stale: float
) -> None:
    start = NOW - timedelta(days=1)
    cached.bars("AAPL", interval, start)
    clock.advance(minutes=fresh)
    cached.bars("AAPL", interval, start)
    assert len(source.requests) == 1
    clock.advance(minutes=stale - fresh)
    cached.bars("AAPL", interval, start)
    assert len(source.requests) == 2


def test_earlier_start_backfills(cached: CachedProvider, source) -> None:
    cached.daily_closes("AAPL", date(2026, 3, 5))
    closes = cached.daily_closes("AAPL", date(2026, 2, 1))
    assert source.requests[-1] == ("AAPL", "1d", midnight(date(2026, 2, 1)))
    assert closes[0] == (date(2026, 2, 1), 100.0)
    cached.daily_closes("AAPL", date(2026, 2, 15))
    assert len(source.requests) == 2


def test_all_history_is_fetched_once(cached: CachedProvider, source) -> None:
    assert cached.bars("AAPL", "1d", None)[0].timestamp == source.origin
    cached.bars("AAPL", "1d", None)
    cached.bars("AAPL", "1d", midnight(date(2025, 6, 1)))
    assert source.requests == [("AAPL", "1d", None)]


def test_minute_bars_are_only_asked_for_as_far_back_as_the_source_keeps_them(
    cached: CachedProvider, source, clock: Clock
) -> None:
    cached.bars("AAPL", "1m", None)
    assert source.requests == [("AAPL", "1m", NOW - timedelta(days=29))]
    clock.advance(days=3)  # the source's window moved on: nothing older to backfill
    cached.bars("AAPL", "1m", NOW - timedelta(days=60))
    assert source.requests[-1][2] == NOW  # only refreshes from the newest stored bar


def test_stored_minute_bars_outlive_the_source_window(
    cached: CachedProvider, source, clock: Clock
) -> None:
    cached.bars("AAPL", "1m", NOW - timedelta(days=1))
    clock.advance(days=40)
    bars = cached.bars("AAPL", "1m", NOW - timedelta(days=2))
    assert bars[0].timestamp == NOW - timedelta(days=1)
    assert source.requests[-1][2] == source.now - timedelta(days=29)


def test_failure_falls_back_to_stored_bars(cached: CachedProvider, source, clock) -> None:
    stored = cached.daily_closes("AAPL", date(2026, 3, 1))
    clock.advance(days=1)
    source.fail = True
    assert cached.daily_closes("AAPL", date(2026, 3, 1)) == stored
    source.fail = False
    cached.daily_closes("AAPL", date(2026, 3, 1))
    assert source.requests[-1] == ("AAPL", "1d", midnight(TODAY))  # retried


def test_unknown_ticker_is_empty_and_not_refetched_immediately(
    cached: CachedProvider, source
) -> None:
    assert cached.daily_closes("NOPE", date(2026, 3, 1)) == []
    assert cached.daily_closes("NOPE", date(2026, 3, 1)) == []
    assert cached.candles("NOPE", "1d", "1d").dates == []
    assert len(source.requests) == 1


def test_tickers_and_intervals_are_cached_independently(cached: CachedProvider, source) -> None:
    start = NOW - timedelta(days=2)
    for symbol, interval in [("AAPL", "1h"), ("AAPL", "1m"), ("MSFT", "1h"), ("AAPL", "1h")]:
        cached.bars(symbol, interval, start)
    assert [(s, i) for s, i, _ in source.requests] == [
        ("AAPL", "1h"),
        ("AAPL", "1m"),
        ("MSFT", "1h"),
    ]


def test_composed_intervals_read_their_stored_interval(cached: CachedProvider, source) -> None:
    candles = cached.candles("AAPL", "1d", "5m")
    assert {i for _, i, _ in source.requests} == {"1m"}
    assert len(candles.dates) == 12 * 12 + 1  # 00:00-12:00 today in 5m buckets
    cached.candles("AAPL", "1d", "15m")
    cached.candles("AAPL", "1d", "60m")
    cached.candles("AAPL", "1y", "1mo")
    assert [i for _, i, _ in source.requests] == ["1m", "1h", "1d"]


def test_period_1d_means_the_last_trading_day(source, db: Database) -> None:
    source.now = datetime(2026, 3, 9, 10, 0, tzinfo=UTC)  # no bars after Monday 10:00
    cached = CachedProvider(source, db, clock=lambda: NOW)  # type: ignore[arg-type]
    assert len(cached.candles("AAPL", "1d", "1h").dates) == 11  # 00:00-10:00 on 9 March
    assert len(cached.candles("AAPL", "5d", "1h").dates) == 4 * 24 + 11


def test_cache_survives_restart(tmp_path, source, clock: Clock) -> None:
    path = tmp_path / "t.db"
    CachedProvider(source, Database(path), clock=clock).daily_closes("AAPL", date(2026, 3, 1))  # type: ignore[arg-type]
    again = CachedProvider(source, Database(path), clock=clock)  # type: ignore[arg-type]
    assert len(again.daily_closes("AAPL", date(2026, 3, 1))) == 10
    assert len(source.requests) == 1


def test_quote_and_history_pass_through(db: Database) -> None:
    fake = FakeProvider.with_defaults()
    cached = CachedProvider(fake, db)
    assert cached.quote("AAPL").price == 190.0
    assert cached.history("AAPL", "5d")
    assert [m for m, _ in fake.calls] == ["quote", "history"]


def test_unsupported_interval(cached: CachedProvider) -> None:
    with pytest.raises(ValueError, match="interval"):
        cached.bars("AAPL", "3m", None)
