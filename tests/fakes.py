"""Offline stand-ins for market data and exchange rates."""

from __future__ import annotations

from datetime import date, timedelta

from tuities.services.market_data import Candles


class FakeProvider:
    """Constant (or per-ticker) daily closes for every calendar day; records calls."""

    def __init__(self, prices: dict[str, float] | None = None) -> None:
        self.prices = prices or {}
        self.calls: list[tuple] = []

    def daily_closes(self, ticker: str, start: date) -> list[tuple[date, float]]:
        self.calls.append(("daily_closes", ticker, start))
        if ticker not in self.prices:
            return []
        days = (date.today() - start).days + 1
        return [(start + timedelta(days=i), self.prices[ticker]) for i in range(max(days, 0))]

    def candles(self, ticker: str, period: str, interval: str) -> Candles:
        self.calls.append(("candles", ticker, period, interval))
        price = self.prices.get(ticker, 10.0)
        return Candles(
            dates=["01/12/2026", "02/12/2026"],
            open=[price, price],
            high=[price + 1, price + 1],
            low=[price - 1, price - 1],
            close=[price, price],
        )


class FakeRates:
    def __init__(self, rates: dict[tuple[str, str], float] | None = None) -> None:
        self.rates = rates or {("USD", "PLN"): 4.0, ("EUR", "PLN"): 4.25}
        self.calls = 0

    def rate(self, from_currency: str, to_currency: str, day: date) -> float | None:
        self.calls += 1
        return self.rates.get((from_currency, to_currency))
