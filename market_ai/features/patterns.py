"""
Technical Pattern Recognition Engine.

Vectorized detection of:
1. Candlestick Patterns
2. Structural/Chart Patterns
3. Volume Anomalies
"""

from __future__ import annotations

import logging
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ── Candlestick Patterns ──────────────────────────────────────────────────────

def detect_candlesticks(df: pd.DataFrame) -> pd.DataFrame:
    """
    Detect top standard candlestick patterns.
    Returns +1 for Bullish, -1 for Bearish, 0 for None.
    """
    if df.empty or len(df) < 5:
        return pd.DataFrame()

    out = pd.DataFrame(index=df.index)
    
    # Body calculations
    open_p, high_p, low_p, close_p = df['open'], df['high'], df['low'], df['close']
    body = close_p - open_p
    body_abs = body.abs()
    range_hl = high_p - low_p
    upper_wick = high_p - np.maximum(open_p, close_p)
    lower_wick = np.minimum(open_p, close_p) - low_p
    
    avg_body = body_abs.rolling(10).mean()
    
    # 1. Doji
    # Body is very small compared to the HL range
    is_doji = body_abs <= (range_hl * 0.1)
    out['cdl_doji'] = is_doji.astype(int)
    
    # 2. Bullish Engulfing
    # Prev bar is bearish, current bar is bullish and engulfs prev body
    prev_body = body.shift(1)
    is_bullish_engulfing = (
        (prev_body < 0) & 
        (body > 0) & 
        (open_p <= close_p.shift(1)) & 
        (close_p >= open_p.shift(1)) &
        (body_abs > prev_body.abs())
    )
    out['cdl_bull_engulfing'] = is_bullish_engulfing.astype(int)
    
    # 3. Bearish Engulfing
    is_bearish_engulfing = (
        (prev_body > 0) & 
        (body < 0) & 
        (open_p >= close_p.shift(1)) & 
        (close_p <= open_p.shift(1)) &
        (body_abs > prev_body.abs())
    )
    out['cdl_bear_engulfing'] = -1 * is_bearish_engulfing.astype(int)
    
    # 4. Hammer
    # Long lower wick, small body, small upper wick, typically after downtrend
    is_hammer = (
        (lower_wick > (body_abs * 2)) & 
        (upper_wick < (body_abs * 0.2)) & 
        (body_abs > 0)
    )
    out['cdl_hammer'] = is_hammer.astype(int)
    
    # 5. Shooting Star
    # Long upper wick, small body, small lower wick, typically after uptrend
    is_shooting_star = (
        (upper_wick > (body_abs * 2)) & 
        (lower_wick < (body_abs * 0.2)) & 
        (body_abs > 0)
    )
    out['cdl_shooting_star'] = -1 * is_shooting_star.astype(int)
    
    # 6. Inside Bar
    # High is lower than prev high, Low is higher than prev low
    prev_high = high_p.shift(1)
    prev_low = low_p.shift(1)
    is_inside_bar = (high_p < prev_high) & (low_p > prev_low)
    out['cdl_inside_bar'] = is_inside_bar.astype(int)
    
    # 7. Outside Bar
    # High is higher than prev high, Low is lower than prev low
    is_outside_bar = (high_p > prev_high) & (low_p < prev_low)
    out['cdl_outside_bar'] = is_outside_bar.astype(int)
    
    # 8. Marubozu
    # Body is almost the entire range (no/very small wicks)
    is_marubozu = body_abs >= (range_hl * 0.95)
    out['cdl_marubozu_bull'] = (is_marubozu & (body > 0)).astype(int)
    out['cdl_marubozu_bear'] = -1 * (is_marubozu & (body < 0)).astype(int)
    
    # 9. Spinning Top
    # Small body, relatively equal and prominent upper and lower wicks
    is_spinning_top = (
        (body_abs < (range_hl * 0.3)) &
        (upper_wick > body_abs) &
        (lower_wick > body_abs)
    )
    out['cdl_spinning_top'] = is_spinning_top.astype(int)
    
    return out


# ── Structural / Classical Chart Patterns ────────────────────────────────────

def detect_structural_patterns(df: pd.DataFrame, window: int = 20) -> pd.DataFrame:
    """
    Detect local structural patterns like Double Tops and Bottoms.
    Requires a lookback window to find local extrema.
    """
    if df.empty or len(df) < window * 2:
        return pd.DataFrame()

    out = pd.DataFrame(index=df.index)
    high_p, low_p = df['high'], df['low']
    
    # Find local maximums and minimums (rolling peaks)
    local_max = high_p.rolling(window=window, center=True).max() == high_p
    local_min = low_p.rolling(window=window, center=True).min() == low_p
    
    # Double Top: Two prominent peaks roughly at the same level
    # We approximate this by checking if the current high is close to the max of the last N days
    # and if there was a dip in between.
    roll_max = high_p.rolling(window=40).max()
    is_near_recent_high = (high_p >= roll_max * 0.99) & (high_p <= roll_max * 1.01)
    
    # Simplified Double Top flag: price hits recent 40-day high, but immediately reverses (close < open)
    is_double_top = is_near_recent_high & (df['close'] < df['open'])
    out['pat_double_top'] = -1 * is_double_top.astype(int)
    
    # Simplified Double Bottom: price hits recent 40-day low, but reverses up (close > open)
    roll_min = low_p.rolling(window=40).min()
    is_near_recent_low = (low_p >= roll_min * 0.99) & (low_p <= roll_min * 1.01)
    is_double_bottom = is_near_recent_low & (df['close'] > df['open'])
    out['pat_double_bottom'] = is_double_bottom.astype(int)
    
    # Trend for flags and triangles
    sma_20 = df['close'].rolling(20).mean()
    sma_50 = df['close'].rolling(50).mean()
    is_uptrend = sma_20 > sma_50
    is_downtrend = sma_20 < sma_50
    
    # Triangles (Simplified approximation over 20 days)
    # Ascending: highs are flat, lows are rising
    highs_std = high_p.rolling(20).std()
    lows_std = low_p.rolling(20).std()
    highs_slope = high_p.diff(20)
    lows_slope = low_p.diff(20)
    
    # Ascending Triangle: Flat highs, rising lows
    is_asc_triangle = (highs_std < high_p.rolling(20).mean() * 0.02) & (lows_slope > 0)
    out['pat_asc_triangle'] = is_asc_triangle.astype(int)
    
    # Descending Triangle: Falling highs, flat lows
    is_desc_triangle = (lows_std < low_p.rolling(20).mean() * 0.02) & (highs_slope < 0)
    out['pat_desc_triangle'] = -1 * is_desc_triangle.astype(int)
    
    # Symmetrical Triangle: Falling highs, rising lows
    is_sym_triangle = (highs_slope < 0) & (lows_slope > 0)
    out['pat_sym_triangle'] = is_sym_triangle.astype(int)
    
    # Flags (Simplified approximation: consolidation against the main trend)
    # Bull Flag: Uptrend, but recent 5-10 days are slightly down
    recent_5d_slope = df['close'].diff(5)
    is_bull_flag = is_uptrend & (recent_5d_slope < 0) & (df['close'] > sma_50)
    out['pat_bull_flag'] = is_bull_flag.astype(int)
    
    # Bear Flag: Downtrend, but recent 5-10 days are slightly up
    is_bear_flag = is_downtrend & (recent_5d_slope > 0) & (df['close'] < sma_50)
    out['pat_bear_flag'] = -1 * is_bear_flag.astype(int)
    
    return out


# ── Volume Anomalies ──────────────────────────────────────────────────────────

def detect_volume_patterns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Detect Volume Climax and Exhaustion.
    """
    if df.empty or len(df) < 20:
        return pd.DataFrame()

    out = pd.DataFrame(index=df.index)
    vol = df['volume']
    
    vol_sma = vol.rolling(20).mean()
    vol_std = vol.rolling(20).std()
    
    # Volume Spikes (3+ sigma)
    vol_z = (vol - vol_sma) / (vol_std + 1e-9)
    
    out['vol_climax_up'] = ((vol_z > 3) & (df['close'] > df['open'])).astype(int)
    out['vol_climax_down'] = -1 * ((vol_z > 3) & (df['close'] < df['open'])).astype(int)
    
    # Volume Exhaustion (very low volume after a big move)
    out['vol_exhaustion'] = (vol_z < -1.5).astype(int)
    
    return out

def compute_all_patterns(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate all pattern detectors into a single feature frame."""
    cdl = detect_candlesticks(df)
    struct = detect_structural_patterns(df)
    vol = detect_volume_patterns(df)
    
    # Combine
    combined = pd.concat([cdl, struct, vol], axis=1)
    
    # Forward fill is NOT used for patterns because they are point-in-time events.
    # We fillna(0) instead so that ML models interpret NaN as 'no pattern'.
    combined = combined.fillna(0)
    
    return combined
