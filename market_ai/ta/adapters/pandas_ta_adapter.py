"""TA engine adapter wrapping ``pandas_ta`` (community fork).

``pandas_ta`` differs from ``pandas_ta_classic`` in column naming conventions.
This adapter normalises the interface so callers see the same tuple contract
regardless of which library is installed.
"""

from __future__ import annotations

import pandas as pd

from market_ai.ta.adapters.base import OptionalTAEngineAdapter


class PandasTAAdapter(OptionalTAEngineAdapter):
    """Adapter for the ``pandas_ta`` indicator library."""

    engine_name = "pandas_ta"
    dependency_name = "pandas_ta"

    @property
    def _ta(self):  # type: ignore[return]
        import pandas_ta as ta  # type: ignore
        return ta

    # ── Indicators ────────────────────────────────────────────────────────────

    def ema(self, series: pd.Series, length: int) -> pd.Series:
        self.require_available()
        result = self._ta.ema(series, length=length)
        return result if isinstance(result, pd.Series) else result.squeeze()

    def sma(self, series: pd.Series, length: int) -> pd.Series:
        self.require_available()
        result = self._ta.sma(series, length=length)
        return result if isinstance(result, pd.Series) else result.squeeze()

    def rsi(self, series: pd.Series, length: int = 14) -> pd.Series:
        self.require_available()
        result = self._ta.rsi(series, length=length)
        return result if isinstance(result, pd.Series) else result.squeeze()

    def bbands(
        self, series: pd.Series, length: int = 20, std: float = 2.0
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        self.require_available()
        result = self._ta.bbands(series, length=length, std=std)
        # pandas_ta bbands columns: BBL, BBM, BBU, BBB, BBP
        lower = result.iloc[:, 0]
        mid = result.iloc[:, 1]
        upper = result.iloc[:, 2]
        return upper, mid, lower

    def atr(
        self,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        length: int = 14,
    ) -> pd.Series:
        self.require_available()
        result = self._ta.atr(high, low, close, length=length)
        return result if isinstance(result, pd.Series) else result.squeeze()

    def macd(
        self,
        series: pd.Series,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9,
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        self.require_available()
        result = self._ta.macd(series, fast=fast, slow=slow, signal=signal)
        # pandas_ta macd columns: MACD, MACDh, MACDs
        macd_line = result.iloc[:, 0]
        histogram = result.iloc[:, 1]
        signal_line = result.iloc[:, 2]
        return macd_line, histogram, signal_line
