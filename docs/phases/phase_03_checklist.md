# Phase 03 Checklist - Watchlists, Search, and Market Overview

Status: done

## Acceptance Map

- [x] Baseline inventory mapped against specification and current code paths
- [x] Persistent watchlist schema added for user watchlists and items
- [x] Watchlist CRUD and item management endpoints added
- [x] Watchlist column contract expanded for price and market fields
- [x] Global search broadened for instrument discovery filters
- [x] Market overview dashboard contract added
- [x] Phase 3 unit regression coverage added
- [x] Phase 3 full gate green after implementation

## Verification Evidence

- Spec source: [docs/FULL_TRADING_PLATFORM_SPECIFICATION.md](docs/FULL_TRADING_PLATFORM_SPECIFICATION.md)
- Search and overview router: [services/api/routers/assets.py](services/api/routers/assets.py)
- Watchlist router: [services/api/routers/portfolio.py](services/api/routers/portfolio.py)
- Watchlist schema: [market_ai/db/models.py](market_ai/db/models.py)
- Watchlist migration: [alembic/versions/014_watchlists_and_items.py](alembic/versions/014_watchlists_and_items.py)

## Baseline Notes

- Phase 2 is complete and signed off.
- Phase 3 stays aligned to the existing asset registry and OHLCV store rather than introducing a parallel discovery index.
- Market overview widgets are sourced from existing daily bars so the phase can ship without a new aggregation pipeline.

## Open Items

- [x] Map exact schema changes for watchlist persistence.
- [x] Identify the smallest API surface for search and overview.
- [x] Identify regression tests for watchlist and overview contracts.
