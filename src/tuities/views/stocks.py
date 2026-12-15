from textual.containers import HorizontalGroup, Vertical
from textual.widgets import Static

from tuities.widgets import Candlestick, SearchSelect

# Display name -> Yahoo Finance ticker (.WA = Warsaw Stock Exchange)
STOCKS: dict[str, str] = {
    "PKN Orlen": "PKN.WA",
    "PKO BP": "PKO.WA",
    "KGHM": "KGH.WA",
    "XTB": "XTB.WA",
    "Apple": "AAPL",
    "Microsoft": "MSFT",
    "Google": "GOOGL",
    "Amazon": "AMZN",
    "Tesla": "TSLA",
}


class StocksView(HorizontalGroup):
    DEFAULT_CSS = """
    StocksView { height: 1fr; }
    StocksView > #stock_list { width: 30; }
    """

    @staticmethod
    def title() -> str:
        return "📈 Stocks"

    def compose(self):
        with Vertical(id="stock_list"):
            yield Static("📊 Lista akcji")
            yield SearchSelect(options=list(STOCKS))
        with Vertical():
            yield Candlestick(ticker=STOCKS["PKN Orlen"])

    def on_search_select_chosen(self, event: SearchSelect.Chosen) -> None:
        self.query_one(Candlestick).set_ticker(STOCKS[event.value])
