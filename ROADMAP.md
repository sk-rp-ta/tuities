# Roadmap

Tasks are worked top to bottom. Each one should end with green CI.

## Stage 0 — Foundation ✅

- [x] Proper package entry points (`tuities` command, `python -m tuities`)
- [x] pytest + pytest-asyncio + coverage, Textual Pilot UI tests
- [x] Ruff lint + format
- [x] GitHub Actions CI (lint, tests on 3.12/3.13, Linux/macOS/Windows)
- [x] Agent instructions (`CLAUDE.md`)

## Stage 1 — Data layer ✅

- [x] Port the local prototype (wallets, operations, SQLite, currency cache, calculator,
      stocks/statistics views) into `src/`
- [x] `MarketDataProvider` protocol (quote, history, daily_closes, candles) + `YFinanceProvider`;
      `FakeProvider` for tests; injected into the app (`Tuities(provider=...)`)
- [x] Typed errors from `quote`/`history`: unknown ticker, no network, rate limiting
- [x] SQLite database in `~/.config/tuities/tuities.db` (`$TUITIES_DB` overrides)
- [x] Add/remove operations from the UI (replaces the random-operation stub)
- [x] Store price bars per ticker in SQLite (1m, 1h, 1d, 1wk; other intervals composed from
      them); later requests only fetch what's missing
- [ ] Show market data errors in the UI (unknown ticker, no network, rate limiting)

## Stage 2 — Net worth: all savings in one place (PLN)

Goal: one screen with the total value of everything (XTB, E*TRADE, PKO, PPE at ING),
refreshed live. Base currency PLN.

- [ ] Cash/manual balances: a wallet can hold cash or a manually entered value
      (PKO account, PPE at ING) with a "last updated" date
- [ ] `PortfolioService`: current value per wallet converted to PLN (live USD/EUR rates)
- [ ] Home tab becomes a net-worth dashboard: total in PLN, per-wallet breakdown, daily change
- [ ] Periodic refresh (e.g. every 60 s during market hours) in a worker
- [ ] Statistics in PLN (convert history with daily rates; currently per-wallet currency)

## Stage 3 — Automation (last)

- [ ] XTB: import positions/operations from the xStation export (XTB has had no API
      since 14 March 2025)
- [ ] E*TRADE: official API (OAuth) — sync positions and cash automatically
- [ ] PPE at ING: fetch fund unit prices automatically (units × NAV) if a source exists
- [ ] PKO: manual balance (open-banking access requires a licensed aggregator)

## Later

- Favourites/watchlist with live prices and % change
- Company details: P/E, market cap, dividend, news (the local GPW scraper is parked —
  it needs `requests`/`beautifulsoup4` and a fix of its import paths)
