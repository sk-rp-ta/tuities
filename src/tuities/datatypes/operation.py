from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import Enum


class OperationType(Enum):
    BUY = "BUY"
    SELL = "SELL"
    DIVIDEND = "DIVIDEND"
    DEPOSIT = "DEPOSIT"
    WITHDRAW = "WITHDRAW"


def to_timestamp(day: date) -> int:
    """Unix timestamp (UTC midnight) for a calendar day. Portable, unlike strftime('%s')."""
    return int(datetime(day.year, day.month, day.day, tzinfo=UTC).timestamp())


def from_timestamp(timestamp: int) -> date:
    return datetime.fromtimestamp(timestamp, tz=UTC).date()


@dataclass
class Operation:
    id: int | None
    wallet_id: int
    ticker: str
    type: OperationType
    amount: float
    price: float
    timestamp: int

    @property
    def day(self) -> date:
        return from_timestamp(self.timestamp)

    @property
    def total(self) -> float:
        return self.amount * self.price

    @property
    def quantity_delta(self) -> float:
        """How this operation changes the number of units held of ``ticker``."""
        if self.type is OperationType.BUY:
            return self.amount
        if self.type is OperationType.SELL:
            return -self.amount
        return 0.0  # dividends and cash movements don't change share count

    @staticmethod
    def from_row(row: tuple) -> Operation:
        id_, wallet_id, ticker, type_, amount, price, timestamp = row
        return Operation(
            id=id_,
            wallet_id=wallet_id,
            ticker=ticker,
            type=OperationType(type_),
            amount=float(amount),
            price=float(price),
            timestamp=int(timestamp),
        )

    def to_row(self) -> tuple:
        return (
            self.wallet_id,
            self.ticker,
            self.type.value,
            self.amount,
            self.price,
            self.timestamp,
        )
