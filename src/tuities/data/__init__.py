"""Market data layer: provider interface, implementations and shared types."""

from tuities.data.base import MarketDataProvider
from tuities.data.cached import CachedProvider
from tuities.data.errors import (
    DataUnavailableError,
    MarketDataError,
    RateLimitError,
    TickerNotFoundError,
)
from tuities.data.fake import FakeProvider
from tuities.data.models import PERIODS, Candles, Period, PriceBar, Quote, normalize_symbol
from tuities.data.yfinance_provider import YFinanceProvider

__all__ = [
    "PERIODS",
    "CachedProvider",
    "Candles",
    "DataUnavailableError",
    "FakeProvider",
    "MarketDataError",
    "MarketDataProvider",
    "Period",
    "PriceBar",
    "Quote",
    "RateLimitError",
    "TickerNotFoundError",
    "YFinanceProvider",
    "normalize_symbol",
]
