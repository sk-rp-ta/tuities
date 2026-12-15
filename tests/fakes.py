"""Offline stand-in for exchange rates (market data: ``tuities.data.FakeProvider``)."""

from __future__ import annotations

from datetime import date


class FakeRates:
    def __init__(self, rates: dict[tuple[str, str], float] | None = None) -> None:
        self.rates = rates or {("USD", "PLN"): 4.0, ("EUR", "PLN"): 4.25}
        self.calls = 0

    def rate(self, from_currency: str, to_currency: str, day: date) -> float | None:
        self.calls += 1
        return self.rates.get((from_currency, to_currency))
