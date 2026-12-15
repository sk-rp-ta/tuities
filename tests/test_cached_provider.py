from datetime import date, datetime, timedelta

import pytest

from tuities.data import CachedProvider, DataUnavailableError, FakeProvider, MarketDataProvider
from tuities.services.database import Database

TODAY = date(2026, 3, 10)


class StubSource:
    """Closes for every day from ``start`` to ``today``; records each request."""

    def __init__(self) -> None:
        self.today = TODAY
        self.price = 100.0
        self.requests: list[tuple[str, date]] = []
        self.fail = False
        self.known = {"AAPL"}

    def daily_closes(self, ticker: str, start: date) -> list[tuple[date, float]]:
        self.requests.append((ticker, start))
        if self.fail:
            raise DataUnavailableError("offline")
        if ticker not in self.known:
            return []
        days = (self.today - start).days + 1
        return [(start + timedelta(days=i), self.price) for i in range(max(days, 0))]


class Clock:
    def __init__(self) -> None:
        self.now = datetime(TODAY.year, TODAY.month, TODAY.day, 12, 0)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)


@pytest.fixture
def source() -> StubSource:
    return StubSource()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def cached(source: StubSource, db: Database, clock: Clock) -> CachedProvider:
    return CachedProvider(source, db, clock=clock)  # type: ignore[arg-type]


def test_first_call_fetches_and_stores(cached: CachedProvider, source, db: Database) -> None:
    closes = cached.daily_closes(" aapl ", date(2026, 3, 1))
    assert len(closes) == 10
    assert source.requests == [("AAPL", date(2026, 3, 1))]
    assert db.get_daily_closes("AAPL", date(2026, 3, 1)) == closes


def test_repeat_call_is_served_from_the_database(cached: CachedProvider, source) -> None:
    first = cached.daily_closes("AAPL", date(2026, 3, 1))
    assert cached.daily_closes("AAPL", date(2026, 3, 5)) == first[4:]
    assert len(source.requests) == 1


def test_next_day_fetches_only_from_the_last_stored_day(
    cached: CachedProvider, source, clock: Clock
) -> None:
    cached.daily_closes("AAPL", date(2026, 3, 1))
    clock.advance(days=1)
    source.today += timedelta(days=1)
    source.price = 105.0
    closes = cached.daily_closes("AAPL", date(2026, 3, 1))
    assert source.requests[-1] == ("AAPL", TODAY)  # refreshes the possibly intraday close
    assert closes[-2:] == [(TODAY, 105.0), (TODAY + timedelta(days=1), 105.0)]
    assert closes[0] == (date(2026, 3, 1), 100.0)


def test_todays_close_is_refreshed_after_max_age(
    cached: CachedProvider, source, clock: Clock
) -> None:
    cached.daily_closes("AAPL", TODAY)
    clock.advance(minutes=5)
    cached.daily_closes("AAPL", TODAY)
    assert len(source.requests) == 1
    clock.advance(minutes=20)
    source.price = 101.0
    assert cached.daily_closes("AAPL", TODAY) == [(TODAY, 101.0)]
    assert len(source.requests) == 2


def test_earlier_start_backfills(cached: CachedProvider, source) -> None:
    cached.daily_closes("AAPL", date(2026, 3, 5))
    closes = cached.daily_closes("AAPL", date(2026, 2, 1))
    assert source.requests[-1] == ("AAPL", date(2026, 2, 1))
    assert closes[0] == (date(2026, 2, 1), 100.0)
    cached.daily_closes("AAPL", date(2026, 2, 15))
    assert len(source.requests) == 2


def test_failure_falls_back_to_stored_prices(cached: CachedProvider, source, clock) -> None:
    stored = cached.daily_closes("AAPL", date(2026, 3, 1))
    clock.advance(days=1)
    source.fail = True
    assert cached.daily_closes("AAPL", date(2026, 3, 1)) == stored
    source.fail = False
    cached.daily_closes("AAPL", date(2026, 3, 1))
    assert source.requests[-1] == ("AAPL", TODAY)  # retried, coverage was not advanced


def test_unknown_ticker_is_empty_and_not_refetched_immediately(
    cached: CachedProvider, source
) -> None:
    assert cached.daily_closes("NOPE", date(2026, 3, 1)) == []
    assert cached.daily_closes("NOPE", date(2026, 3, 1)) == []
    assert len(source.requests) == 1


def test_tickers_are_cached_independently(cached: CachedProvider, source) -> None:
    source.known.add("MSFT")
    cached.daily_closes("AAPL", date(2026, 3, 1))
    cached.daily_closes("MSFT", date(2026, 3, 1))
    assert [t for t, _ in source.requests] == ["AAPL", "MSFT"]


def test_cache_survives_restart(tmp_path, source, clock: Clock) -> None:
    path = tmp_path / "t.db"
    CachedProvider(source, Database(path), clock=clock).daily_closes("AAPL", date(2026, 3, 1))  # type: ignore[arg-type]
    again = CachedProvider(source, Database(path), clock=clock)  # type: ignore[arg-type]
    assert len(again.daily_closes("AAPL", date(2026, 3, 1))) == 10
    assert len(source.requests) == 1


def test_other_methods_pass_through(db: Database) -> None:
    fake = FakeProvider.with_defaults()
    cached = CachedProvider(fake, db)
    assert isinstance(cached, MarketDataProvider)
    assert cached.quote("AAPL").price == 190.0
    assert cached.history("AAPL", "5d")
    assert cached.candles("AAPL", "1mo", "1d").close
    assert [m for m, _ in fake.calls] == ["quote", "history", "candles"]
