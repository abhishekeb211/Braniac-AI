"""Parquet exporter for storage roundtrip workflows."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from market_ai.storage.adapters.base import AdapterAvailability, OptionalStorageAdapter


class ParquetExporter(OptionalStorageAdapter):
    adapter_name = "parquet"
    dependency_names = ("pyarrow", "fastparquet")

    def is_available(self) -> bool:
        import importlib.util

        return any(importlib.util.find_spec(dependency) is not None for dependency in self.dependency_names)

    def availability(self):
        import importlib.util

        missing = [dependency for dependency in self.dependency_names if importlib.util.find_spec(dependency) is None]
        return AdapterAvailability(
            name=self.adapter_name,
            available=not len(missing) == len(self.dependency_names),
            dependencies=self.dependency_names,
            reason="" if len(missing) != len(self.dependency_names) else f"Missing dependencies: {', '.join(missing)}",
        )

    def write_frame(self, frame: pd.DataFrame, target: Any) -> Path:
        self.require_available()
        path = Path(self._normalize_target(target))
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_parquet(path, compression="snappy")
        return path

    def read_frame(self, target: Any) -> pd.DataFrame:
        self.require_available()
        path = Path(self._normalize_target(target))
        if not path.exists():
            raise FileNotFoundError(path)
        return pd.read_parquet(path)
