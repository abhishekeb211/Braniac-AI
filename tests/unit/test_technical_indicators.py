"""
Unit tests — technical indicator computation.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta

pandas_ta_available = True
try:
    import pandas_ta_classic  # noqa: F401
except ImportError:
    pandas_ta_available = False

pytestmark = pytest.mark.skipif(
    not pandas_ta_available,
    reason="pandas-ta not installed",
)

from market_ai.features.technical import compute_indicators


def _make_ohlcv(n: int = 300) -> pd.DataFrame:
    """Generate synthetic daily OHLCV data."""
    np.random.seed(42)
    dates = pd.date_range(
        start=datetime(2023, 1, 1, tzinfo=timezone.utc),
        periods=n,
        freq="D",
    )
    close = 100 + np.cumsum(np.random.randn(n) * 0.5)
    open_ = close * (1 + np.random.randn(n) * 0.002)
    high  = np.maximum(open_, close) * (1 + np.abs(np.random.randn(n) * 0.003))
    low   = np.minimum(open_, close) * (1 - np.abs(np.random.randn(n) * 0.003))
    volume = np.abs(np.random.randn(n) * 1_000_000 + 5_000_000)

    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=dates,
    )
    return df


class TestComputeIndicators:
    def test_returns_dataframe(self):
        df = _make_ohlcv()
        result = compute_indicators(df, asset_type="equity_us")
        assert isinstance(result, pd.DataFrame)

    def test_has_expected_columns(self):
        df = _make_ohlcv()
        result = compute_indicators(df, asset_type="equity_us")
        expected = ["sma_20", "ema_12", "rsi_14", "macd", "return_1d", "atr_14"]
        for col in expected:
            assert col in result.columns, f"Missing column: {col}"

    def test_rsi_in_range(self):
        df = _make_ohlcv()
        result = compute_indicators(df, asset_type="equity_us")
        rsi = result["rsi_14"].dropna()
        assert (rsi >= 0).all() and (rsi <= 100).all()

    def test_sma_200_requires_200_rows(self):
        df = _make_ohlcv(300)
        result = compute_indicators(df, asset_type="equity_us")
        sma200 = result["sma_200"].dropna()
        # Should have at least 100 non-NaN values (300 - 200 = 100)
        assert len(sma200) >= 100

    def test_return_1d_correct(self):
        df = _make_ohlcv()
        result = compute_indicators(df, asset_type="equity_us")
        # Manual computation
        expected_ret = df["close"].pct_change()
        pd.testing.assert_series_equal(
            result["return_1d"].dropna(),
            expected_ret.dropna(),
            check_names=False,
            atol=1e-6,
        )

    def test_crypto_extra_columns_present(self):
        df = _make_ohlcv()
        result = compute_indicators(df, asset_type="crypto", btc_dominance=pd.Series(0.55, index=df.index))
        assert "btc_dominance" in result.columns
        assert "is_weekend" in result.columns

    def test_india_extra_columns_present(self):
        df = _make_ohlcv()
        nifty = df["close"].pct_change()
        result = compute_indicators(df, asset_type="equity_india", nifty_returns=nifty)
        assert "nifty_return_1d" in result.columns
        assert "stock_vs_nifty" in result.columns

    def test_no_future_lookahead_in_sma(self):
        """SMA should only use past data — verify by checking first non-NaN row."""
        df = _make_ohlcv()
        result = compute_indicators(df, asset_type="equity_us")
        first_valid_idx = result["sma_20"].first_valid_index()
        assert first_valid_idx is not None
        # The first valid SMA-20 row should be at index 19 (0-based)
        valid_pos = result.index.get_loc(first_valid_idx)
        assert valid_pos >= 19
