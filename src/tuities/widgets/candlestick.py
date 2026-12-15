from __future__ import annotations

from typing import TYPE_CHECKING, cast

from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widget import Widget
from textual.widgets import Button
from textual_plotext import PlotextPlot

from tuities.data import Candles
from tuities.data.intervals import is_intraday

if TYPE_CHECKING:
    from tuities.tuities import Tuities

PERIODS = ["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max"]
INTERVALS = ["1m", "2m", "5m", "15m", "30m", "60m", "90m", "1h", "1d", "5d", "1wk", "1mo", "3mo"]


class Candlestick(Widget):
    DEFAULT_CSS = """
    Candlestick { height: 1fr; }
    Candlestick > Vertical > Horizontal { height: auto; }
    """

    def __init__(self, ticker: str = "AAPL") -> None:
        super().__init__()
        self.ticker = ticker
        self.period_index = PERIODS.index("1y")
        self.interval_index = INTERVALS.index("1d")

    def compose(self) -> ComposeResult:
        with Vertical():
            with Horizontal():
                yield Button(PERIODS[self.period_index], id="period_btn")
                yield Button(INTERVALS[self.interval_index], id="interval_btn")
            yield PlotextPlot()

    def on_mount(self) -> None:
        self.load()

    def set_ticker(self, ticker: str) -> None:
        self.ticker = ticker
        self.load()

    @work(thread=True, exclusive=True, group="candles")
    def load(self) -> None:
        app = cast("Tuities", self.app)
        candles = app.provider.candles(
            self.ticker, PERIODS[self.period_index], INTERVALS[self.interval_index]
        )
        self.app.call_from_thread(self._draw, candles)

    def _draw(self, candles: Candles) -> None:
        plot = self.query_one(PlotextPlot)
        plt = plot.plt
        plt.clear_figure()
        plt.title(self.ticker)
        intraday = is_intraday(INTERVALS[self.interval_index])
        plt.date_form("d/m/Y H:M" if intraday else "d/m/Y")
        if len(candles.dates) == 1:
            # A single date gives plotext a zero-width axis, which it spreads over centuries
            # (dates before 1970 then crash on Windows); give it some room instead.
            at = plt.string_to_time(candles.dates[0])
            pad = 3600 if intraday else 86400
            plt.xlim(at - pad, at + pad)
        if candles.dates:
            plt.candlestick(
                candles.dates,
                {
                    "Open": candles.open,
                    "High": candles.high,
                    "Low": candles.low,
                    "Close": candles.close,
                },
            )
        plot.refresh()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "period_btn":
            self.period_index = (self.period_index + 1) % len(PERIODS)
            event.button.label = PERIODS[self.period_index]
        elif event.button.id == "interval_btn":
            self.interval_index = (self.interval_index + 1) % len(INTERVALS)
            event.button.label = INTERVALS[self.interval_index]
        else:
            return
        self.load()
