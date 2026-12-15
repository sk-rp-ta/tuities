"""Market data from Yahoo Finance via the ``yfinance`` library."""

from __future__ import annotations

import math
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

import yfinance as yf
from yfinance import exceptions as yf_errors

from tuities.data.errors import (
    DataUnavailableError,
    MarketDataError,
    RateLimitError,
    TickerNotFoundError,
)
from tuities.data.models import (
    Candles,
    Period,
    PriceBar,
    Quote,
    normalize_symbol,
    validate_period,
)

TickerFactory = Callable[[str], Any]


def _is_missing(value: object) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))


def _translate(symbol: str, exc: Exception) -> MarketDataError:
    """Map yfinance / transport exceptions onto our error hierarchy."""
    if isinstance(exc, yf_errors.YFRateLimitError):
        return RateLimitError(str(exc))
    if isinstance(exc, (yf_errors.YFTickerMissingError, KeyError)):
        # fast_info raises KeyError for symbols Yahoo doesn't know.
        return TickerNotFoundError(symbol)
    return DataUnavailableError(f"{symbol}: {exc}")


class YFinanceProvider:
    """:class:`~tuities.data.base.MarketDataProvider` backed by Yahoo Finance.

    ``ticker_factory`` exists so tests can inject a fake ``yfinance.Ticker``.
    """

    def __init__(
        self,
        ticker_factory: TickerFactory = yf.Ticker,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._ticker_factory = ticker_factory
        self._clock = clock

    def quote(self, symbol: str) -> Quote:
        key = normalize_symbol(symbol)
        try:
            info = self._ticker_factory(key).fast_info
            price = info.last_price
            previous_close = info.previous_close
            currency = info.currency
        except Exception as exc:
            raise _translate(key, exc) from exc

        if _is_missing(price):
            raise TickerNotFoundError(key)
        return Quote(
            symbol=key,
            price=float(price),
            previous_close=None if _is_missing(previous_close) else float(previous_close),
            currency=currency or None,
            timestamp=self._clock(),
        )

    def history(self, symbol: str, period: Period = "1mo") -> list[PriceBar]:
        validate_period(period)
        key = normalize_symbol(symbol)
        try:
            frame = self._ticker_factory(key).history(
                period=period, auto_adjust=True, raise_errors=True
            )
        except Exception as exc:
            raise _translate(key, exc) from exc

        bars = [
            PriceBar(
                timestamp=ts.to_pydatetime(),
                open=float(row["Open"]),
                high=float(row["High"]),
                low=float(row["Low"]),
                close=float(row["Close"]),
                volume=0 if _is_missing(row["Volume"]) else int(row["Volume"]),
            )
            for ts, row in frame.iterrows()
            if not _is_missing(row["Close"])
        ]
        if not bars:
            raise TickerNotFoundError(key)
        return bars

    def daily_closes(self, ticker: str, start: date) -> list[tuple[date, float]]:
        df = yf.download(ticker, start=start.isoformat(), progress=False, auto_adjust=True)
        if df is None or df.empty:
            return []
        closes = df["Close"].squeeze("columns")
        return [(ts.date(), float(value)) for ts, value in closes.dropna().items()]

    def candles(self, ticker: str, period: str, interval: str) -> Candles:
        df = yf.download(ticker, period=period, interval=interval, progress=False)
        if df is None or df.empty:
            return Candles()
        col = lambda name: [float(v) for v in df[name].squeeze("columns").tolist()]  # noqa: E731
        return Candles(
            dates=df.index.strftime("%d/%m/%Y").tolist(),
            open=col("Open"),
            high=col("High"),
            low=col("Low"),
            close=col("Close"),
        )
