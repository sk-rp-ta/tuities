# Tuities — instructions for coding agents

Tuities is a terminal (TUI) stock-market tracker built with **Textual**, **yfinance** and
**plotext**. Python >= 3.12, dependencies managed with **Poetry**, `src/` layout.

## Commands

```bash
poetry install                      # install app + dev tools
poetry run tuities                  # run the app (also: python -m tuities)
poetry run pytest                   # fast offline test suite (what CI runs)
poetry run pytest --cov             # with coverage
poetry run pytest --run-network     # also run tests that hit Yahoo Finance
poetry run ruff check --fix .       # lint (+ autofix)
poetry run ruff format .            # format
poetry run textual console          # + `textual run --dev src/tuities/__main__.py` for live debugging
```

Definition of done for every change: `ruff check .`, `ruff format --check .` and `pytest`
all pass locally. CI (`.github/workflows/ci.yml`) runs the same on Linux/macOS/Windows.

## Layout

- `src/tuities/__init__.py` — public API (`Tuities`, `main`), console entry point.
- `src/tuities/tuities.py` — the Textual `App`; takes injected `db`, `provider`, `rates`.
- `src/tuities/data/` — market data layer:
  - `base.py` `MarketDataProvider` protocol (`quote`, `history`, `bars`, `daily_closes`,
    `candles`), sync → call from workers;
  - `models.py` `Quote`, `PriceBar`, `Candles`, `Period`; `errors.py` `MarketDataError` hierarchy
    (`TickerNotFoundError`, `RateLimitError`, `DataUnavailableError`) raised by `quote`/`history`;
  - `yfinance_provider.py` real source (inject `ticker_factory` to stub `quote`/`history`);
  - `intervals.py` — stored intervals (`1m`, `1h`, `1d`, `1wk`), composing the rest
    (`5m` from `1m`, `1mo` from `1d`, ...), Yahoo's history limits, chart periods;
  - `cached.py` `CachedProvider` — wraps a provider, stores `bars()` in SQLite (`price_bars`)
    and only fetches what's missing (the app's default: `CachedProvider(YFinanceProvider(), db)`);
  - `fake.py` `FakeProvider` — deterministic data, `fail_with()`, `calls` log.
- `src/tuities/datatypes/` — `Wallet`, `Operation`, `Currency` dataclasses/enums.
- `src/tuities/services/` — `database` (SQLite), `currency` (rates + cache),
  `calculator` (holdings/values), `logger`.
- `src/tuities/views/`, `src/tuities/widgets/` — one tab per view, reusable widgets.
- `src/tuities/__main__.py` — `python -m tuities`; `main.py` kept for backwards compatibility.
- `tests/` — pytest; `conftest.py` provides `app` (offline), `db` (in-memory), `provider`
  (`FakeProvider`) fixtures and the `network` marker; `tests/fakes.py` has `FakeRates`.
- `ROADMAP.md` — the task list agents work from.

## Working agreement

1. Pick the first unchecked task in `ROADMAP.md` (or the one the user names). Keep each change
   small enough to review in one sitting.
2. Write or update tests first where practical, then implement.
3. Run the definition-of-done checks. Never mark a task done with failing checks.
4. Tick the task in `ROADMAP.md`, commit on a feature branch with a descriptive message, and
   summarise: what changed, how it was tested, anything left open.
5. If a task needs a product decision (UX, data source, storage format), stop and ask instead
   of guessing.

## Rules

- **No network in default tests.** Market data must go through a provider interface so tests
  can use a fake. Tests that truly need Yahoo Finance are marked `@pytest.mark.network`.
- **UI tests use Textual's Pilot** (`async with app.run_test() as pilot:`); `asyncio_mode = auto`,
  so test functions are just `async def`.
- Keep blocking I/O (yfinance calls) off the UI thread — use Textual workers.
- All user-facing text (labels, titles, messages) is in English.
- Type-annotate public functions. Prefer small widgets/screens over one giant `App`.
- Don't add runtime dependencies without saying why in the summary.
