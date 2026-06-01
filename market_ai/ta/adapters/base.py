"""Base protocol and abstract adapter for TA engine plug-ins.

Every concrete adapter must:
- Report its availability via ``is_available()`` / ``availability()``.
- Accept an OHLCV ``pd.DataFrame`` and delegate a short list of standardised
  indicator calls (EMA, SMA, RSI, BBANDS, ATR, MACD).
- Raise ``RuntimeError`` via ``require_available()`` when the optional
  dependency is absent, making the adapter fail-closed by default.
"""

from __future__ import annotations

import importlib.util
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Protocol, Sequence, runtime_checkable

import pandas as pd


@dataclass(frozen=True)
class EngineAvailability:
    """Availability report for a TA engine adapter."""

    name: str
    available: bool
    dependency: str
    reason: str


@runtime_checkable
class TAEngineAdapter(Protocol):
    """Structural protocol for TA engine adapters."""

    def is_available(self) -> bool: ...

    def availability(self) -> EngineAvailability: ...

    def require_available(self) -> None: ...

    def ema(self, series: pd.Series, length: int) -> pd.Series: ...

    def sma(self, series: pd.Series, length: int) -> pd.Series: ...

    def rsi(self, series: pd.Series, length: int = 14) -> pd.Series: ...

    def bbands(
        self, series: pd.Series, length: int = 20, std: float = 2.0
    ) -> tuple[pd.Series, pd.Series, pd.Series]: ...

    def atr(
        self,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        length: int = 14,
    ) -> pd.Series: ...

    def macd(
        self,
        series: pd.Series,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9,
    ) -> tuple[pd.Series, pd.Series, pd.Series]: ...


class OptionalTAEngineAdapter(ABC):
    """Base class for optional-dependency TA engine adapters.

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
                f"TA engine '{self.engine_name}' is not available: "
                f"'{self.dependency_name}' is not installed."
            )

    # ── Indicator interface (subclasses must implement) ───────────────────────

    @abstractmethod
    def ema(self, series: pd.Series, length: int) -> pd.Series: ...

    @abstractmethod
    def sma(self, series: pd.Series, length: int) -> pd.Series: ...

    @abstractmethod
    def rsi(self, series: pd.Series, length: int = 14) -> pd.Series: ...

    @abstractmethod
    def bbands(
        self, series: pd.Series, length: int = 20, std: float = 2.0
    ) -> tuple[pd.Series, pd.Series, pd.Series]: ...

    @abstractmethod
    def atr(
        self,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        length: int = 14,
    ) -> pd.Series: ...

    @abstractmethod
    def macd(
        self,
        series: pd.Series,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9,
    ) -> tuple[pd.Series, pd.Series, pd.Series]: ...
