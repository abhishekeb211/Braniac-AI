"""TA engine plugin registry — optional adapters for indicator libraries."""

from market_ai.ta.adapters.base import (
    EngineAvailability,
    OptionalTAEngineAdapter,
    TAEngineAdapter,
)
from market_ai.ta.adapters.pandas_ta_classic_adapter import PandasTAClassicAdapter
from market_ai.ta.adapters.pandas_ta_adapter import PandasTAAdapter
from market_ai.ta.adapters.talib_adapter import TALibAdapter
from market_ai.ta.registry import TAEngineRegistry, get_default_registry

__all__ = [
    "EngineAvailability",
    "OptionalTAEngineAdapter",
    "TAEngineAdapter",
    "PandasTAClassicAdapter",
    "PandasTAAdapter",
    "TALibAdapter",
    "TAEngineRegistry",
    "get_default_registry",
]
