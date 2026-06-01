"""TA engine adapter package exports."""

from market_ai.ta.adapters.base import (
    EngineAvailability,
    OptionalTAEngineAdapter,
    TAEngineAdapter,
)
from market_ai.ta.adapters.pandas_ta_classic_adapter import PandasTAClassicAdapter
from market_ai.ta.adapters.pandas_ta_adapter import PandasTAAdapter
from market_ai.ta.adapters.talib_adapter import TALibAdapter

__all__ = [
    "EngineAvailability",
    "OptionalTAEngineAdapter",
    "TAEngineAdapter",
    "PandasTAClassicAdapter",
    "PandasTAAdapter",
    "TALibAdapter",
]
