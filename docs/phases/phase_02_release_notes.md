# Phase 02 Release Notes - Market Data and Instrument Master

Date: 2026-05-17
Status: done

## Scope Delivered

- Extended instrument master schema on assets with:
  - lot size
  - tick size
  - expiry
  - strike price
  - option type
  - sector
  - index membership
  - trading status
- Added Alembic revision for instrument master extensions:
  - alembic/versions/013_instrument_master_fields.py
- Extended asset registration and response contracts with the new instrument-master fields.
- Expanded historical interval API contracts to include:
  - 1m, 3m, 5m, 15m, 1h, 1d, 1w, 1M
- Expanded source router interval support to include 3m and related provider mappings.
- Added a live quote snapshot API and real-time WebSocket stream contract:
  - GET /api/v1/market-data/quote/{symbol}
  - WS /api/v1/market-data/stream/{symbol}

## Verification Summary

- Targeted lint: passed.
- Targeted Phase 2 unit tests: passed.
- Full project gate: passed.
- Latest commands:
  - python -m ruff check ...
  - python -m pytest tests/unit/test_source_router_contract.py tests/unit/test_assets_contract.py tests/unit/test_market_data_quote.py -q
  - python scripts/project_health.py --scope full

## Known Non-Blocking Warnings

- RequestsDependencyWarning in local Python environment (urllib3/chardet/charset_normalizer mismatch warning).

## Forward Link

- Phase 3 baseline starts next: watchlists, search, and market overview.
