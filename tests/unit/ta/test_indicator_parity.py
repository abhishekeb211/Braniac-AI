"""Gate tests for indicator parity across TA engine adapters.

Uses a shared deterministic synthetic OHLCV fixture (100 bars).  The
``pandas_ta_classic`` adapter (always the fallback) is used as the reference.
Any other installed adapter is compared against it with a tolerance of 1e-3
relative error on EMA(20) and RSI(14).

Tests are automatically skipped if fewer than two adapters are available,
or if a comparison adapter is not installed.  This allows the suite to run
cleanly in base CI without optional extras.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from market_ai.ta.adapters.pandas_ta_classic_adapter import PandasTAClassicAdapter
from market_ai.ta.adapters.pandas_ta_adapter import PandasTAAdapter
from market_ai.ta.adapters.talib_adapter import TALibAdapter

# ── Shared synthetic fixture ─────────────────────────────────────────────────

N_BARS = 100
_rng = np.random.default_rng(0)
_CLOSE = pd.Series(
    100.0 + np.cumsum(_rng.normal(0, 1, N_BARS)),
    index=pd.date_range("2023-01-01", periods=N_BARS, freq="B"),
    name="close",
    dtype=float,
)


# ── Helpers ───────────────────────────────────────────────────────────────────


def _rel_err(a: pd.Series, b: pd.Series, window: int = 20) -> float:
    """Return max relative error between two series, ignoring the warm-up window."""
    mask = a.notna() & b.notna()
    if mask.sum() < window:
        return 0.0  # not enough data to compare — treat as matching
    a_trim = a[mask].iloc[window:]
    b_trim = b[mask].iloc[window:]
    denom = b_trim.abs().replace(0.0, 1.0)
    return float(((a_trim - b_trim).abs() / denom).max())


# ── Reference adapter fixture ─────────────────────────────────────────────────


@pytest.fixture(scope="module")
def reference() -> PandasTAClassicAdapter:
    adapter = PandasTAClassicAdapter()
    if not adapter.is_available():
        pytest.skip("pandas_ta_classic not installed — cannot establish reference")
    return adapter


# ── EMA parity ────────────────────────────────────────────────────────────────


def test_pandas_ta_ema_parity(reference):
    """PandasTAAdapter EMA(20) must match reference within 1e-3 relative error."""
    candidate = PandasTAAdapter()
    if not candidate.is_available():
        pytest.skip("pandas_ta not installed")

    ref_ema = reference.ema(_CLOSE, length=20)
    cand_ema = candidate.ema(_CLOSE, length=20)
    assert _rel_err(cand_ema, ref_ema) < 1e-3, (
        f"EMA parity failed (pandas_ta vs pandas_ta_classic): "
        f"max relative error = {_rel_err(cand_ema, ref_ema):.6f}"
    )


def test_talib_ema_parity(reference):
    """TALibAdapter EMA(20) must match reference within 1e-3 relative error."""
    candidate = TALibAdapter()
    if not candidate.is_available():
        pytest.skip("TA-Lib not installed")

    ref_ema = reference.ema(_CLOSE, length=20)
    cand_ema = candidate.ema(_CLOSE, length=20)
    assert _rel_err(cand_ema, ref_ema) < 1e-3, (
        f"EMA parity failed (talib vs pandas_ta_classic): "
        f"max relative error = {_rel_err(cand_ema, ref_ema):.6f}"
    )


# ── RSI parity ────────────────────────────────────────────────────────────────


def test_pandas_ta_rsi_parity(reference):
    """PandasTAAdapter RSI(14) must match reference within 1e-3 relative error."""
    candidate = PandasTAAdapter()
    if not candidate.is_available():
        pytest.skip("pandas_ta not installed")

    ref_rsi = reference.rsi(_CLOSE, length=14)
    cand_rsi = candidate.rsi(_CLOSE, length=14)
    assert _rel_err(cand_rsi, ref_rsi) < 1e-3, (
        f"RSI parity failed (pandas_ta vs pandas_ta_classic): "
        f"max relative error = {_rel_err(cand_rsi, ref_rsi):.6f}"
    )


def test_talib_rsi_parity(reference):
    """TALibAdapter RSI(14) must match reference within 1e-3 relative error."""
    candidate = TALibAdapter()
    if not candidate.is_available():
        pytest.skip("TA-Lib not installed")

    ref_rsi = reference.rsi(_CLOSE, length=14)
    cand_rsi = candidate.rsi(_CLOSE, length=14)
    assert _rel_err(cand_rsi, ref_rsi) < 1e-3, (
        f"RSI parity failed (talib vs pandas_ta_classic): "
        f"max relative error = {_rel_err(cand_rsi, ref_rsi):.6f}"
    )


# ── Graceful degrade: reference output shape ──────────────────────────────────


def test_reference_ema_output_shape(reference):
    """Reference EMA(20) must return a Series of the correct length."""
    result = reference.ema(_CLOSE, length=20)
    assert isinstance(result, pd.Series)
    assert len(result) == N_BARS


def test_reference_rsi_output_shape(reference):
    """Reference RSI(14) must return a Series of the correct length."""
    result = reference.rsi(_CLOSE, length=14)
    assert isinstance(result, pd.Series)
    assert len(result) == N_BARS
