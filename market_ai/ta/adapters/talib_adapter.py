"""TA engine adapter wrapping ``TA-Lib`` (optional C extension).

TA-Lib is an optional high-performance indicator library.  The adapter
is fail-closed: all calls raise ``RuntimeError`` when the library is not
installed, preserving the default ``pandas_ta_classic`` pipeline.

Import detection uses the ``talib`` Python package name, which is the
common distribution name for both ``TA-Lib`` and ``talib-binary``.
"""

from __future__ import annotations

import pandas as pd
import numpy as np

from market_ai.ta.adapters.base import OptionalTAEngineAdapter


class TALibAdapter(OptionalTAEngineAdapter):
    """Adapter for the ``TA-Lib`` C extension library."""

    engine_name = "talib"
    dependency_name = "talib"

    @property
    def _talib(self):  # type: ignore[return]
        import talib  # type: ignore
        return talib

    def _to_np(self, series: pd.Series) -> np.ndarray:
        return series.to_numpy(dtype=float)

    # ── Indicators ────────────────────────────────────────────────────────────

    def ema(self, series: pd.Series, length: int) -> pd.Series:
        self.require_available()
        out = self._talib.EMA(self._to_np(series), timeperiod=length)
        return pd.Series(out, index=series.index)

    def sma(self, series: pd.Series, length: int) -> pd.Series:
        self.require_available()
        out = self._talib.SMA(self._to_np(series), timeperiod=length)
        return pd.Series(out, index=series.index)

    def rsi(self, series: pd.Series, length: int = 14) -> pd.Series:
        self.require_available()
        out = self._talib.RSI(self._to_np(series), timeperiod=length)
        return pd.Series(out, index=series.index)

    def bbands(
        self, series: pd.Series, length: int = 20, std: float = 2.0
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        self.require_available()
        arr = self._to_np(series)
        upper_arr, mid_arr, lower_arr = self._talib.BBANDS(
            arr, timeperiod=length, nbdevup=std, nbdevdn=std
        )
        idx = series.index
        return (
            pd.Series(upper_arr, index=idx),
            pd.Series(mid_arr, index=idx),
            pd.Series(lower_arr, index=idx),
        )

    def atr(
        self,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        length: int = 14,
    ) -> pd.Series:
        self.require_available()
        out = self._talib.ATR(
            self._to_np(high), self._to_np(low), self._to_np(close), timeperiod=length
        )
        return pd.Series(out, index=close.index)

    def macd(
        self,
        series: pd.Series,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9,
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        self.require_available()
        arr = self._to_np(series)
        macd_arr, signal_arr, hist_arr = self._talib.MACD(
            arr, fastperiod=fast, slowperiod=slow, signalperiod=signal
        )
        idx = series.index
        return (
            pd.Series(macd_arr, index=idx),
            pd.Series(hist_arr, index=idx),
            pd.Series(signal_arr, index=idx),
        )
