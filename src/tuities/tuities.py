from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Footer, Header

from tuities.data import MarketDataProvider, YFinanceProvider


class Tuities(App):
    """Main Tuities application."""

    TITLE = "Tuities"
    SUB_TITLE = "Stock market tracker"

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        # Original behaviour: Ctrl+C quits the app (Textual's default is Ctrl+Q).
        Binding("ctrl+c", "quit", "Quit", show=False, priority=True),
    ]

    def __init__(self, provider: MarketDataProvider | None = None) -> None:
        super().__init__()
        self.provider: MarketDataProvider = provider or YFinanceProvider()

    def compose(self) -> ComposeResult:
        yield Header()
        yield Footer()
