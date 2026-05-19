"""
Technical indicators builder using pandas-ta-classic.

Computes indicators on an OHLCV DataFrame and returns an extended DataFrame
with all indicator columns appended.

Asset-specific extras:
  - equity_india: NIFTY 50 relative return column (injected by caller if available)
  - crypto:       BTC dominance, volume z-score, 24h high/low ratio columns
                  (BTC dominance injected by caller from CoinGecko)
"""

from __future__ import annotations

import logging
from typing import Optional

import numpy as np
import pandas as pd

from market_ai.features.patterns import compute_all_patterns

logger = logging.getLogger(__name__)

try:
    import pandas_ta_classic as ta   # type: ignore
    _TA_AVAILABLE = True
except ImportError:
    logger.warning("pandas-ta-classic not installed — technical indicators disabled.")
    _TA_AVAILABLE = False


def compute_indicators(
    df: pd.DataFrame,
    asset_type: str = "equity_us",
    nifty_returns: Optional[pd.Series] = None,
    btc_dominance: Optional[pd.Series] = None,
) -> pd.DataFrame:
    """
    Compute technical indicators on an OHLCV DataFrame.

    Parameters
    ----------
    df : pd.DataFrame
        Must have columns: open, high, low, close, volume
        Index: DatetimeIndex
    asset_type : str
        Determines which extra indicators are computed.
    nifty_returns : pd.Series, optional
        Daily returns for NIFTY 50, aligned to df.index. Used for India equities.
    btc_dominance : pd.Series, optional
        BTC dominance percentage aligned to df.index. Used for crypto.

    Returns
    -------
    pd.DataFrame
        Original OHLCV + all computed indicator columns.
        Rows with insufficient lookback are NaN (do not forward-fill).
    """
    if df.empty:
        return df

    result = df.copy()

    # Ensure correct dtypes
    for col in ["open", "high", "low", "close", "volume"]:
        if col in result.columns:
            result[col] = pd.to_numeric(result[col], errors="coerce")

    if not _TA_AVAILABLE:
        return result

    # ── Trend indicators ──────────────────────────────────────────────────────
    result["sma_10"]  = ta.sma(result["close"], length=10)
    result["sma_20"]  = ta.sma(result["close"], length=20)
    result["sma_50"]  = ta.sma(result["close"], length=50)
    result["sma_200"] = ta.sma(result["close"], length=200)
    
    result["ema_5"]   = ta.ema(result["close"], length=5)
    result["ema_10"]  = ta.ema(result["close"], length=10)
    result["ema_12"]  = ta.ema(result["close"], length=12)
    result["ema_20"]  = ta.ema(result["close"], length=20)
    result["ema_26"]  = ta.ema(result["close"], length=26)
    result["ema_50"]  = ta.ema(result["close"], length=50)
    result["ema_200"] = ta.ema(result["close"], length=200)

    # MACD
    macd = ta.macd(result["close"], fast=12, slow=26, signal=9)
    if macd is not None and not macd.empty:
        result["macd"]        = macd.iloc[:, 0]
        result["macd_signal"] = macd.iloc[:, 1]
        result["macd_hist"]   = macd.iloc[:, 2]

    # ── Momentum indicators ───────────────────────────────────────────────────
    result["rsi_14"] = ta.rsi(result["close"], length=14)

    stoch = ta.stoch(result["high"], result["low"], result["close"])
    if stoch is not None and not stoch.empty:
        result["stoch_k"] = stoch.iloc[:, 0]
        result["stoch_d"] = stoch.iloc[:, 1]
        
    aroon = ta.aroon(result["high"], result["low"], length=14)
    if aroon is not None and not aroon.empty:
        result["aroon_down"] = aroon.iloc[:, 0]
        result["aroon_up"]   = aroon.iloc[:, 1]
        result["aroon_osc"]  = aroon.iloc[:, 2]
        
    result["cci_14"] = ta.cci(result["high"], result["low"], result["close"], length=14)

    # ── Volatility indicators ─────────────────────────────────────────────────
    bb = ta.bbands(result["close"], length=20, std=2)
    if bb is not None and not bb.empty:
        result["bb_upper"]  = bb.iloc[:, 0]
        result["bb_mid"]    = bb.iloc[:, 1]
        result["bb_lower"]  = bb.iloc[:, 2]
        result["bb_width"]  = (result["bb_upper"] - result["bb_lower"]) / result["bb_mid"]

    result["atr_14"] = ta.atr(result["high"], result["low"], result["close"], length=14)

    # ADX
    adx = ta.adx(result["high"], result["low"], result["close"], length=14)
    if adx is not None and not adx.empty:
        result["adx_14"] = adx.iloc[:, 0]

    # ── Volume indicators ─────────────────────────────────────────────────────
    result["obv"] = ta.obv(result["close"], result["volume"])
    result["ad"] = ta.ad(result["high"], result["low"], result["close"], result["volume"])

    # VWAP (requires intraday for proper calculation; daily approximation)
    result["vwap"] = (
        (result["close"] * result["volume"]).cumsum()
        / result["volume"].cumsum()
    )

    # Volume z-score (rolling 20 periods)
    vol_mean = result["volume"].rolling(20).mean()
    vol_std = result["volume"].rolling(20).std()
    result["volume_zscore"] = (result["volume"] - vol_mean) / (vol_std + 1e-9)

    # ── Return features ───────────────────────────────────────────────────────
    result["return_1d"]  = result["close"].pct_change(1)
    result["return_5d"]  = result["close"].pct_change(5)
    result["return_20d"] = result["close"].pct_change(20)
    result["log_return"] = np.log(result["close"] / result["close"].shift(1))

    # Price relative to SMAs
    result["close_vs_sma20"]  = result["close"] / result["sma_20"] - 1
    result["close_vs_sma50"]  = result["close"] / result["sma_50"] - 1
    result["close_vs_sma200"] = result["close"] / result["sma_200"] - 1

    # ── Ichimoku (longer-term context) ────────────────────────────────────────
    ichi = ta.ichimoku(result["high"], result["low"], result["close"])
    if ichi is not None and len(ichi) >= 2 and ichi[0] is not None and not ichi[0].empty:
        result["ichimoku_tenkan"]  = ichi[0].iloc[:, 0]
        result["ichimoku_kijun"]   = ichi[0].iloc[:, 1]
        result["ichimoku_senkou_a"] = ichi[0].iloc[:, 2] if ichi[0].shape[1] > 2 else np.nan
        result["ichimoku_senkou_b"] = ichi[0].iloc[:, 3] if ichi[0].shape[1] > 3 else np.nan

    # ── Asset-specific extras ─────────────────────────────────────────────────
    if asset_type in ("equity_india", "index_india") and nifty_returns is not None:
        result["nifty_return_1d"] = nifty_returns.reindex(result.index)
        result["stock_vs_nifty"]  = result["return_1d"] - result["nifty_return_1d"]

    if asset_type == "crypto":
        # 24h high/low ratio
        result["high_low_ratio"] = result["high"] / (result["low"] + 1e-9)

        # BTC dominance context
        if btc_dominance is not None:
            result["btc_dominance"] = btc_dominance.reindex(result.index)

        # Weekend indicator (crypto has different weekend behavior)
        result["is_weekend"] = result.index.dayofweek.isin([5, 6]).astype(int)

    # ── Pattern Recognition ───────────────────────────────────────────────────
    patterns_df = compute_all_patterns(result)
    if not patterns_df.empty:
        result = pd.concat([result, patterns_df], axis=1)

    return result
