"""TA engine adapter wrapping ``pandas_ta_classic`` (current project default).

``pandas_ta_classic`` is the primary indicator engine used throughout
``market_ai.features``.  This adapter is always the fallback when more capable
engines (TA-Lib) are unavailable.
"""

from __future__ import annotations

import pandas as pd

from market_ai.ta.adapters.base import OptionalTAEngineAdapter


class PandasTAClassicAdapter(OptionalTAEngineAdapter):
    """Adapter for the ``pandas_ta_classic`` indicator library."""

    engine_name = "pandas_ta_classic"
    dependency_name = "pandas_ta_classic"

    # ── Internal helper ───────────────────────────────────────────────────────

    @property
    def _ta(self):  # type: ignore[return]
        import pandas_ta_classic as ta  # type: ignore
        return ta

    # ── Indicators ────────────────────────────────────────────────────────────

    def ema(self, series: pd.Series, length: int) -> pd.Series:
        self.require_available()
        return self._ta.ema(series, length=length)

    def sma(self, series: pd.Series, length: int) -> pd.Series:
        self.require_available()
        return self._ta.sma(series, length=length)

    def rsi(self, series: pd.Series, length: int = 14) -> pd.Series:
        self.require_available()
        return self._ta.rsi(series, length=length)

    def bbands(
        self, series: pd.Series, length: int = 20, std: float = 2.0
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        self.require_available()
        result = self._ta.bbands(series, length=length, std=std)
        upper = result.iloc[:, 2]
        mid = result.iloc[:, 1]
        lower = result.iloc[:, 0]
        return upper, mid, lower

    def atr(
        self,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        length: int = 14,
    ) -> pd.Series:
        self.require_available()
        return self._ta.atr(high, low, close, length=length)

    def macd(
        self,
        series: pd.Series,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9,
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        self.require_available()
        result = self._ta.macd(series, fast=fast, slow=slow, signal=signal)
        macd_line = result.iloc[:, 0]
        histogram = result.iloc[:, 1]
        signal_line = result.iloc[:, 2]
        return macd_line, histogram, signal_line
