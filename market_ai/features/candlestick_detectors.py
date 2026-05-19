import logging
import numpy as np
import pandas as pd
from typing import List, Optional

logger = logging.getLogger("candlestick_detectors")

def detect_single_candlestick(ohlcv: pd.DataFrame, symbol: Optional[str] = None) -> List[dict]:
    """
    Scans historical pricing data to detect valid single-candlestick patterns.
    Requires prior trend context to filter out false pattern signals.
    Implements ATR-based minimum range boundaries to avoid noise in flat markets.
    """
    sym = symbol or "UNKNOWN"
    
    # 1. Column Check
    required = ["open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in ohlcv.columns]
    if missing:
        msg = f"Single candlestick scanner failed. Missing price column: {missing[0].capitalize()}."
        logger.error(msg)
        raise ValueError(msg)

    if ohlcv.empty or len(ohlcv) < 14:
        return []

    # Get data
    open_p = ohlcv["open"].astype(float)
    high_p = ohlcv["high"].astype(float)
    low_p = ohlcv["low"].astype(float)
    close_p = ohlcv["close"].astype(float)

    # Calculate candle attributes
    body = close_p - open_p
    body_abs = body.abs()
    range_hl = high_p - low_p
    upper_wick = high_p - np.maximum(open_p, close_p)
    lower_wick = np.minimum(open_p, close_p) - low_p

    # Volatility threshold: ATR-like rolling baseline (average of High - Low over 14 periods)
    baseline_range = range_hl.rolling(14, min_periods=1).mean()
    volatility_filter = range_hl >= (baseline_range * 0.5)

    # Prior trend: Slope over last 5 periods
    trend = close_p.diff(5)

    patterns = []

    for i in range(len(ohlcv)):
        if i < 5:  # Need at least 5 periods for trend context
            continue

        # Skip if below minimum volatility threshold
        if not volatility_filter.iloc[i]:
            continue

        idx = ohlcv.index[i]
        t = trend.iloc[i]
        b_abs = body_abs.iloc[i]
        hl = range_hl.iloc[i]
        u_wick = upper_wick.iloc[i]
        l_wick = lower_wick.iloc[i]
        op = open_p.iloc[i]
        cl = close_p.iloc[i]

        # Prevent divide-by-zero
        hl_safe = hl if hl > 0 else 1e-9
        b_abs_safe = b_abs if b_abs > 0 else 1e-9

        detected_type = None
        confidence = 0.8

        # 1. Doji family
        if b_abs <= (hl * 0.1):
            if l_wick >= (hl * 0.7) and u_wick <= (hl * 0.1):
                detected_type = "Dragonfly Doji"
                confidence = 0.95
            elif u_wick >= (hl * 0.7) and l_wick <= (hl * 0.1):
                detected_type = "Gravestone Doji"
                confidence = 0.95
            else:
                detected_type = "Standard Doji"
                confidence = 0.85

        # 2. Hammer & Hanging Man (Long lower wick, small body, small upper wick)
        elif l_wick >= (b_abs_safe * 2.0) and u_wick <= (b_abs_safe * 0.3) and b_abs <= (hl * 0.35):
            if t < 0:  # Downtrend
                detected_type = "Hammer"
                confidence = 0.90
            elif t > 0:  # Uptrend
                detected_type = "Hanging Man"
                confidence = 0.85

        # 3. Inverted Hammer & Shooting Star (Long upper wick, small body, small lower wick)
        elif u_wick >= (b_abs_safe * 2.0) and l_wick <= (b_abs_safe * 0.3) and b_abs <= (hl * 0.35):
            if t < 0:  # Downtrend
                detected_type = "Inverted Hammer"
                confidence = 0.85
            elif t > 0:  # Uptrend
                detected_type = "Shooting Star"
                confidence = 0.90

        # 4. Marubozu (Almost no wicks)
        elif b_abs >= (hl * 0.95):
            detected_type = "Marubozu Bullish" if cl > op else "Marubozu Bearish"
            confidence = 0.95

        # 5. Spinning Top (Small body, prominent and balanced wicks)
        elif b_abs <= (hl * 0.35) and u_wick > b_abs and l_wick > b_abs:
            detected_type = "Spinning Top"
            confidence = 0.75

        if detected_type:
            patterns.append({
                "timestamp": idx,
                "pattern_type": detected_type,
                "confidence": confidence
            })
            logger.info(f"Single candlestick detector complete. Pattern detected: {detected_type} on {sym}")

    return patterns
