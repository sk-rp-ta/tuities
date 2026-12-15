"""Shared pytest configuration.

Tests marked with ``@pytest.mark.network`` hit real services (e.g. Yahoo Finance).
They are skipped unless pytest is run with ``--run-network``, so the default test
suite is fast, deterministic and works offline / in CI.
"""

import pytest

from tests.fakes import FakeRates
from tuities import Tuities
from tuities.data import FakeProvider
from tuities.services.database import Database


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-network",
        action="store_true",
        default=False,
        help="run tests that need real internet access",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--run-network"):
        return
    skip_network = pytest.mark.skip(reason="needs --run-network")
    for item in items:
        if "network" in item.keywords:
            item.add_marker(skip_network)


@pytest.fixture
def db() -> Database:
    """An empty in-memory database."""
    return Database(":memory:")


@pytest.fixture
def provider() -> FakeProvider:
    """Offline market data with a few well-known symbols."""
    return FakeProvider.with_defaults()


@pytest.fixture
def app(db: Database, provider: FakeProvider) -> Tuities:
    """A fresh, fully offline application instance for Pilot-driven UI tests."""
    return Tuities(db=db, provider=provider, rates=FakeRates())
