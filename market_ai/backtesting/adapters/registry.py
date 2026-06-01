"""Backtesting engine registry.

Maintains a priority-ordered list of ``OptionalBacktestEngineAdapter``
instances and resolves to the best available one at runtime.

Default priority (highest first):
    1. vectorbt   – vectorized, fastest for signal-replay research
    2. backtrader – event-driven, industry-standard
    3. backtesting_py – lightweight, good for quick strategy checks
    4. bt         – portfolio-level multi-asset

Usage
-----
>>> from market_ai.backtesting.adapters.registry import get_default_registry
>>> registry = get_default_registry()
>>> engine = registry.resolve()          # highest-priority available engine
>>> engine = registry.resolve("vectorbt")  # explicit engine name
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from market_ai.backtesting.adapters.base import (
    BacktestEngineAdapter,
    EngineAvailability,
    OptionalBacktestEngineAdapter,
)
from market_ai.backtesting.adapters.backtesting_py_adapter import BacktestingPyAdapter
from market_ai.backtesting.adapters.backtrader_adapter import BacktraderAdapter
from market_ai.backtesting.adapters.bt_adapter import BtAdapter
from market_ai.backtesting.adapters.vectorbt_adapter import VectorbtAdapter

_registry_singleton: Optional["BacktestEngineRegistry"] = None


class BacktestEngineRegistry:
    """Priority-ordered registry of backtesting engine adapters."""

    def __init__(self, adapters: Sequence[OptionalBacktestEngineAdapter]) -> None:
        self._adapters: Dict[str, OptionalBacktestEngineAdapter] = {
            a.engine_name: a for a in adapters
        }
        self._priority: List[str] = [a.engine_name for a in adapters]

    # ── Resolution ────────────────────────────────────────────────────────────

    def resolve(self, engine_name: Optional[str] = None) -> BacktestEngineAdapter:
        """Return the adapter to use.

        Parameters
        ----------
        engine_name:
            If given, return that specific adapter (raise if unknown or
            unavailable).  If ``None``, return the highest-priority available
            adapter (raise ``ValueError`` if none is available).
        """
        if engine_name is not None:
            if engine_name not in self._adapters:
                raise RuntimeError(
                    f"Unknown backtesting engine '{engine_name}'. "
                    f"Registered engines: {list(self._adapters.keys())}"
                )
            adapter = self._adapters[engine_name]
            adapter.require_available()
            return adapter  # type: ignore[return-value]

        for name in self._priority:
            adapter = self._adapters[name]
            if adapter.is_available():
                return adapter  # type: ignore[return-value]

        raise ValueError(
            "No backtesting engine is available. "
            "Install one of: vectorbt, backtrader, backtesting, bt."
        )

    # ── Reporting ─────────────────────────────────────────────────────────────

    def availability_report(self) -> List[EngineAvailability]:
        """Return availability status for all registered adapters."""
        return [self._adapters[name].availability() for name in self._priority]


def get_default_registry() -> BacktestEngineRegistry:
    """Return the module-level singleton ``BacktestEngineRegistry``.

    Priority order: vectorbt > backtrader > backtesting_py > bt.
    Lazily initialised on first call.
    """
    global _registry_singleton
    if _registry_singleton is None:
        _registry_singleton = BacktestEngineRegistry(
            [
                VectorbtAdapter(),
                BacktraderAdapter(),
                BacktestingPyAdapter(),
                BtAdapter(),
            ]
        )
    return _registry_singleton
