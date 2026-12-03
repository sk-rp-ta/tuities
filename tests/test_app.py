"""UI tests driven by Textual's Pilot (headless, no real terminal needed)."""

from textual.widgets import Footer, Header

from tuities import Tuities
from tuities.data import FakeProvider, YFinanceProvider


def test_default_provider_is_yahoo() -> None:
    assert isinstance(Tuities().provider, YFinanceProvider)


def test_provider_is_injectable(app: Tuities, provider: FakeProvider) -> None:
    assert app.provider is provider


async def test_app_starts_with_header_and_footer(app: Tuities) -> None:
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.query_one(Header)
        assert app.query_one(Footer)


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
