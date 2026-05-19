import logging
import numpy as np
import pandas as pd
from typing import Optional

logger = logging.getLogger("trend_volume")

try:
    import pandas_ta_classic as ta
    _TA_AVAILABLE = True
except ImportError:
    _TA_AVAILABLE = False

def compute_adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14, symbol: Optional[str] = None) -> pd.DataFrame:
    """Calculates Average Directional Index (ADX) along with Positive/Negative Directional Indicators (+DI, -DI)."""
    sym = symbol or "UNKNOWN"
    if len(close) < period:
        logger.warning(f"Insufficient history for ADX calculation for {sym}.")
        return pd.DataFrame({
            "adx": np.nan,
            "plus_di": np.nan,
            "minus_di": np.nan
        }, index=close.index)

    if _TA_AVAILABLE:
        adx_df = ta.adx(high, low, close, length=period)
        if adx_df is not None and not adx_df.empty:
            df = pd.DataFrame({
                "adx": adx_df.iloc[:, 0],
                "plus_di": adx_df.iloc[:, 1],
                "minus_di": adx_df.iloc[:, 2]
            }, index=close.index)
        else:
            df = pd.DataFrame(index=close.index)
    else:
        tr = pd.concat([
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs()
        ], axis=1).max(axis=1)
        
        up_move = high.diff()
        down_move = -low.diff()
        
        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
        
        span = 2 * period - 1
        tr_smooth = pd.Series(tr).ewm(span=span, adjust=False).mean()
        plus_dm_smooth = pd.Series(plus_dm).ewm(span=span, adjust=False).mean()
        minus_dm_smooth = pd.Series(minus_dm).ewm(span=span, adjust=False).mean()
        
        plus_di = 100 * (plus_dm_smooth / (tr_smooth + 1e-9))
        minus_di = 100 * (minus_dm_smooth / (tr_smooth + 1e-9))
        
        dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di + 1e-9))
        adx = dx.ewm(span=span, adjust=False).mean()
        
        df = pd.DataFrame({
            "adx": adx,
            "plus_di": plus_di,
            "minus_di": minus_di
        }, index=close.index)

    avg_strength = df["adx"].dropna().iloc[-1] if not df["adx"].dropna().empty else 0.0
    logger.info(f"ADX indicators compiled. Average trend strength measured: {avg_strength:.2f}")
    return df

def compute_stochastic(high: pd.Series, low: pd.Series, close: pd.Series, k_period: int = 14, d_period: int = 3, symbol: Optional[str] = None) -> pd.DataFrame:
    """Calculates Stochastic oscillator (%K and %D)."""
    sym = symbol or "UNKNOWN"
    if len(close) < k_period:
        logger.warning(f"Insufficient history for Stochastic calculation for {sym}.")
        return pd.DataFrame({
            "stoch_k": np.nan,
            "stoch_d": np.nan
        }, index=close.index)

    if _TA_AVAILABLE:
        stoch = ta.stoch(high, low, close, k=k_period, d=d_period)
        if stoch is not None and not stoch.empty:
            df = pd.DataFrame({
                "stoch_k": stoch.iloc[:, 0],
                "stoch_d": stoch.iloc[:, 1]
            }, index=close.index)
        else:
            df = pd.DataFrame(index=close.index)
    else:
        lowest_low = low.rolling(window=k_period).min()
        highest_high = high.rolling(window=k_period).max()
        stoch_k = 100 * ((close - lowest_low) / (highest_high - lowest_low + 1e-9))
        stoch_d = stoch_k.rolling(window=d_period).mean()
        df = pd.DataFrame({
            "stoch_k": stoch_k,
            "stoch_d": stoch_d
        }, index=close.index)

    logger.info(f"Stochastic calculated successfully for asset {sym}.")
    return df

def compute_obv(close: pd.Series, volume: pd.Series, symbol: Optional[str] = None) -> pd.Series:
    """Calculates On-Balance Volume (OBV)."""
    sym = symbol or "UNKNOWN"
    direction = np.sign(close.diff().fillna(0.0))
    obv = (direction * volume).cumsum()
    obv.name = "obv"
    logger.info(f"On-Balance Volume computed successfully for {sym}.")
    return obv

def compute_zigzag(high: pd.Series, low: pd.Series, deviation_percent: float = 5.0, symbol: Optional[str] = None) -> pd.Series:
    """
    Recursion-safe iterative ZigZag trend-turning points calculator.
    Returns a series where:
       1 = Swing Peak (High turning point)
      -1 = Swing Valley (Low turning point)
       0 = Flat / No turning point
    """
    sym = symbol or "UNKNOWN"
    n = len(high)
    zigzag = pd.Series(0, index=high.index, name="zigzag")
    
    if n < 3:
        return zigzag
        
    try:
        dev_fraction = deviation_percent / 100.0
        
        last_pivot_val = high.iloc[0]
        last_pivot_idx = 0
        is_searching_peak = True
        
        for i in range(1, n):
            h, l = high.iloc[i], low.iloc[i]
            
            if is_searching_peak:
                if h > last_pivot_val:
                    last_pivot_val = h
                    last_pivot_idx = i
                elif l <= last_pivot_val * (1.0 - dev_fraction):
                    zigzag.iloc[last_pivot_idx] = 1
                    is_searching_peak = False
                    last_pivot_val = l
                    last_pivot_idx = i
            else:
                if l < last_pivot_val:
                    last_pivot_val = l
                    last_pivot_idx = i
                elif h >= last_pivot_val * (1.0 + dev_fraction):
                    zigzag.iloc[last_pivot_idx] = -1
                    is_searching_peak = True
                    last_pivot_val = h
                    last_pivot_idx = i
                    
        zigzag.iloc[-1] = 1 if is_searching_peak else -1
        
    except Exception as exc:
        logger.error(f"ZigZag computation failed. Maximum recursion limits hit on peak-finding routine: {exc}")
        raise
        
    logger.info(f"ZigZag turning points calculated successfully for {sym}.")
    return zigzag
