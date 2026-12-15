"""UI tests driven by Textual's Pilot (headless, offline)."""

from textual.widgets import Button, Footer, Header, Input, Select, TabbedContent

from tuities import Tuities
from tuities.data import CachedProvider, FakeProvider, YFinanceProvider
from tuities.datatypes import Currency, Wallet
from tuities.services.database import Database
from tuities.views.wallets.data_table import WalletDataTable
from tuities.views.wallets.operation_add_modal import OperationAddModal
from tuities.views.wallets.wallet_add_modal import WalletAddModal


def test_default_provider_is_yahoo_cached_in_the_db(db: Database) -> None:
    provider = Tuities(db=db).provider
    assert isinstance(provider, CachedProvider)
    assert isinstance(provider.inner, YFinanceProvider)
    assert provider.db is db


def test_provider_is_injectable(app: Tuities, provider: FakeProvider) -> None:
    assert app.provider is provider


async def test_app_starts_with_header_footer_and_tabs(app: Tuities) -> None:
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.query_one(Header)
        assert app.query_one(Footer)
        assert app.query_one(TabbedContent).active == "home"


async def test_title(app: Tuities) -> None:
    async with app.run_test():
        assert app.title == "Tuities"
        assert app.sub_title == "Stock market tracker"


async def test_q_quits(app: Tuities) -> None:
    async with app.run_test() as pilot:
        await pilot.press("q")
        await pilot.pause()
        assert app._exit is True or not app.is_running


async def test_ctrl_c_quits(app: Tuities) -> None:
    async with app.run_test() as pilot:
        await pilot.press("ctrl+c")
        await pilot.pause()
        assert app._exit is True or not app.is_running


async def test_market_data_goes_through_provider(app: Tuities, provider: FakeProvider) -> None:
    async with app.run_test() as pilot:
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert any(call[0] == "candles" for call in provider.calls)


async def test_add_wallet_and_operation(app: Tuities) -> None:
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one(TabbedContent).active = "wallets"
        await pilot.pause()

        await pilot.click("#add_wallet_btn")
        await pilot.pause()
        modal = app.screen
        assert isinstance(modal, WalletAddModal)
        modal.query_one("#wallet_name", Input).value = "XTB"
        modal.query_one("#currency_select", Select).value = "USD"
        modal.query_one("#save_btn", Button).press()
        await pilot.pause()
        assert app.db.get_wallets() == [Wallet(1, "XTB", Currency.USD)]

        await pilot.click("#add_operation_btn")
        await pilot.pause()
        modal = app.screen
        assert isinstance(modal, OperationAddModal)
        modal.query_one("#ticker", Input).value = "aapl"
        modal.query_one("#amount", Input).value = "0.5"
        modal.query_one("#price", Input).value = "190"
        modal.query_one("#day", Input).value = "2025-01-02"
        modal.query_one("#save_btn", Button).press()
        await pilot.pause()

        [op] = app.db.get_operations(1)
        assert (op.ticker, op.amount, op.price) == ("AAPL", 0.5, 190)
        assert app.query_one(WalletDataTable).row_count == 1

        await pilot.click("#remove_operation_btn")
        await pilot.pause()
        assert app.db.get_operations(1) == []


async def test_invalid_operation_keeps_modal_open(app: Tuities) -> None:
    app.db.add_wallet(Wallet(None, "IKE", Currency.PLN))
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one(TabbedContent).active = "wallets"
        await pilot.pause()
        await pilot.click("#add_operation_btn")
        await pilot.pause()
        modal = app.screen
        modal.query_one("#ticker", Input).value = "PKN.WA"
        modal.query_one("#amount", Input).value = "abc"
        modal.query_one("#save_btn", Button).press()
        await pilot.pause()
        assert app.screen is modal
        assert app.db.get_operations() == []


async def test_candlestick_cycles_through_every_interval_from_the_cache(db: Database) -> None:
    from tuities.data.intervals import INTERVALS
    from tuities.widgets import Candlestick

    fake = FakeProvider.with_defaults()
    app = Tuities(db=db, provider=CachedProvider(fake, db, clock=lambda: fake.now))
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one(TabbedContent).active = "stocks"
        chart = app.query_one(Candlestick)
        chart.period_index = 1  # 5d: keeps the minute charts small
        chart.set_ticker("AAPL")
        await pilot.pause()
        for _ in INTERVALS:
            app.query_one("#interval_btn", Button).press()
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()
    assert {m for m, _ in fake.calls} == {"bars"}
    stored = {row[0] for row in db._memory.execute("SELECT DISTINCT interval FROM price_bars")}
    assert stored == {"1m", "1h", "1d", "1wk"}


async def test_single_candle_keeps_the_date_axis_around_it(db: Database) -> None:
    import re

    from textual_plotext import PlotextPlot

    from tuities.data import Candles
    from tuities.widgets import Candlestick

    class OneCandle(FakeProvider):
        def candles(self, ticker: str, period: str, interval: str) -> Candles:
            return Candles(["01/12/2026"], [1.0], [2.0], [0.5], [1.5])

    app = Tuities(db=db, provider=OneCandle.with_defaults())
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one(TabbedContent).active = "stocks"
        app.query_one(Candlestick).set_ticker("AAPL")
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()
        chart = re.sub(
            r"\x1b\[[0-9;]*m", "", app.query_one(Candlestick).query_one(PlotextPlot).plt.build()
        )
    years = {int(y) for y in re.findall(r"\d\d/\d\d/(\d{4})", chart)}
    assert years == {2026}
