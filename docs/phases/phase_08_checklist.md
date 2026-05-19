# Phase 8 Checklist: Options Chain and Derivatives Data

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## Baseline
- [x] Active plan Phase 8 requirements mapped: option chain, expiry filters, Greeks, OI/IV analytics, PCR, Max Pain, ATM/ITM/OTM classification.
- [x] Existing instrument master fields confirmed for expiry, strike, and option type.
- [x] No concrete licensed external derivatives feed is configured.

## Implementation
- [x] Added persisted `option_chain_snapshots` schema and ORM model.
- [x] Added internal option snapshot ingestion endpoint.
- [x] Added option chain query endpoint with expiry filtering.
- [x] Added expiry list endpoint.
- [x] Added analytics endpoint for PCR, Max Pain, IV by strike, and OI by strike.
- [x] Added moneyness classification and liquidity warning flags.
- [x] Added Greek fields: delta, gamma, theta, vega, rho.
- [x] Kept data sourcing internal/fail-closed; no unlicensed external scraping added.

## Verification
- [x] Phase 8 targeted tests passed.
- [x] Ruff targeted scope passed.
- [x] Full project health gate passed.
