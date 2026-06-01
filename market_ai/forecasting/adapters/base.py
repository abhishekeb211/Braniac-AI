"""Forecasting and feature-extraction adapter base types.

Defines two adapter families for Phase 50:

1. **ForecastEngineAdapter** — wraps time-series forecasting libraries
   (``statsmodels``, ``prophet``).  Core method:
   ``forecast(series, horizon) -> ForecastResult``.

2. **FeatureExtractionAdapter** — wraps automated feature-extraction
   libraries (``tsfresh``).  Core method:
   ``extract_features(ohlcv, column_id) -> pd.DataFrame``.

Both families follow the same fail-closed availability pattern used by the
TA and backtesting adapter layers.
"""

from __future__ import annotations

import importlib.util
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Protocol, runtime_checkable

import pandas as pd


@dataclass(frozen=True)
class EngineAvailability:
    """Availability report for a forecasting or feature-extraction adapter."""

    name: str
    available: bool
    dependency: str
    reason: str


@dataclass(frozen=True)
class ForecastResult:
    """Standardised forecast output, engine-agnostic."""

    engine: str
    predictions: pd.Series
    lower_bound: Optional[pd.Series] = field(default=None)
    upper_bound: Optional[pd.Series] = field(default=None)


# ── Forecast adapters ─────────────────────────────────────────────────────────


@runtime_checkable
class ForecastEngineAdapter(Protocol):
    """Structural protocol for time-series forecast adapters."""

    def is_available(self) -> bool: ...

    def availability(self) -> EngineAvailability: ...

    def require_available(self) -> None: ...

    def forecast(
        self, series: pd.Series, horizon: int
    ) -> ForecastResult: ...


class OptionalForecastEngineAdapter(ABC):
    """Base class for optional-dependency forecast adapters."""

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
                f"Forecast engine '{self.engine_name}' is not available: "
                f"'{self.dependency_name}' is not installed."
            )

    @abstractmethod
    def forecast(self, series: pd.Series, horizon: int) -> ForecastResult: ...


# ── Feature-extraction adapters ───────────────────────────────────────────────


@runtime_checkable
class FeatureExtractionAdapter(Protocol):
    """Structural protocol for automated feature-extraction adapters."""

    def is_available(self) -> bool: ...

    def availability(self) -> EngineAvailability: ...

    def require_available(self) -> None: ...

    def extract_features(
        self, ohlcv: pd.DataFrame, column_id: str = "asset_id"
    ) -> pd.DataFrame: ...


class OptionalFeatureExtractionAdapter(ABC):
    """Base class for optional-dependency feature-extraction adapters."""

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
                f"Feature extraction engine '{self.engine_name}' is not available: "
                f"'{self.dependency_name}' is not installed."
            )

    @abstractmethod
    def extract_features(
        self, ohlcv: pd.DataFrame, column_id: str = "asset_id"
    ) -> pd.DataFrame: ...
