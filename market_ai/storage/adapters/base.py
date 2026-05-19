"""Common storage adapter abstractions for Phase 48."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import importlib.util
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import pandas as pd


INDEX_COLUMN_NAME = "__storage_index__"


@dataclass(frozen=True)
class AdapterAvailability:
    name: str
    available: bool
    dependencies: tuple[str, ...]
    reason: str = ""


@runtime_checkable
class StorageAdapter(Protocol):
    adapter_name: str

    def is_available(self) -> bool: ...

    def availability(self) -> AdapterAvailability: ...

    def require_available(self) -> None: ...

    def read_frame(self, target: Any) -> pd.DataFrame: ...

    def write_frame(self, frame: pd.DataFrame, target: Any) -> Any: ...


class OptionalStorageAdapter(ABC):
    """Base class for storage adapters that depend on optional packages."""

    adapter_name = "storage"
    dependency_names: tuple[str, ...] = ()

    def is_available(self) -> bool:
        return all(importlib.util.find_spec(dependency) is not None for dependency in self.dependency_names)

    def availability(self) -> AdapterAvailability:
        missing = [dependency for dependency in self.dependency_names if importlib.util.find_spec(dependency) is None]
        return AdapterAvailability(
            name=self.adapter_name,
            available=not missing,
            dependencies=self.dependency_names,
            reason="" if not missing else f"Missing dependencies: {', '.join(missing)}",
        )

    def require_available(self) -> None:
        availability = self.availability()
        if not availability.available:
            raise RuntimeError(
                f"{self.adapter_name} adapter is unavailable. {availability.reason or 'Missing optional dependency.'}"
            )

    def _normalize_target(self, target: Any) -> str:
        if isinstance(target, Path):
            return str(target)
        return str(target)

    def _prepare_frame_for_storage(self, frame: pd.DataFrame) -> pd.DataFrame:
        prepared = frame.copy()
        prepared.insert(0, INDEX_COLUMN_NAME, frame.index)
        return prepared

    def _restore_frame_index(self, frame: pd.DataFrame) -> pd.DataFrame:
        if INDEX_COLUMN_NAME not in frame.columns:
            return frame

        restored = frame.copy()
        index_values = restored.pop(INDEX_COLUMN_NAME)
        restored.index = pd.Index(pd.to_datetime(index_values, utc=True, errors="ignore"))
        return restored

    @abstractmethod
    def read_frame(self, target: Any) -> pd.DataFrame:
        raise NotImplementedError

    @abstractmethod
    def write_frame(self, frame: pd.DataFrame, target: Any) -> Any:
        raise NotImplementedError
