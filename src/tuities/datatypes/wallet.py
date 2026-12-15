from __future__ import annotations

from dataclasses import dataclass

from tuities.datatypes.currency import Currency


@dataclass
class Wallet:
    id: int | None
    name: str
    currency: Currency

    @property
    def label(self) -> str:
        return f"{self.name} ({self.currency.value})"

    @staticmethod
    def from_row(row: tuple) -> Wallet:
        return Wallet(id=row[0], name=row[1], currency=Currency(row[2]))

    def to_row(self) -> tuple:
        return (self.name, self.currency.value)
