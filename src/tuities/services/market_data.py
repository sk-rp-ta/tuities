"""Market data behind a small interface, so the UI and tests don't depend on Yahoo directly."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Protocol


@dataclass
class Candles:
    dates: list[str] = field(default_factory=list)  # dd/mm/YYYY, as plotext expects
    open: list[float] = field(default_factory=list)
    high: list[float] = field(default_factory=list)
    low: list[float] = field(default_factory=list)
    close: list[float] = field(default_factory=list)


class MarketDataProvider(Protocol):
    def daily_closes(self, ticker: str, start: date) -> list[tuple[date, float]]:
        """Closing prices from ``start`` until today, oldest first. Empty if unknown."""
        ...

    def candles(self, ticker: str, period: str, interval: str) -> Candles:
        """OHLC candles for a chart."""
        ...


class YFinanceProvider:
    """Yahoo Finance via yfinance. Blocking — call it from a worker thread."""

    def daily_closes(self, ticker: str, start: date) -> list[tuple[date, float]]:
        import yfinance as yf

        df = yf.download(ticker, start=start.isoformat(), progress=False, auto_adjust=True)
        if df is None or df.empty:
            return []
        closes = df["Close"].squeeze("columns")
        return [(ts.date(), float(value)) for ts, value in closes.dropna().items()]

    def candles(self, ticker: str, period: str, interval: str) -> Candles:
        import yfinance as yf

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
