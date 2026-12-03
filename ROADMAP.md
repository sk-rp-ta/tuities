# Roadmap

Tasks are worked top to bottom. Each one should end with green CI.

## Stage 0 — Foundation ✅

- [x] Proper package entry points (`tuities` command, `python -m tuities`)
- [x] pytest + pytest-asyncio + coverage, Textual Pilot UI tests
- [x] Ruff lint + format
- [x] GitHub Actions CI (lint, tests on 3.12/3.13, Linux/macOS/Windows)
- [x] Agent instructions (`CLAUDE.md`)

## Stage 1 — Data layer ✅

- [x] `MarketDataProvider` protocol: quote(ticker), history(ticker, period)
- [x] `YFinanceProvider` implementation + `FakeProvider` for tests
- [x] Error handling: unknown ticker, no network, rate limiting
- [x] Provider injected into the app (`Tuities(provider=...)`)

## Later stages (proposed, to confirm)

Feature scope is still open. Candidates:

- Watchlist with live prices and % change, periodic refresh
- Price chart (plotext) with period selection
- Portfolio: positions, average cost, P/L
- Company details: P/E, market cap, dividend, news
- Persisting user data (watchlist/portfolio) in `~/.config/tuities`
