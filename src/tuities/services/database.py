"""SQLite persistence for wallets, operations and cached exchange rates and price bars."""

from __future__ import annotations

import os
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import NamedTuple

from tuities.data.models import PriceBar
from tuities.datatypes.operation import Operation
from tuities.datatypes.wallet import Wallet

# Earliest time a coverage range can start at: "all history was fetched".
BEGINNING = datetime(1900, 1, 1, tzinfo=UTC)


class BarCoverage(NamedTuple):
    """Bars of one ticker and interval are stored from ``start`` until ``fetched_at``."""

    start: datetime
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
                """CREATE TABLE IF NOT EXISTS price_bars (
                    ticker TEXT NOT NULL,
                    interval TEXT NOT NULL,
                    ts INTEGER NOT NULL,
                    open REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    close REAL NOT NULL,
                    volume INTEGER NOT NULL,
                    PRIMARY KEY(ticker, interval, ts)
                )"""
            )
            # Times without a bar (nights, weekends, holidays) are only "known empty" inside
            # this range.
            c.execute(
                """CREATE TABLE IF NOT EXISTS bar_coverage (
                    ticker TEXT NOT NULL,
                    interval TEXT NOT NULL,
                    start INTEGER NOT NULL,
                    fetched_at INTEGER NOT NULL,
                    PRIMARY KEY(ticker, interval)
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

    # Price-bar cache (timestamps are Unix seconds, UTC)

    def get_bars(self, ticker: str, interval: str, start: datetime | None) -> list[PriceBar]:
        since = int(start.timestamp()) if start is not None else -(2**62)
        with self._connect() as c:
            rows = c.execute(
                """SELECT ts, open, high, low, close, volume FROM price_bars
                WHERE ticker = ? AND interval = ? AND ts >= ? ORDER BY ts""",
                (ticker, interval, since),
            ).fetchall()
        return [
            PriceBar(_from_unix(ts), o, h, low, close, volume)
            for ts, o, h, low, close, volume in rows
        ]

    def save_bars(self, ticker: str, interval: str, bars: list[PriceBar]) -> None:
        with self._connect() as c:
            c.executemany(
                """INSERT OR REPLACE INTO price_bars
                (ticker, interval, ts, open, high, low, close, volume)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                [(ticker, interval, int(b.timestamp.timestamp()), *_ohlcv(b)) for b in bars],
            )

    def last_bar_time(self, ticker: str, interval: str) -> datetime | None:
        with self._connect() as c:
            row = c.execute(
                "SELECT MAX(ts) FROM price_bars WHERE ticker = ? AND interval = ?",
                (ticker, interval),
            ).fetchone()
        return _from_unix(row[0]) if row[0] is not None else None

    def get_bar_coverage(self, ticker: str, interval: str) -> BarCoverage | None:
        with self._connect() as c:
            row = c.execute(
                "SELECT start, fetched_at FROM bar_coverage WHERE ticker = ? AND interval = ?",
                (ticker, interval),
            ).fetchone()
        if row is None:
            return None
        return BarCoverage(_from_unix(row[0]), _from_unix(row[1]))

    def set_bar_coverage(self, ticker: str, interval: str, coverage: BarCoverage) -> None:
        with self._connect() as c:
            c.execute(
                """INSERT OR REPLACE INTO bar_coverage (ticker, interval, start, fetched_at)
                VALUES (?, ?, ?, ?)""",
                (
                    ticker,
                    interval,
                    int(coverage.start.timestamp()),
                    int(coverage.fetched_at.timestamp()),
                ),
            )


def _ohlcv(bar: PriceBar) -> tuple[float, float, float, float, int]:
    return (bar.open, bar.high, bar.low, bar.close, bar.volume)


_UNIX_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _from_unix(seconds: int) -> datetime:
    """Like ``datetime.fromtimestamp(seconds, UTC)``, but also before 1970 on Windows."""
    return _UNIX_EPOCH + timedelta(seconds=seconds)
