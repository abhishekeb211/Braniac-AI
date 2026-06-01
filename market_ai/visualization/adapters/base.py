"""Visualization backend adapter base types.

Defines the ``VisualizationAdapter`` protocol and ``OptionalVisualizationAdapter``
ABC for optional charting/dashboard libraries.

Interface contract
------------------
Every adapter exposes three methods:

- ``candlestick(ohlcv) -> Any``   – render an OHLCV candlestick chart object.
- ``line(series) -> Any``         – render a simple line chart object.
- ``bar(series) -> Any``          – render a bar chart object.

Return type is ``Any`` because each library uses its own figure type.
Callers that need library-specific APIs can unwrap via ``isinstance`` guards.
All adapters are fail-closed.
"""

from __future__ import annotations

import importlib.util
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

import pandas as pd


@dataclass(frozen=True)
class EngineAvailability:
    """Availability report for a visualization backend adapter."""

    name: str
    available: bool
    dependency: str
    reason: str


@runtime_checkable
class VisualizationAdapter(Protocol):
    """Structural protocol for visualization backend adapters."""

    def is_available(self) -> bool: ...

    def availability(self) -> EngineAvailability: ...

    def require_available(self) -> None: ...

    def candlestick(self, ohlcv: pd.DataFrame) -> Any: ...

    def line(self, series: pd.Series, title: str = "") -> Any: ...

    def bar(self, series: pd.Series, title: str = "") -> Any: ...


class OptionalVisualizationAdapter(ABC):
    """Base class for optional-dependency visualization adapters."""

    engine_name: str = ""
    dependency_name: str = ""

    def is_available(self) -> bool:
        return importlib.util.find_spec(self.dependency_name) is not None

    def availability(self) -> EngineAvailability:
        available = self.is_available()
        return EngineAvailability(
            name=self.engine_name,
            available=available,
            dependency=self.dependency_name,
            reason="available" if available else f"'{self.dependency_name}' not installed",
        )

    def require_available(self) -> None:
        if not self.is_available():
            raise RuntimeError(
                f"Visualization backend '{self.engine_name}' is not available: "
                f"'{self.dependency_name}' is not installed."
            )

    @abstractmethod
    def candlestick(self, ohlcv: pd.DataFrame) -> Any: ...

    @abstractmethod
    def line(self, series: pd.Series, title: str = "") -> Any: ...

    @abstractmethod
    def bar(self, series: pd.Series, title: str = "") -> Any: ...
