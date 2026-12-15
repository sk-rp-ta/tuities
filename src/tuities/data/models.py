"""Plain data types shared by all market data providers.

These are deliberately independent of yfinance/pandas so the UI and tests never
depend on a particular data source.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, get_args

Period = Literal["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "ytd", "max"]
PERIODS: tuple[Period, ...] = get_args(Period)


def normalize_symbol(symbol: str) -> str:
    """Return a canonical ticker symbol (stripped, upper-case).

    Raises ``ValueError`` for an empty symbol.
    """
    cleaned = symbol.strip().upper()
    if not cleaned:
        raise ValueError("ticker symbol must not be empty")
    return cleaned


def validate_period(period: str) -> Period:
    """Return ``period`` if supported, else raise ``ValueError``."""
    if period not in PERIODS:
        raise ValueError(f"unsupported period {period!r}; expected one of {', '.join(PERIODS)}")
    return period  # type: ignore[return-value]


@dataclass(frozen=True, slots=True)
class Quote:
    """Latest known price of a single instrument."""

    symbol: str
    price: float
    previous_close: float | None
    currency: str | None
    timestamp: datetime

    @property
    def change(self) -> float | None:
        """Absolute change versus the previous close."""
        if self.previous_close is None:
            return None
        return self.price - self.previous_close

    @property
    def change_percent(self) -> float | None:
        """Percentage change versus the previous close (e.g. ``1.5`` means +1.5%)."""
        if self.previous_close in (None, 0):
            return None
        return (self.price - self.previous_close) / self.previous_close * 100


@dataclass(frozen=True, slots=True)
class PriceBar:
    """One OHLCV bar of price history."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int


@dataclass
class Candles:
    """OHLC series in the column layout plotext expects."""

    dates: list[str] = field(default_factory=list)  # dd/mm/YYYY, as plotext expects
    open: list[float] = field(default_factory=list)
    high: list[float] = field(default_factory=list)
    low: list[float] = field(default_factory=list)
    close: list[float] = field(default_factory=list)
