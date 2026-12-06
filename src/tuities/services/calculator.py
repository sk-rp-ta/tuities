"""Portfolio maths: holdings and value over time. Pure, so it's easy to test."""

from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from datetime import date, timedelta

from tuities.datatypes.operation import Operation
from tuities.services.market_data import MarketDataProvider


class Calculator:
    def __init__(self, operations: list[Operation], provider: MarketDataProvider) -> None:
        self.operations = sorted(operations, key=lambda op: op.timestamp)
        self.provider = provider

    def tickers(self) -> list[str]:
        return sorted({op.ticker for op in self.operations if op.quantity_delta})

    def quantities(self, on: date | None = None) -> dict[str, float]:
        """Units held per ticker at the end of day ``on`` (default: now)."""
        held: dict[str, float] = defaultdict(float)
        for op in self.operations:
            if on is not None and op.day > on:
                break
            held[op.ticker] += op.quantity_delta
        return {t: q for t, q in held.items() if abs(q) > 1e-9}

    def portfolio_values(self, until: date | None = None) -> list[tuple[date, float]]:
        """Daily portfolio value (in each instrument's quote currency), from the first buy."""
        tickers = self.tickers()
        if not tickers:
            return []
        start = min(op.day for op in self.operations if op.quantity_delta)
        end = until or date.today()
        prices = {t: self.provider.daily_closes(t, start) for t in tickers}
        price_days = {t: [d for d, _ in series] for t, series in prices.items()}

        values: list[tuple[date, float]] = []
        day = start
        while day <= end:
            total = 0.0
            for ticker, qty in self.quantities(day).items():
                idx = bisect_right(price_days.get(ticker, []), day) - 1
                if idx >= 0:  # last known close on or before this day
                    total += qty * prices[ticker][idx][1]
            values.append((day, total))
            day += timedelta(days=1)
        return values

    def weights(self) -> dict[str, float]:
        """Share of each ticker in the current value, in percent."""
        latest = self.portfolio_snapshot()
        total = sum(latest.values())
        if total <= 0:
            return {}
        return {t: 100 * v / total for t, v in latest.items()}

    def portfolio_snapshot(self) -> dict[str, float]:
        """Current value per ticker, using the last available close."""
        snapshot: dict[str, float] = {}
        if not self.operations:
            return snapshot
        start = date.today() - timedelta(days=10)
        for ticker, qty in self.quantities().items():
            closes = self.provider.daily_closes(ticker, start)
            if closes:
                snapshot[ticker] = qty * closes[-1][1]
        return snapshot
