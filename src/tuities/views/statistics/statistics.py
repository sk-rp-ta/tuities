"""Portfolio value over time and current weights, computed from the stored operations."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from textual import work
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import TabbedContent, TabPane
from textual_plotext import PlotextPlot

from tuities.services.calculator import Calculator

if TYPE_CHECKING:
    from tuities.tuities import Tuities

COLORS = ["red", "green", "blue", "yellow", "cyan", "magenta", "orange", "white"]


class StatisticsView(Vertical):
    @staticmethod
    def title() -> str:
        return "📊 Statistics"

    def compose(self) -> ComposeResult:
        with TabbedContent(initial="portfolio"):
            with TabPane("Portfolio", id="portfolio"):
                yield PlotextPlot(id="portfolio_plot")
            with TabPane("Weights", id="weights"):
                yield PlotextPlot(id="weights_plot")

    def on_mount(self) -> None:
        self.refresh_charts()

    @work(thread=True, exclusive=True, group="statistics")
    def refresh_charts(self) -> None:
        app = cast("Tuities", self.app)
        series: dict[str, tuple[list[str], list[float]]] = {}
        weights: dict[str, float] = {}
        all_ops = []
        for wallet in app.db.get_wallets():
            ops = app.db.get_operations(wallet.id)
            all_ops += ops
            values = Calculator(ops, app.provider).portfolio_values()
            if values:
                series[wallet.label] = (
                    [d.strftime("%d/%m/%Y") for d, _ in values],
                    [v for _, v in values],
                )
        if all_ops:
            weights = Calculator(all_ops, app.provider).weights()
        self.app.call_from_thread(self._draw, series, weights)

    def _draw(
        self, series: dict[str, tuple[list[str], list[float]]], weights: dict[str, float]
    ) -> None:
        portfolio = self.query_one("#portfolio_plot", PlotextPlot)
        plt = portfolio.plt
        plt.clear_figure()
        plt.title("Wallet value over time (in wallet currency)")
        for label, (dates, values) in series.items():
            plt.plot(dates, values, label=label)
        portfolio.refresh()

        weights_plot = self.query_one("#weights_plot", PlotextPlot)
        plt = weights_plot.plt
        plt.clear_figure()
        plt.title("Weights (%)")
        if weights:
            names = list(weights)
            plt.bar(names, [weights[n] for n in names], color=COLORS[: len(names)] or None)
        weights_plot.refresh()
