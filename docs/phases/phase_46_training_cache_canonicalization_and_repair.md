# Phase 46: Training Cache Canonicalization and Repair

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


Phase 46 closes the loop from the Phase 45 audit gate by preventing new duplicate timeframe buckets and providing a repair path for existing cache rows.

## Goals

- Canonicalize every cached OHLCV timestamp to its timeframe bucket before upsert.
- Keep `training_ohlcv` idempotent across repeated fallback and API syncs.
- Repair historical duplicate buckets without touching unrelated cache rows.
- Preserve a safe dry-run mode for maintenance workflows.

## Components

### Canonical Timestamp Buckets

- File: `market_ai/data/training_store.py`
- Function: `canonicalize_timestamp_for_timeframe(timestamp, timeframe)`

Examples:

- `1d`: `2026-01-01T15:30:00Z` becomes `2026-01-01T00:00:00Z`
- `5m`: `2026-01-01T09:17:31Z` becomes `2026-01-01T09:15:00Z`
- `1wk`: maps to the UTC start of the weekly period
- `1mo`: maps to the UTC start of the month

### Store-Level Prevention

- File: `market_ai/data/training_store.py`
- Method: `TrainingDataStore.save_data(...)`

All saves now canonicalize timestamps before hitting SQLite, so multiple rows in the same bucket conflict and update instead of creating hidden duplicates.

### Existing Cache Repair

- File: `market_ai/data/training_store.py`
- Method: `TrainingDataStore.compact_timeframe_buckets(symbol, timeframe)`

When multiple rows map to the same canonical bucket, the latest stored timestamp/id wins and the slice is rewritten with canonical timestamps.

### CLI

- File: `scripts/repair_training_cache.py`

Dry run:

```bash
python scripts/repair_training_cache.py --symbols "AAPL" --timeframes "1d"
```

Apply:

```bash
python scripts/repair_training_cache.py --symbols "AAPL" --timeframes "1d" --apply
```

## Verification

- Test file: `tests/unit/test_phase_46.py`
- Coverage:
  - daily timestamps are canonicalized on save
  - old duplicate buckets are compacted
  - intraday bucket flooring is deterministic
