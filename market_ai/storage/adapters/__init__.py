"""Optional storage adapters for analytical and export workflows."""

from market_ai.storage.adapters.base import AdapterAvailability, OptionalStorageAdapter, StorageAdapter
from market_ai.storage.adapters.duckdb_adapter import DuckDBAdapter
from market_ai.storage.adapters.parquet_exporter import ParquetExporter

__all__ = [
    "AdapterAvailability",
    "DuckDBAdapter",
    "OptionalStorageAdapter",
    "ParquetExporter",
    "StorageAdapter",
]
