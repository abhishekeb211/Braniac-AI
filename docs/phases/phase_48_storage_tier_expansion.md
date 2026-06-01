# Phase 48: Storage Tier Expansion

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


Phase 48 extends storage options for research, analytics, and high-frequency telemetry workloads.

## Goals

- Add phased support for DuckDB and columnar file formats.
- Define optional archival and analytical storage patterns.
- Keep PostgreSQL/TimescaleDB as the default serving path.

## Planned Deliverables

- Storage profile matrix for relational, analytical, and archival paths.
- Export adapters for Parquet/HDF5/Zarr.
- Optional InfluxDB sink for high-frequency metrics.
- Integrity checks for export row/column consistency and timestamp fidelity.

## Dependencies

- Provider-catalog metadata from Phase 47.
- Existing data-quality and training-cache canonicalization guards.

## Verification Plan

- Add unit tests for format roundtrip integrity.
- Add integration checks for optional sink availability behavior.
- Add storage profile docs for default and optional paths.

## Exit Criteria

- Storage expansion remains additive and optional.
- No regression in current PostgreSQL/TimescaleDB ingestion workflows.

## Kickoff (2026-05-19)

Phase 47 is complete and Phase 48 implementation can start.

### Slice 1 Scope

- Define storage adapter interface boundaries for:
	- DuckDB analytical path (optional)
	- Parquet export path (optional)
- Preserve existing PostgreSQL/TimescaleDB as the default write/read path.
- Keep new adapters fail-closed when dependencies are unavailable.

### Slice 1 Initial Targets

- `market_ai/storage/adapters/base.py`: canonical adapter protocol.
- `market_ai/storage/adapters/duckdb_adapter.py`: DuckDB read/write adapter skeleton.
- `market_ai/storage/adapters/parquet_exporter.py`: Parquet export adapter skeleton.
- `tests/unit/storage/test_adapter_contract.py`: interface contract tests.
- `tests/unit/storage/test_parquet_roundtrip.py`: row/column and timestamp fidelity checks.

### Verification Matrix (Draft)

- Roundtrip row-count parity between source frame and exported frame.
- Column schema parity for required OHLCV + metadata columns.
- Timestamp fidelity checks:
	- timezone awareness preserved
	- ordering unchanged
	- no duplicate index rows introduced
- Dependency unavailable behavior:
	- adapter reports unsupported capability
	- default PostgreSQL/Timescale path remains unaffected

## Slice 1 Delivered (2026-05-19)

- Added the initial storage adapter boundary package:
	- `market_ai/storage/adapters/base.py`
	- `market_ai/storage/adapters/duckdb_adapter.py`
	- `market_ai/storage/adapters/parquet_exporter.py`
	- package exports in `market_ai/storage/adapters/__init__.py`
- Added unit coverage for adapter contracts and Parquet fidelity:
	- `tests/unit/storage/test_adapter_contract.py`
	- `tests/unit/storage/test_parquet_roundtrip.py`
- Validation summary:
	- targeted ruff: passed
	- targeted storage tests: passed (3 passed)
- Behavior confirmed:
	- optional dependencies fail closed when unavailable
	- Parquet roundtrip preserves row count, schema, timezone-aware index ordering, and timestamp fidelity
	- default PostgreSQL/Timescale workflow remains unchanged because no existing consumer was modified

### Next Slice Queue

- Add a narrow consumer integration point for storage adapters where the training cache or research workflow can opt into DuckDB/Parquet without changing default behavior.
- Add optional integration coverage only after a concrete consumer boundary exists.

## Slice 2 Delivered (2026-05-19)

- Added an opt-in consumer boundary in `market_ai/data/training_store.py` for the new storage adapters.
- Added explicit helper methods for optional adapter use:
	- `export_parquet_snapshot(...)`
	- `import_parquet_snapshot(...)`
	- `export_duckdb_snapshot(...)`
	- `import_duckdb_snapshot(...)`
- Default training-cache behavior remains unchanged; the existing SQLite-backed source-of-truth and current cache persistence flow were not replaced.
- Added focused tests proving:
	- opt-in Parquet adapter export works through the training-store seam
	- DuckDB export is fail-closed when unavailable
- Validation summary:
	- targeted ruff: passed
	- targeted tests: passed

### Next Slice Queue

- Add a narrow integration point for the training-cache path itself if a later slice needs to route a specific workflow through the new adapters.
- Expand optional backend coverage only after a concrete consumer need is identified.

## Slice 3 Delivered (2026-05-19)

- Added adapter-aware snapshot audit helpers in `market_ai/data/training_audit.py`:
	- `audit_parquet_snapshot(...)`
	- `audit_duckdb_snapshot(...)`
- Kept the default `audit(...)` and `audit_many(...)` behavior unchanged.
- Added focused tests proving:
	- the default audit path still uses the current cached-data workflow
	- Parquet snapshot audits call the opt-in storage seam
	- DuckDB snapshot audits call the opt-in storage seam
- Validation summary:
	- targeted ruff: passed
	- targeted tests: passed (8 passed)

### Next Slice Queue

- Add an explicit storage-backed maintenance workflow only if a later slice needs a concrete non-audit consumer.
- Keep future adapter work optional and bounded to a real call site.

## Slice 4 Delivered (2026-05-20)

- Added a concrete storage-backed maintenance workflow in `scripts/audit_training_cache.py`:
	- `--snapshot-backend` option: `none | parquet | duckdb`
	- `--snapshot-dir` for Parquet snapshot output
	- `--snapshot-duckdb-path` for DuckDB-backed snapshot audits
- Added helper functions for bounded maintenance orchestration:
	- `_audit_reports(...)`
	- `_snapshot_table_name(...)`
- Maintained default behavior:
	- `--snapshot-backend=none` preserves the existing audit path unchanged
	- optional backends remain additive and fail-closed
- Added focused script-level unit tests:
	- `tests/unit/test_audit_training_cache_script.py`
- Validation summary:
	- targeted ruff: passed
	- targeted tests: passed (11 passed)

### Next Slice Queue

- Pause further storage-surface expansion until a concrete production consumer requires it.
- If needed, add one bounded integration path in a research workflow before considering any broader storage refactor.
