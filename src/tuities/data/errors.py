"""Errors raised by market data providers.

The UI only needs to handle these — never provider-specific exceptions.
"""


class MarketDataError(Exception):
    """Base class for all market data errors."""


class TickerNotFoundError(MarketDataError):
    """The requested symbol does not exist or has no data."""

    def __init__(self, symbol: str) -> None:
        super().__init__(f"Unknown ticker: {symbol}")
        self.symbol = symbol


class RateLimitError(MarketDataError):
    """The data source is throttling requests; retry later."""


class DataUnavailableError(MarketDataError):
    """Data could not be fetched (no network, upstream outage, malformed response)."""
