from __future__ import annotations

from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Footer, Header, TabbedContent, TabPane

from tuities.data import CachedProvider, MarketDataProvider, YFinanceProvider
from tuities.services.currency import CurrencyService, RateSource
from tuities.services.database import Database, default_db_path
from tuities.services.logger import get_logger
from tuities.views.favourites import FavouritesView
from tuities.views.home import HomeView
from tuities.views.statistics import StatisticsView
from tuities.views.stocks import StocksView
from tuities.views.wallets import WalletsView


class Tuities(App):
    """Main Tuities application.

    Services are injected so tests can run offline with fakes and an in-memory database.
    """

    TITLE = "Tuities"
    SUB_TITLE = "Stock market tracker"

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        # Original behaviour: Ctrl+C quits the app (Textual's default is Ctrl+Q).
        Binding("ctrl+c", "quit", "Quit", show=False, priority=True),
    ]

    def __init__(
        self,
        *,
        db: Database | None = None,
        provider: MarketDataProvider | None = None,
        rates: RateSource | None = None,
        log_file: str | Path | None = None,
    ) -> None:
        super().__init__()
        if db is None:
            db = Database(default_db_path())
            log_file = log_file or Path(db.path).with_name("tuities.log")
        self.db = db
        self.provider: MarketDataProvider = provider or CachedProvider(YFinanceProvider(), db)
        self.currency = CurrencyService(db, rates)
        self.log_file = log_file
        get_logger(log_file)

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent(initial="home"):
            with TabPane(HomeView.title(), id="home"):
                yield HomeView()
            with TabPane(WalletsView.title(), id="wallets"):
                yield WalletsView()
            with TabPane(StocksView.title(), id="stocks"):
                yield StocksView()
            with TabPane(FavouritesView.title(), id="favourites"):
                yield FavouritesView()
            with TabPane(StatisticsView.title(), id="statistics"):
                yield StatisticsView()
        yield Footer()
