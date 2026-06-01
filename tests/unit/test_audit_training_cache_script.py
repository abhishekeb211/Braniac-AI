from __future__ import annotations

from scripts.audit_training_cache import _audit_reports


class _FakeStore:
    def __init__(self):
        self.parquet_exports: list[str] = []
        self.duckdb_exports: list[str] = []

    def load_cached_data(self, symbol: str, timeframe: str):
        return {"symbol": symbol, "timeframe": timeframe}

    def export_parquet_snapshot(self, frame, snapshot_path):
        self.parquet_exports.append(str(snapshot_path))

    def export_duckdb_snapshot(self, table_name: str, frame):
        self.duckdb_exports.append(table_name)


class _FakeAuditor:
    def __init__(self):
        self.standard_calls = 0
        self.parquet_calls: list[tuple[str, str, str]] = []
        self.duckdb_calls: list[tuple[str, str, str]] = []

    def audit_many(self, symbols, timeframes):
        self.standard_calls += 1
        return ["default"]

    def audit_parquet_snapshot(self, symbol: str, timeframe: str, snapshot_path: str):
        self.parquet_calls.append((symbol, timeframe, snapshot_path))
        return f"parquet:{symbol}:{timeframe}"

    def audit_duckdb_snapshot(self, symbol: str, timeframe: str, table_name: str):
        self.duckdb_calls.append((symbol, timeframe, table_name))
        return f"duckdb:{symbol}:{timeframe}"


def test_audit_reports_uses_default_path_when_snapshot_backend_none(tmp_path):
    store = _FakeStore()
    auditor = _FakeAuditor()

    reports = _audit_reports(
        store,
        auditor,
        symbols=["AAPL"],
        timeframes=["1d"],
        snapshot_backend="none",
        snapshot_dir=str(tmp_path),
    )

    assert reports == ["default"]
    assert auditor.standard_calls == 1
    assert auditor.parquet_calls == []
    assert auditor.duckdb_calls == []


def test_audit_reports_uses_parquet_snapshot_backend(tmp_path):
    store = _FakeStore()
    auditor = _FakeAuditor()

    reports = _audit_reports(
        store,
        auditor,
        symbols=["AAPL"],
        timeframes=["1d"],
        snapshot_backend="parquet",
        snapshot_dir=str(tmp_path),
    )

    assert reports == ["parquet:AAPL:1d"]
    assert len(auditor.parquet_calls) == 1
    assert store.parquet_exports


def test_audit_reports_uses_duckdb_snapshot_backend(tmp_path):
    store = _FakeStore()
    auditor = _FakeAuditor()

    reports = _audit_reports(
        store,
        auditor,
        symbols=["AAPL"],
        timeframes=["1d"],
        snapshot_backend="duckdb",
        snapshot_dir=str(tmp_path),
    )

    assert reports == ["duckdb:AAPL:1d"]
    assert len(auditor.duckdb_calls) == 1
    assert store.duckdb_exports
