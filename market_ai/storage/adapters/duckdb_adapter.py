"""DuckDB-backed analytical storage adapter."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from market_ai.storage.adapters.base import OptionalStorageAdapter


class DuckDBAdapter(OptionalStorageAdapter):
    adapter_name = "duckdb"
    dependency_names = ("duckdb",)

    def __init__(self, database_path: str | Path = ":memory:") -> None:
        self.database_path = str(database_path)
        self._connection = None

    def _connect(self):
        self.require_available()
        import duckdb

        if self._connection is None:
            self._connection = duckdb.connect(self.database_path)
        return self._connection

    @staticmethod
    def _quote_identifier(identifier: str) -> str:
        return '"' + identifier.replace('"', '""') + '"'

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def write_frame(self, frame: pd.DataFrame, target: Any) -> int:
        self.require_available()
        table_name = self._quote_identifier(self._normalize_target(target))
        prepared = self._prepare_frame_for_storage(frame)

        connection = self._connect()
        connection.register("_storage_frame", prepared)
        connection.execute(f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM _storage_frame")
        return len(prepared)

    def read_frame(self, target: Any) -> pd.DataFrame:
        self.require_available()
        table_name = self._quote_identifier(self._normalize_target(target))
        connection = self._connect()
        frame = connection.execute(f"SELECT * FROM {table_name}").fetchdf()
        return self._restore_frame_index(frame)
