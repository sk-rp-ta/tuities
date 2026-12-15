"""Currency conversion with rates cached in the database."""

from __future__ import annotations

from datetime import date
from typing import Protocol

from tuities.services.database import Database


class RateSource(Protocol):
    def rate(self, from_currency: str, to_currency: str, day: date) -> float | None: ...


class FrankfurterRateSource:
    """ECB reference rates from frankfurter.dev (free, no API key). Blocking."""

    URL = "https://api.frankfurter.dev/v1/{day}?base={base}&symbols={symbol}"

    def rate(self, from_currency: str, to_currency: str, day: date) -> float | None:
        import httpx

        url = self.URL.format(day=day.isoformat(), base=from_currency, symbol=to_currency)
        response = httpx.get(url, timeout=10, follow_redirects=True)
        response.raise_for_status()
        rate = response.json().get("rates", {}).get(to_currency)
        return float(rate) if rate is not None else None


class CurrencyService:
    def __init__(self, db: Database, source: RateSource | None = None) -> None:
        self.db = db
        self.source = source if source is not None else FrankfurterRateSource()

    def convert(self, amount: float, from_currency: str, to_currency: str, day: date) -> float:
        if from_currency == to_currency:
            return amount
        return amount * self.rate(from_currency, to_currency, day)

    def rate(self, from_currency: str, to_currency: str, day: date) -> float:
        key = day.isoformat()
        if (cached := self.db.get_exchange_rate(key, from_currency, to_currency)) is not None:
            return cached
        if (reverse := self.db.get_exchange_rate(key, to_currency, from_currency)) is not None:
            return 1 / reverse

        rate = self.source.rate(from_currency, to_currency, day)
        if rate is None:
            raise LookupError(f"No exchange rate {from_currency}->{to_currency} for {key}")
        self.db.add_exchange_rate(key, from_currency, to_currency, rate)
        return rate
