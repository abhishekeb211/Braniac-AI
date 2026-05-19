# Phase 8 Release Notes: Options Chain and Derivatives Data

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## Delivered
- Added `option_chain_snapshots` storage for point-in-time derivatives quotes and analytics.
- Added `/api/v1/options/snapshots` for internal/licensed snapshot ingestion.
- Added `/api/v1/options/chain/{underlying_symbol}` with expiry filtering and quote-level Greeks, spread, moneyness, OI buildup, and liquidity flags.
- Added `/api/v1/options/expiries/{underlying_symbol}`.
- Added `/api/v1/options/analytics/{underlying_symbol}` for PCR, Max Pain, IV by strike, and OI by strike.

## Data Policy
- Phase 8 deliberately does not add unofficial derivatives scraping.
- The API is ready for licensed NSE/BSE/broker/vendor snapshots through the internal ingestion endpoint.

## Verification
- Targeted Phase 8 tests passed: `5 passed`.
- Targeted Ruff passed.
- Full project health passed, including full unit suite, Alembic migration upgrade, and Docker integration.
