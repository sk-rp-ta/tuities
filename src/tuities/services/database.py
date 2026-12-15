"""SQLite persistence for wallets, operations and cached exchange rates and prices."""

from __future__ import annotations

import os
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import NamedTuple

from tuities.datatypes.operation import Operation
from tuities.datatypes.wallet import Wallet


class PriceCoverage(NamedTuple):
    """The range of days whose closes are stored for a ticker, and when it was last fetched."""

    start: date
    end: date
    fetched_at: datetime


def default_db_path() -> Path:
    """``$TUITIES_DB`` if set, otherwise ``~/.config/tuities/tuities.db``."""
    if env := os.environ.get("TUITIES_DB"):
        return Path(env)
    return Path.home() / ".config" / "tuities" / "tuities.db"


class Database:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = str(path) if path is not None else str(default_db_path())
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        else:
            # A shared connection, otherwise every connect() would get a fresh empty DB.
            # Workers run on other threads, so allow cross-thread use behind a lock.
            self._memory = sqlite3.connect(":memory:", check_same_thread=False)
            self._lock = threading.RLock()
        self._create_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self.path == ":memory:":
            with self._lock:
                yield self._memory
                self._memory.commit()
            return
        connection = sqlite3.connect(self.path)
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            yield connection
            connection.commit()
        finally:
            connection.close()

    def _create_schema(self) -> None:
        with self._connect() as c:
            c.execute("PRAGMA foreign_keys = ON")
            c.execute(
                """CREATE TABLE IF NOT EXISTS wallets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    currency TEXT NOT NULL
                )"""
            )
            c.execute(
                """CREATE TABLE IF NOT EXISTS operations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    wallet_id INTEGER NOT NULL,
                    type TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    timestamp INTEGER NOT NULL,
                    amount REAL NOT NULL,
                    price REAL NOT NULL,
                    FOREIGN KEY(wallet_id) REFERENCES wallets(id) ON DELETE CASCADE
                )"""
            )
            # Older local databases created this cache with a `timestamp` column while the
            # queries used `date`, so it never worked. It's only a cache: rebuild it.
            columns = {row[1] for row in c.execute("PRAGMA table_info(exchange_rates)")}
            if columns and "date" not in columns:
                c.execute("DROP TABLE exchange_rates")
            c.execute(
                """CREATE TABLE IF NOT EXISTS exchange_rates (
                    date TEXT NOT NULL,
                    from_currency TEXT NOT NULL,
                    to_currency TEXT NOT NULL,
                    rate REAL NOT NULL,
                    PRIMARY KEY(date, from_currency, to_currency)
                )"""
            )
            c.execute(
                """CREATE TABLE IF NOT EXISTS daily_prices (
                    ticker TEXT NOT NULL,
                    date TEXT NOT NULL,
                    close REAL NOT NULL,
                    PRIMARY KEY(ticker, date)
                )"""
            )
            # Days without a row (weekends, holidays) are only "known empty" inside this range.
            c.execute(
                """CREATE TABLE IF NOT EXISTS price_coverage (
                    ticker TEXT PRIMARY KEY,
                    start TEXT NOT NULL,
                    end TEXT NOT NULL,
                    fetched_at TEXT NOT NULL
                )"""
            )

    # Wallets

    def add_wallet(self, wallet: Wallet) -> int:
        with self._connect() as c:
            cursor = c.execute(
                "INSERT INTO wallets (name, currency) VALUES (?, ?)", wallet.to_row()
            )
            return int(cursor.lastrowid)

    def get_wallets(self) -> list[Wallet]:
        with self._connect() as c:
            rows = c.execute("SELECT id, name, currency FROM wallets ORDER BY id").fetchall()
        return [Wallet.from_row(row) for row in rows]

    def delete_wallet(self, wallet_id: int) -> None:
        with self._connect() as c:
            c.execute("DELETE FROM operations WHERE wallet_id = ?", (wallet_id,))
            c.execute("DELETE FROM wallets WHERE id = ?", (wallet_id,))

    # Operations

    def add_operation(self, operation: Operation) -> int:
        with self._connect() as c:
            cursor = c.execute(
                """INSERT INTO operations (wallet_id, ticker, type, amount, price, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)""",
                operation.to_row(),
            )
            return int(cursor.lastrowid)

    def get_operations(self, wallet_id: int | None = None) -> list[Operation]:
        query = "SELECT id, wallet_id, ticker, type, amount, price, timestamp FROM operations"
        params: tuple = ()
        if wallet_id is not None:
            query += " WHERE wallet_id = ?"
            params = (wallet_id,)
        with self._connect() as c:
            rows = c.execute(query + " ORDER BY timestamp, id", params).fetchall()
        return [Operation.from_row(row) for row in rows]

    def delete_operation(self, operation_id: int) -> None:
        with self._connect() as c:
            c.execute("DELETE FROM operations WHERE id = ?", (operation_id,))

    # Exchange-rate cache

    def get_exchange_rate(self, date: str, from_currency: str, to_currency: str) -> float | None:
        with self._connect() as c:
            row = c.execute(
                """SELECT rate FROM exchange_rates
                WHERE date = ? AND from_currency = ? AND to_currency = ?""",
                (date, from_currency, to_currency),
            ).fetchone()
        return row[0] if row else None

    def add_exchange_rate(
        self, date: str, from_currency: str, to_currency: str, rate: float
    ) -> None:
        with self._connect() as c:
            c.execute(
                """INSERT OR REPLACE INTO exchange_rates (date, from_currency, to_currency, rate)
                VALUES (?, ?, ?, ?)""",
                (date, from_currency, to_currency, rate),
            )

    # Daily-price cache

    def get_daily_closes(self, ticker: str, start: date) -> list[tuple[date, float]]:
        with self._connect() as c:
            rows = c.execute(
                "SELECT date, close FROM daily_prices WHERE ticker = ? AND date >= ? ORDER BY date",
                (ticker, start.isoformat()),
            ).fetchall()
        return [(date.fromisoformat(d), close) for d, close in rows]

    def save_daily_closes(self, ticker: str, closes: list[tuple[date, float]]) -> None:
        with self._connect() as c:
            c.executemany(
                "INSERT OR REPLACE INTO daily_prices (ticker, date, close) VALUES (?, ?, ?)",
                [(ticker, d.isoformat(), close) for d, close in closes],
            )

    def get_price_coverage(self, ticker: str) -> PriceCoverage | None:
        with self._connect() as c:
            row = c.execute(
                "SELECT start, end, fetched_at FROM price_coverage WHERE ticker = ?", (ticker,)
            ).fetchone()
        if row is None:
            return None
        return PriceCoverage(
            date.fromisoformat(row[0]), date.fromisoformat(row[1]), datetime.fromisoformat(row[2])
        )

    def set_price_coverage(self, ticker: str, coverage: PriceCoverage) -> None:
        with self._connect() as c:
            c.execute(
                """INSERT OR REPLACE INTO price_coverage (ticker, start, end, fetched_at)
                VALUES (?, ?, ?, ?)""",
                (
                    ticker,
                    coverage.start.isoformat(),
                    coverage.end.isoformat(),
                    coverage.fetched_at.isoformat(),
                ),
            )
