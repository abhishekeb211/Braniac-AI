# Phase 45: Offline Training Cache Audit and Readiness Gate

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


This phase advances the Stage 13 offline model-training cache by adding a deterministic quality audit before cached bars are used for model training.

## Goals

- Detect missing or empty cache slices per symbol/timeframe.
- Validate OHLCV sanity: positive prices, high/low bounds, missing values, and volume anomalies.
- Report cache density and gap metrics with timeframe-aware tolerances.
- Detect stale cache windows when a freshness threshold is supplied.
- Detect multiple rows mapped to the same timeframe bucket, such as duplicate daily bars with different intraday timestamps.
- Provide a command-line readiness gate for local training workflows and CI.

## Components

### Training Cache Auditor

- File: `market_ai/data/training_audit.py`
- Main class: `TrainingCacheAuditor`
- Main methods:
  - `audit(symbol, timeframe, ...)`
  - `audit_many(symbols, timeframes, ...)`
  - `audit_frame(symbol, timeframe, df, ...)`
- Report dataclass: `TrainingCacheReport`

Each report includes:

- `status`: `clean`, `warning`, `failed`, `incomplete`, or `stale`
- `ready_for_training`
- row count and date coverage
- expected row estimate and coverage ratio
- gap count, max gap, and gap ratio
- stale age in days
- missing OHLCV rows
- invalid OHLC rows
- non-positive volume rows
- duplicate timestamp rows
- duplicate timeframe bucket rows
- machine-readable reason codes

### CLI

- File: `scripts/audit_training_cache.py`

Example:

```bash
python scripts/audit_training_cache.py --symbols "AAPL,TCS.NS,^NSEI" --timeframes "1h,4h,1d" --min-rows 100 --max-stale-days 7 --fail-on-blocked
```

JSON output:

```bash
python scripts/audit_training_cache.py --symbols "AAPL" --timeframes "1d" --format json
```

## Verification

- Test file: `tests/unit/test_phase_45.py`
- Coverage:
  - clean cache reports are training-ready
  - invalid OHLC rows block training readiness
  - stale cache windows are detected
  - duplicate timeframe buckets are blocked
  - multi-symbol audit summaries count ready and blocked results
