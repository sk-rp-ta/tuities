"""Tuities — a simple TUI app for stock market tracking."""

from tuities.tuities import Tuities

__all__ = ["Tuities", "main"]


def main() -> None:
    """Console entry point."""
    Tuities().run()
