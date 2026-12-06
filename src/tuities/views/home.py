from textual.containers import Vertical
from textual.widgets import Static


class HomeView(Vertical):
    @staticmethod
    def title() -> str:
        return "🏠 Home"

    def compose(self):
        yield Static("Strona główna - powitalny ekran", id="home_welcome")
