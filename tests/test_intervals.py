from datetime import UTC, datetime, timedelta

import pytest

from tuities.data import PriceBar
from tuities.data.intervals import (
    INTERVALS,
    available_since,
    compose,
    is_intraday,
    last_trading_days,
    period_start,
    stored_interval,
    to_candles,
)

NOW = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)


def bar(t: datetime, o: float, h: float, low: float, c: float, v: int = 1) -> PriceBar:
    return PriceBar(t, o, h, low, c, v)


def minutes(start: datetime, n: int) -> list[PriceBar]:
    return [bar(start + timedelta(minutes=i), i, i + 0.5, i - 0.5, i + 0.25) for i in range(n)]


def days(start: datetime, n: int) -> list[PriceBar]:
    return [bar(start + timedelta(days=i), i, i + 2, i - 2, i + 1) for i in range(n)]


@pytest.mark.parametrize(
    ("interval", "stored"),
    [
        ("1m", "1m"),
        ("2m", "1m"),
        ("90m", "1m"),
        ("60m", "1h"),
        ("1h", "1h"),
        ("1d", "1d"),
        ("5d", "1d"),
        ("1mo", "1d"),
        ("3mo", "1d"),
        ("1wk", "1wk"),
    ],
)
def test_stored_interval(interval: str, stored: str) -> None:
    assert stored_interval(interval) == stored


def test_every_chart_interval_is_supported() -> None:
    from tuities.widgets.candlestick import INTERVALS as CHART_INTERVALS

    assert set(CHART_INTERVALS) == set(INTERVALS)


def test_unknown_interval() -> None:
    with pytest.raises(ValueError, match="unsupported interval"):
        stored_interval("7m")


def test_is_intraday() -> None:
    assert is_intraday("5m") and is_intraday("60m")
    assert not is_intraday("1d") and not is_intraday("3mo")


def test_available_since() -> None:
    assert available_since("1m", NOW) == NOW - timedelta(days=29)
    assert available_since("1h", NOW) == NOW - timedelta(days=729)
    assert available_since("1d", NOW) is None


def test_period_start() -> None:
    assert period_start("max", NOW) is None
    assert period_start("ytd", NOW) == datetime(2026, 1, 1, tzinfo=UTC)
    assert period_start("1mo", NOW) == NOW - timedelta(days=31)
    assert period_start("1d", NOW) < NOW - timedelta(days=3)  # reaches past a weekend
    with pytest.raises(ValueError):
        period_start("2w", NOW)


def test_composed_bar_merges_ohlcv() -> None:
    [five] = compose(minutes(NOW, 5), "5m")
    assert five == PriceBar(NOW, open=0, high=4.5, low=-0.5, close=4.25, volume=5)


def test_minute_buckets_start_at_each_days_first_bar() -> None:
    open_ = datetime(2026, 3, 10, 8, 0, tzinfo=UTC)  # e.g. 9:00 in Warsaw
    bars = minutes(open_, 200)
    composed = compose(bars, "90m")
    assert [b.timestamp for b in composed] == [
        open_,
        open_ + timedelta(minutes=90),
        open_ + timedelta(minutes=180),
    ]
    assert composed[-1].volume == 20
    next_day = minutes(datetime(2026, 3, 11, 8, 7, tzinfo=UTC), 30)
    assert compose(bars + next_day, "30m")[-1].timestamp == datetime(2026, 3, 11, 8, 7, tzinfo=UTC)


def test_gaps_do_not_shift_buckets() -> None:
    bars = minutes(NOW, 2) + minutes(NOW + timedelta(minutes=7), 1)
    assert [b.timestamp for b in compose(bars, "5m")] == [NOW, NOW + timedelta(minutes=5)]


def test_five_day_bars_group_trading_days() -> None:
    composed = compose(days(datetime(2026, 1, 1, tzinfo=UTC), 12), "5d")
    assert [b.volume for b in composed] == [5, 5, 2]


def test_monthly_and_quarterly_bars() -> None:
    daily = days(datetime(2026, 1, 15, tzinfo=UTC), 100)  # 15 Jan - 24 Apr
    monthly = compose(daily, "1mo")
    assert [b.timestamp.month for b in monthly] == [1, 2, 3, 4]
    assert monthly[0].timestamp == datetime(2026, 1, 1, tzinfo=UTC)
    assert monthly[0].volume == 17 and monthly[0].open == 0 and monthly[0].close == 17
    quarterly = compose(daily, "3mo")
    assert [b.timestamp for b in quarterly] == [
        datetime(2026, 1, 1, tzinfo=UTC),
        datetime(2026, 4, 1, tzinfo=UTC),
    ]


def test_stored_intervals_are_returned_as_is() -> None:
    bars = minutes(NOW, 3)
    assert compose(bars, "1m") == bars
    assert compose(bars, "60m") == bars


def test_last_trading_days() -> None:
    bars = days(datetime(2026, 3, 1, tzinfo=UTC), 10)
    assert len(last_trading_days(bars, "1d")) == 1
    assert len(last_trading_days(bars, "5d")) == 5
    assert last_trading_days(bars, "1mo") == bars


def test_to_candles_formats_days_and_times() -> None:
    daily = to_candles(days(datetime(2026, 3, 1, tzinfo=UTC), 2), "1d")
    assert daily.dates == ["01/03/2026", "02/03/2026"]
    assert daily.close == [1, 2]
    intraday = to_candles(minutes(NOW, 1), "5m")
    assert intraday.dates == [NOW.astimezone().strftime("%d/%m/%Y %H:%M")]


def test_to_candles_starts_in_1970() -> None:
    old = days(datetime(1969, 12, 30, tzinfo=UTC), 5)
    assert to_candles(old, "1d").dates == ["02/01/1970", "03/01/1970"]
