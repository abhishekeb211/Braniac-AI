"""Forecast and feature-extraction engine registry.

Priority order for forecasting: statsmodels > prophet.
Feature extraction: tsfresh (sole adapter in Phase 50).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from market_ai.forecasting.adapters.base import (
    EngineAvailability,
    ForecastEngineAdapter,
    FeatureExtractionAdapter,
    OptionalForecastEngineAdapter,
    OptionalFeatureExtractionAdapter,
)
from market_ai.forecasting.adapters.statsmodels_adapter import StatsmodelsAdapter
from market_ai.forecasting.adapters.prophet_adapter import ProphetAdapter
from market_ai.forecasting.adapters.tsfresh_adapter import TsfreshAdapter

_forecast_singleton: Optional["ForecastEngineRegistry"] = None
_feature_singleton: Optional["FeatureExtractionRegistry"] = None


class ForecastEngineRegistry:
    """Priority-ordered registry of forecast engine adapters."""

    def __init__(self, adapters: Sequence[OptionalForecastEngineAdapter]) -> None:
        self._adapters: Dict[str, OptionalForecastEngineAdapter] = {
            a.engine_name: a for a in adapters
        }
        self._priority: List[str] = [a.engine_name for a in adapters]

    def resolve(self, engine_name: Optional[str] = None) -> ForecastEngineAdapter:
        if engine_name is not None:
            if engine_name not in self._adapters:
                raise RuntimeError(
                    f"Unknown forecast engine '{engine_name}'. "
                    f"Registered: {list(self._adapters.keys())}"
                )
            adapter = self._adapters[engine_name]
            adapter.require_available()
            return adapter  # type: ignore[return-value]

        for name in self._priority:
            adapter = self._adapters[name]
            if adapter.is_available():
                return adapter  # type: ignore[return-value]

        raise ValueError(
            "No forecast engine is available. Install one of: statsmodels, prophet."
        )

    def availability_report(self) -> List[EngineAvailability]:
        return [self._adapters[name].availability() for name in self._priority]


class FeatureExtractionRegistry:
    """Registry of feature-extraction adapters."""

    def __init__(self, adapters: Sequence[OptionalFeatureExtractionAdapter]) -> None:
        self._adapters: Dict[str, OptionalFeatureExtractionAdapter] = {
            a.engine_name: a for a in adapters
        }
        self._priority: List[str] = [a.engine_name for a in adapters]

    def resolve(self, engine_name: Optional[str] = None) -> FeatureExtractionAdapter:
        if engine_name is not None:
            if engine_name not in self._adapters:
                raise RuntimeError(
                    f"Unknown feature-extraction engine '{engine_name}'. "
                    f"Registered: {list(self._adapters.keys())}"
                )
            adapter = self._adapters[engine_name]
            adapter.require_available()
            return adapter  # type: ignore[return-value]

        for name in self._priority:
            adapter = self._adapters[name]
            if adapter.is_available():
                return adapter  # type: ignore[return-value]

        raise ValueError(
            "No feature-extraction engine is available. Install: tsfresh."
        )

    def availability_report(self) -> List[EngineAvailability]:
        return [self._adapters[name].availability() for name in self._priority]


def get_default_forecast_registry() -> ForecastEngineRegistry:
    """Module-level singleton: statsmodels > prophet."""
    global _forecast_singleton
    if _forecast_singleton is None:
        _forecast_singleton = ForecastEngineRegistry(
            [StatsmodelsAdapter(), ProphetAdapter()]
        )
    return _forecast_singleton


def get_default_feature_registry() -> FeatureExtractionRegistry:
    """Module-level singleton for feature extraction: tsfresh."""
    global _feature_singleton
    if _feature_singleton is None:
        _feature_singleton = FeatureExtractionRegistry([TsfreshAdapter()])
    return _feature_singleton
