# Phase 02 Checklist - Market Data and Instrument Master

Status: done

## Acceptance Map

- [x] Baseline inventory mapped against specification and current code paths
- [x] Existing `Asset` model identified as the instrument-master anchor
- [x] Existing OHLCV ingestion and storage path identified
- [x] Instrument master fields added for lot size, tick size, expiry, strike price, option type, sector, index membership, and trading status
- [x] Live market data feed contract defined for real-time updates
- [x] Historical data service coverage extended to 1m, 3m, 5m, 15m, and 1h intervals
- [x] Phase 2 unit and integration regression coverage added
- [x] Phase 2 full gate green after implementation

## Verification Evidence

- Spec source: [docs/FULL_TRADING_PLATFORM_SPECIFICATION.md](docs/FULL_TRADING_PLATFORM_SPECIFICATION.md)
- Current instrument-master anchor: [market_ai/db/models.py](market_ai/db/models.py)
- Current ingest path: [services/api/routers/ingest.py](services/api/routers/ingest.py)
- Current asset resolver: [market_ai/data/assets/asset_resolver.py](market_ai/data/assets/asset_resolver.py)
- Current seeding script: [scripts/seed_assets.py](scripts/seed_assets.py)

## Baseline Notes

- Phase 1 is complete and signed off.
- Phase 2 implementation should stay aligned to the existing `Asset`-centric schema instead of introducing a second instrument registry unless the spec forces it.
- The current data stack already persists OHLCV bars and data-source audits, which can be extended for Phase 2 without replacing the ingest pipeline.

## Open Items

- [x] Map exact schema changes for instrument master extensions.
- [x] Identify the smallest API surface for live quote access.
- [x] Identify tests that should be tagged for Phase 2 regression runs.
