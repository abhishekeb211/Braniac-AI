"""market_ai.forecasting.adapters — optional forecasting / feature-extraction adapters."""

from market_ai.forecasting.adapters.base import (
    EngineAvailability,
    FeatureExtractionAdapter,
    ForecastEngineAdapter,
    ForecastResult,
    OptionalFeatureExtractionAdapter,
    OptionalForecastEngineAdapter,
)
from market_ai.forecasting.adapters.prophet_adapter import ProphetAdapter
from market_ai.forecasting.adapters.registry import (
    FeatureExtractionRegistry,
    ForecastEngineRegistry,
    get_default_feature_registry,
    get_default_forecast_registry,
)
from market_ai.forecasting.adapters.statsmodels_adapter import StatsmodelsAdapter
from market_ai.forecasting.adapters.tsfresh_adapter import TsfreshAdapter

__all__ = [
    "ForecastResult",
    "EngineAvailability",
    "ForecastEngineAdapter",
    "OptionalForecastEngineAdapter",
    "FeatureExtractionAdapter",
    "OptionalFeatureExtractionAdapter",
    "StatsmodelsAdapter",
    "ProphetAdapter",
    "TsfreshAdapter",
    "ForecastEngineRegistry",
    "FeatureExtractionRegistry",
    "get_default_forecast_registry",
    "get_default_feature_registry",
]
