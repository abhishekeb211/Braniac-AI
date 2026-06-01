"""market_ai.backtesting.adapters — optional backtesting engine adapter layer.

Exports the public surface for Phase 49 Slice 2.
"""

from market_ai.backtesting.adapters.base import (
    BacktestEngineAdapter,
    BacktestResult,
    EngineAvailability,
    OptionalBacktestEngineAdapter,
)
from market_ai.backtesting.adapters.backtesting_py_adapter import BacktestingPyAdapter
from market_ai.backtesting.adapters.backtrader_adapter import BacktraderAdapter
from market_ai.backtesting.adapters.bt_adapter import BtAdapter
from market_ai.backtesting.adapters.registry import (
    BacktestEngineRegistry,
    get_default_registry,
)
from market_ai.backtesting.adapters.vectorbt_adapter import VectorbtAdapter

__all__ = [
    "BacktestResult",
    "EngineAvailability",
    "BacktestEngineAdapter",
    "OptionalBacktestEngineAdapter",
    "VectorbtAdapter",
    "BacktraderAdapter",
    "BacktestingPyAdapter",
    "BtAdapter",
    "BacktestEngineRegistry",
    "get_default_registry",
]
