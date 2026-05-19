from __future__ import annotations

import pytest

from market_ai.storage.adapters.base import AdapterAvailability
from market_ai.storage.adapters.duckdb_adapter import DuckDBAdapter
from market_ai.storage.adapters.parquet_exporter import ParquetExporter


def test_optional_storage_adapters_fail_closed_when_dependencies_missing(monkeypatch):
    monkeypatch.setattr(
        "market_ai.storage.adapters.base.importlib.util.find_spec",
        lambda _dependency: None,
    )

    duckdb_adapter = DuckDBAdapter()
    parquet_exporter = ParquetExporter()

    duckdb_availability = duckdb_adapter.availability()
    parquet_availability = parquet_exporter.availability()

    assert isinstance(duckdb_availability, AdapterAvailability)
    assert isinstance(parquet_availability, AdapterAvailability)
    assert duckdb_availability.available is False
    assert parquet_availability.available is False
    assert "duckdb" in duckdb_availability.reason
    assert "pyarrow" in parquet_availability.reason or "fastparquet" in parquet_availability.reason

    with pytest.raises(RuntimeError):
        duckdb_adapter.require_available()

    with pytest.raises(RuntimeError):
        parquet_exporter.require_available()


def test_optional_storage_adapters_report_available_when_dependencies_present(monkeypatch):
    def fake_find_spec(dependency: str):
        if dependency in {"duckdb", "pyarrow"}:
            return object()
        return None

    monkeypatch.setattr("market_ai.storage.adapters.base.importlib.util.find_spec", fake_find_spec)

    duckdb_adapter = DuckDBAdapter()
    parquet_exporter = ParquetExporter()

    assert duckdb_adapter.is_available() is True
    assert duckdb_adapter.availability().available is True
    assert parquet_exporter.is_available() is True
    assert parquet_exporter.availability().available is True
