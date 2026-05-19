# Technical Reference: Stage 14 Training Cache Audit

Status: reference
Owner: ML platform engineering
Audience: ML engineering and operations stakeholders
Last reviewed: 2026-05-19
Document class: reference

Stage 14 adds a readiness gate for the Stage 13 offline model-training cache.

## Training Cache Auditor

- File: `market_ai/data/training_audit.py`
- Class: `TrainingCacheAuditor`
- Report: `TrainingCacheReport`

### Methods

```python
def audit(symbol: str, timeframe: str, ...) -> TrainingCacheReport
```

Audits one cached symbol/timeframe slice from `TrainingDataStore`.

```python
def audit_many(symbols: Iterable[str], timeframes: Iterable[str], ...) -> list[TrainingCacheReport]
```

Audits a grid of symbols and timeframes.

```python
def summarize_reports(reports: Iterable[TrainingCacheReport]) -> dict
```

Builds aggregate counts for CLI output and training readiness checks.

### Status Values

- `clean`: ready for training.
- `warning`: usable, but with non-blocking anomalies such as excessive gaps or zero volume rows.
- `failed`: blocked by invalid OHLCV, missing values, duplicate timestamps, duplicate timeframe buckets, or empty cache.
- `incomplete`: blocked because row count is below the requested minimum.
- `stale`: blocked because the newest candle exceeds the requested freshness threshold.

## CLI

- File: `scripts/audit_training_cache.py`

```bash
python scripts/audit_training_cache.py --symbols "AAPL,TCS.NS" --timeframes "1h,4h,1d" --min-rows 50 --max-stale-days 7 --fail-on-blocked
```

Use `--format json` for machine-readable output.

## Cache Repair

- File: `market_ai/data/training_store.py`
- Function: `canonicalize_timestamp_for_timeframe(timestamp, timeframe)`
- Method: `TrainingDataStore.compact_timeframe_buckets(symbol, timeframe)`
- CLI: `scripts/repair_training_cache.py`

The repair path canonicalizes timestamps and compacts duplicate timeframe buckets. The CLI runs in dry-run mode unless `--apply` is supplied.

```bash
python scripts/repair_training_cache.py --symbols "AAPL" --timeframes "1d" --apply
```
