"""Bar intervals: which ones are stored, which are built from them, and how far back they go.

Only ``1m``, ``1h``, ``1d`` and ``1wk`` bars are fetched from the source and stored. Every
other interval is composed from one of those (``5m`` from ``1m``, ``1mo`` from ``1d``, ...).

Bars of a daily or longer interval are stamped at UTC midnight of their trading day, so
``bar.timestamp.date()`` is that day whatever the exchange's time zone. Intraday bars carry
their real start time in UTC.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from itertools import groupby
from typing import Literal, get_args

from tuities.data.models import Candles, PriceBar

StoredInterval = Literal["1m", "1h", "1d", "1wk"]
STORED_INTERVALS: tuple[StoredInterval, ...] = get_args(StoredInterval)

# Composed interval -> the stored interval it's built from.
COMPOSED: dict[str, StoredInterval] = {
    "2m": "1m",
    "5m": "1m",
    "15m": "1m",
    "30m": "1m",
    "90m": "1m",
    "5d": "1d",
    "1mo": "1d",
    "3mo": "1d",
}
ALIASES: dict[str, StoredInterval] = {"60m": "1h"}
INTERVALS: tuple[str, ...] = (*STORED_INTERVALS, *COMPOSED, *ALIASES)

# How far back Yahoo serves each stored interval (with a day of margin); None = all history.
HISTORY_LIMIT: dict[StoredInterval, timedelta | None] = {
    "1m": timedelta(days=29),
    "1h": timedelta(days=729),
    "1d": None,
    "1wk": None,
}

_MINUTES = {"2m": 2, "5m": 5, "15m": 15, "30m": 30, "90m": 90}

# Chart periods. "1d"/"5d" mean trading days, like on Yahoo; the rest are calendar spans.
_TRADING_DAYS = {"1d": 1, "5d": 5}
_SPANS = {
    "1mo": timedelta(days=31),
    "3mo": timedelta(days=92),
    "6mo": timedelta(days=183),
    "1y": timedelta(days=366),
    "2y": timedelta(days=731),
    "5y": timedelta(days=1827),
    "10y": timedelta(days=3653),
}


def stored_interval(interval: str) -> StoredInterval:
    """The stored interval ``interval`` is read from (itself if it is stored)."""
    if interval in STORED_INTERVALS:
        return interval  # type: ignore[return-value]
    if interval in ALIASES:
        return ALIASES[interval]
    if interval in COMPOSED:
        return COMPOSED[interval]
    raise ValueError(f"unsupported interval {interval!r}; expected one of {', '.join(INTERVALS)}")


def is_intraday(interval: str) -> bool:
    return stored_interval(interval) in ("1m", "1h")


def available_since(interval: StoredInterval, now: datetime) -> datetime | None:
    """The earliest time the source still has bars of ``interval`` for (None: no limit)."""
    limit = HISTORY_LIMIT[interval]
    return None if limit is None else now - limit


def period_start(period: str, now: datetime) -> datetime | None:
    """Where a chart ``period`` starts; None for ``max``.

    For ``1d``/``5d`` this reaches back far enough to cover weekends and holidays; trim the
    result with :func:`last_trading_days`.
    """
    if period == "max":
        return None
    if period == "ytd":
        return datetime(now.year, 1, 1, tzinfo=UTC)
    if period in _TRADING_DAYS:
        return now - timedelta(days=_TRADING_DAYS[period] + 7)
    if period in _SPANS:
        return now - _SPANS[period]
    raise ValueError(f"unsupported period {period!r}")


def last_trading_days(bars: list[PriceBar], period: str) -> list[PriceBar]:
    """Keep only the bars of the last N trading days for the ``1d``/``5d`` periods."""
    if period not in _TRADING_DAYS:
        return bars
    days = sorted({b.timestamp.date() for b in bars})[-_TRADING_DAYS[period] :]
    return [b for b in bars if b.timestamp.date() in days]


def compose(bars: Iterable[PriceBar], interval: str) -> list[PriceBar]:
    """Build ``interval`` bars from bars of its stored interval (oldest first).

    Minute bars are grouped per trading day into buckets counted from that day's first bar,
    so a 90m bar starts at the session open as on Yahoo; each bar is stamped at its bucket's
    start even if its first minute had no trades. ``5d`` groups five consecutive daily bars,
    ``1mo``/``3mo`` group by calendar month/quarter.
    """
    bars = list(bars)
    if interval in STORED_INTERVALS or interval in ALIASES:
        return bars
    stored_interval(interval)  # validates
    if interval in _MINUTES:
        step = timedelta(minutes=_MINUTES[interval])
        composed: list[PriceBar] = []
        for _, day in groupby(bars, key=lambda b: b.timestamp.date()):
            day_bars = list(day)
            anchor = day_bars[0].timestamp
            for n, group in groupby(day_bars, key=lambda b: (b.timestamp - anchor) // step):
                composed.append(_merge(list(group), anchor + n * step))
        return composed
    if interval == "5d":
        groups = [bars[i : i + 5] for i in range(0, len(bars), 5)]
    else:
        months = 1 if interval == "1mo" else 3
        groups = [
            list(g)
            for _, g in groupby(
                bars, key=lambda b: (b.timestamp.year, (b.timestamp.month - 1) // months)
            )
        ]
    return [_merge(group, _period_start(group[0].timestamp, interval)) for group in groups]


def _period_start(timestamp: datetime, interval: str) -> datetime:
    if interval == "1mo":
        return timestamp.replace(day=1)
    if interval == "3mo":
        return timestamp.replace(day=1, month=(timestamp.month - 1) // 3 * 3 + 1)
    return timestamp


def _merge(group: list[PriceBar], timestamp: datetime) -> PriceBar:
    return PriceBar(
        timestamp=timestamp,
        open=group[0].open,
        high=max(b.high for b in group),
        low=min(b.low for b in group),
        close=group[-1].close,
        volume=sum(b.volume for b in group),
    )


DATE_FORMAT = "%d/%m/%Y"
DATETIME_FORMAT = "%d/%m/%Y %H:%M"


# plotext converts axis dates with ``datetime.fromtimestamp``, which fails before 1970 on
# Windows, so charts start there.
CHART_START = datetime(1970, 1, 2, tzinfo=UTC)


def to_candles(bars: Iterable[PriceBar], interval: str) -> Candles:
    """Chart columns from :data:`CHART_START` on; intraday times are in the local time zone."""
    candles = Candles()
    intraday = is_intraday(interval)
    for bar in bars:
        if bar.timestamp < CHART_START:
            continue
        if intraday:
            candles.dates.append(bar.timestamp.astimezone().strftime(DATETIME_FORMAT))
        else:
            candles.dates.append(bar.timestamp.strftime(DATE_FORMAT))
        candles.open.append(bar.open)
        candles.high.append(bar.high)
        candles.low.append(bar.low)
        candles.close.append(bar.close)
    return candles
