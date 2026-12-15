from textual.containers import Vertical
from textual.widgets import Static


class FavouritesView(Vertical):
    @staticmethod
    def title() -> str:
        return "⭐ Favourites"

    def compose(self):
        yield Static("Favourite companies — coming soon")
