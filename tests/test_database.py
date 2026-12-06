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
