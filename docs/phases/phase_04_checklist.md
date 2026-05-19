# Phase 04 Checklist - Charting System

Status: done

## Acceptance Map

- [x] Baseline inventory mapped against specification and current code paths
- [x] Chart workspace API added for historical data and indicator payloads
- [x] Drawing persistence added through chart annotations
- [x] Layout persistence added through user preferences
- [x] Phase 4 unit regression coverage added
- [x] Phase 4 full gate green after implementation

## Verification Evidence

- Spec source: [docs/FULL_TRADING_PLATFORM_SPECIFICATION.md](docs/FULL_TRADING_PLATFORM_SPECIFICATION.md)
- Chart workspace router: [services/api/routers/charts.py](services/api/routers/charts.py)
- Historical chart data anchor: [services/api/routers/assets.py](services/api/routers/assets.py)
- Chart annotation schema: [market_ai/db/models.py](market_ai/db/models.py)
- Chart layout storage: [services/api/routers/auth.py](services/api/routers/auth.py)

## Baseline Notes

- Phase 3 is complete and signed off.
- Phase 4 reuses the existing OHLCV store and chart annotations rather than introducing a duplicate chart database.
- User preference storage is the lowest-risk persistence path for saved chart layouts and themes.

## Open Items

- [x] Map exact charting schema and persistence surfaces.
- [x] Identify indicator and drawing contract tests.
- [x] Identify the chart workspace API surface.
