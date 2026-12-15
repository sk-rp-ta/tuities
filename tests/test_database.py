import sqlite3
from datetime import date
from pathlib import Path

from tuities.datatypes import Currency, Operation, OperationType, Wallet
from tuities.datatypes.operation import to_timestamp
from tuities.services.database import Database, default_db_path


def _op(wallet_id: int, ticker: str = "AAPL", amount: float = 1.5) -> Operation:
    return Operation(
        None, wallet_id, ticker, OperationType.BUY, amount, 10.0, to_timestamp(date(2025, 1, 2))
    )


def test_wallet_crud(db: Database) -> None:
    wid = db.add_wallet(Wallet(None, "XTB", Currency.PLN))
    assert db.get_wallets() == [Wallet(wid, "XTB", Currency.PLN)]
    db.delete_wallet(wid)
    assert db.get_wallets() == []


def test_operations_are_per_wallet_and_deleted_with_wallet(db: Database) -> None:
    a = db.add_wallet(Wallet(None, "A", Currency.PLN))
    b = db.add_wallet(Wallet(None, "B", Currency.USD))
    db.add_operation(_op(a, amount=0.5))
    db.add_operation(_op(b, "MSFT"))
    assert [o.amount for o in db.get_operations(a)] == [0.5]
    assert len(db.get_operations()) == 2
    db.delete_wallet(a)
    assert [o.ticker for o in db.get_operations()] == ["MSFT"]


def test_delete_operation(db: Database) -> None:
    wid = db.add_wallet(Wallet(None, "A", Currency.PLN))
    op_id = db.add_operation(_op(wid))
    db.delete_operation(op_id)
    assert db.get_operations(wid) == []


def test_exchange_rate_cache(db: Database) -> None:
    assert db.get_exchange_rate("2025-01-02", "USD", "PLN") is None
    db.add_exchange_rate("2025-01-02", "USD", "PLN", 4.1)
    assert db.get_exchange_rate("2025-01-02", "USD", "PLN") == 4.1


def test_file_database_and_legacy_rate_table_migration(tmp_path: Path) -> None:
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as c:  # schema from the old local version
        c.execute(
            "CREATE TABLE exchange_rates (id INTEGER PRIMARY KEY, timestamp INTEGER, "
            "from_currency TEXT, to_currency TEXT, rate REAL)"
        )
    db = Database(path)
    db.add_exchange_rate("2025-01-02", "EUR", "PLN", 4.2)
    assert Database(path).get_exchange_rate("2025-01-02", "EUR", "PLN") == 4.2


def test_default_db_path_env_override(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TUITIES_DB", str(tmp_path / "x.db"))
    assert default_db_path() == tmp_path / "x.db"
    monkeypatch.delenv("TUITIES_DB")
    assert default_db_path().name == "tuities.db"


def test_price_bars_and_coverage(tmp_path: Path) -> None:
    from datetime import UTC, datetime, timedelta

    from tuities.data import PriceBar
    from tuities.services.database import BarCoverage

    db = Database(tmp_path / "bars.db")
    t0 = datetime(2026, 3, 10, 9, 0, tzinfo=UTC)
    bars = [PriceBar(t0 + timedelta(minutes=i), 1.0, 2.0, 0.5, 1.5, i) for i in range(3)]
    db.save_bars("AAPL", "1m", bars)
    db.save_bars("AAPL", "1h", bars[:1])
    assert db.get_bars("AAPL", "1m", None) == bars
    assert db.get_bars("AAPL", "1m", t0 + timedelta(minutes=1)) == bars[1:]
    assert db.get_bars("MSFT", "1m", None) == []
    assert db.last_bar_time("AAPL", "1m") == t0 + timedelta(minutes=2)
    assert db.last_bar_time("AAPL", "1d") is None

    replaced = PriceBar(bars[-1].timestamp, 1.0, 2.0, 0.5, 9.0, 99)
    db.save_bars("AAPL", "1m", [replaced])
    assert db.get_bars("AAPL", "1m", None)[-1] == replaced

    assert db.get_bar_coverage("AAPL", "1m") is None
    db.set_bar_coverage("AAPL", "1m", BarCoverage(t0, t0 + timedelta(hours=1)))
    assert db.get_bar_coverage("AAPL", "1m") == BarCoverage(t0, t0 + timedelta(hours=1))
    assert db.get_bar_coverage("AAPL", "1h") is None


def test_bar_times_before_1970_round_trip(db: Database) -> None:
    from datetime import UTC, datetime

    from tuities.data import PriceBar
    from tuities.services.database import BEGINNING, BarCoverage

    old = PriceBar(datetime(1962, 1, 2, tzinfo=UTC), 1.0, 1.0, 1.0, 1.0, 0)
    db.save_bars("IBM", "1d", [old])
    assert db.get_bars("IBM", "1d", None) == [old]
    assert db.last_bar_time("IBM", "1d") == old.timestamp
    db.set_bar_coverage("IBM", "1d", BarCoverage(BEGINNING, old.timestamp))
    assert db.get_bar_coverage("IBM", "1d") == BarCoverage(BEGINNING, old.timestamp)
