# Phase 03 Release Notes - Watchlists, Search, and Market Overview

Date: 2026-05-17
Status: done

## Scope Delivered

- Added persistent watchlist tables:
  - watchlists
  - watchlist_items
- Added Alembic revision for watchlist persistence:
  - alembic/versions/014_watchlists_and_items.py
- Added watchlist APIs for:
  - create
  - rename
  - delete
  - add instrument
  - remove instrument
  - reorder instruments
  - import
  - export
  - multiple watchlists
  - default watchlist support
- Expanded watchlist item payloads with market-data columns:
  - last price
  - change
  - percentage change
  - volume
  - open interest
  - day high
  - day low
- Expanded global asset search filters for instrument discovery.
- Added market overview dashboard contract with movers and active lists.

## Verification Summary

- Targeted lint: passed.
- Targeted Phase 3 unit tests: passed.
- Full project gate: passed.
- Latest commands:
  - ruff check services/api/routers/assets.py tests/unit/test_phase_03_market_overview.py tests/unit/test_phase_03_watchlist_contract.py
  - pytest -q tests/unit/test_phase_03_market_overview.py tests/unit/test_phase_03_watchlist_contract.py tests/unit/test_assets_contract.py
  - python scripts/project_health.py --scope full

## Known Non-Blocking Warnings

- RequestsDependencyWarning in the local Python environment (urllib3/chardet/charset_normalizer mismatch warning).

## Forward Link

- Phase 4 baseline starts next: charting system and indicator expansion.
