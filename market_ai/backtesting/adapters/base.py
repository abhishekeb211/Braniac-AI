"""Backtesting engine adapter base.

Defines the shared ``BacktestResult`` dataclass, the ``BacktestEngineAdapter``
runtime-checkable Protocol, and the ``OptionalBacktestEngineAdapter`` ABC that
all concrete engine wrappers must subclass.

Interface contract
------------------
Every adapter receives:

- ``ohlcv``    – ``pd.DataFrame`` with columns open, high, low, close, volume
                 and a ``DatetimeIndex``.
- ``entries``  – ``pd.Series[bool]`` aligned to ``ohlcv.index``; True on entry bar.
- ``exits``    – ``pd.Series[bool]`` aligned to ``ohlcv.index``; True on exit bar.
- ``init_cash``– initial capital in base currency (default 10 000).

And returns a ``BacktestResult`` with standardised performance fields.
All adapters are fail-closed: calling ``run()`` without the dependency installed
raises ``RuntimeError`` via ``require_available()``.
"""

from __future__ import annotations

import importlib.util
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Protocol, runtime_checkable

import pandas as pd


@dataclass(frozen=True)
class BacktestResult:
    """Standardised backtest outcome, engine-agnostic."""

    engine: str
    total_return: float          # fractional, e.g. 0.15 = +15 %
    max_drawdown: float          # fractional, e.g. -0.10 = -10 % (always <= 0)
    n_trades: int
    win_rate: float              # 0.0–1.0
    sharpe_ratio: Optional[float] = field(default=None)
    final_equity: Optional[float] = field(default=None)


@dataclass(frozen=True)
class EngineAvailability:
    """Availability report for a backtesting engine adapter."""

    name: str
    available: bool
    dependency: str
    reason: str


@runtime_checkable
class BacktestEngineAdapter(Protocol):
    """Structural protocol for backtesting engine adapters."""

    def is_available(self) -> bool: ...

    def availability(self) -> EngineAvailability: ...

    def require_available(self) -> None: ...

    def run(
        self,
        ohlcv: pd.DataFrame,
        entries: pd.Series,
        exits: pd.Series,
        init_cash: float = 10_000.0,
    ) -> BacktestResult: ...


class OptionalBacktestEngineAdapter(ABC):
    """Base class for optional-dependency backtesting engine adapters.

    Subclasses must declare ``engine_name`` and ``dependency_name``.
    """

    engine_name: str = ""
    dependency_name: str = ""

    # ── Availability ──────────────────────────────────────────────────────────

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
                f"Backtesting engine '{self.engine_name}' is not available: "
                f"'{self.dependency_name}' is not installed."
            )

    # ── Run interface (subclasses must implement) ─────────────────────────────

    @abstractmethod
    def run(
        self,
        ohlcv: pd.DataFrame,
        entries: pd.Series,
        exits: pd.Series,
        init_cash: float = 10_000.0,
    ) -> BacktestResult: ...
