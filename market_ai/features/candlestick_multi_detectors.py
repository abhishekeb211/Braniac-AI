import logging
import numpy as np
import pandas as pd
from typing import List, Optional

logger = logging.getLogger("candlestick_multi_detectors")

def detect_multi_candlestick(ohlcv: pd.DataFrame, symbol: Optional[str] = None) -> List[dict]:
    """
    Scans historical pricing data to detect valid multi-candlestick patterns.
    Verifies volume configurations on breakout confirmation candles.
    """
    sym = symbol or "UNKNOWN"
    
    # 1. Validation check on row count
    if len(ohlcv) < 3:
        msg = "Multi-candlestick calculation failed. Input dataframe contains too few rows (minimum 3)."
        logger.error(msg)
        raise ValueError(msg)

    # Required columns check
    required = ["open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in ohlcv.columns]
    if missing:
        msg = f"Multi-candlestick scanner failed. Missing price column: {missing[0].capitalize()}."
        logger.error(msg)
        raise ValueError(msg)

    open_p = ohlcv["open"].astype(float)
    high_p = ohlcv["high"].astype(float)
    low_p = ohlcv["low"].astype(float)
    close_p = ohlcv["close"].astype(float)
    volume_p = ohlcv["volume"].astype(float)

    # Helpers
    body = close_p - open_p
    body_abs = body.abs()
    range_hl = high_p - low_p

    patterns = []

    for i in range(2, len(ohlcv)):
        idx = ohlcv.index[i]
        
        # Pull consecutive candle values
        o0, h0, l0, c0, v0, b_abs0 = open_p.iloc[i-2], high_p.iloc[i-2], low_p.iloc[i-2], close_p.iloc[i-2], volume_p.iloc[i-2], body_abs.iloc[i-2]
        o1, h1, l1, c1, v1, b_abs1 = open_p.iloc[i-1], high_p.iloc[i-1], low_p.iloc[i-1], close_p.iloc[i-1], volume_p.iloc[i-1], body_abs.iloc[i-1]
        o2, h2, l2, c2, v2, b_abs2 = open_p.iloc[i], high_p.iloc[i], low_p.iloc[i], close_p.iloc[i], volume_p.iloc[i], body_abs.iloc[i]

        detected_pattern = None
        confidence = 0.8

        # --- 2-Candle Patterns (i-1 and i) ---
        
        # 1. Bullish Engulfing
        # Prev body bearish, current body bullish and swallows prev body, confirmation volume exceeds previous
        if c1 < o1 and c2 > o2 and c2 >= o1 and o2 <= c1 and b_abs2 > b_abs1:
            if v2 > v1:  # Breakout volume confirmation
                detected_pattern = "Bullish Engulfing"
                confidence = 0.95

        # 2. Bearish Engulfing
        elif c1 > o1 and c2 < o2 and c2 <= o1 and o2 >= c1 and b_abs2 > b_abs1:
            if v2 > v1:
                detected_pattern = "Bearish Engulfing"
                confidence = 0.95

        # 3. Harami Patterns
        elif c1 < o1 and c2 > o2 and o2 > c1 and c2 < o1: # Bullish Harami
            detected_pattern = "Bullish Harami"
            confidence = 0.85

        elif c1 > o1 and c2 < o2 and o2 < c1 and c2 > o1: # Bearish Harami
            detected_pattern = "Bearish Harami"
            confidence = 0.85

        # 4. Piercing Line
        elif c1 < o1 and c2 > o2 and o2 < l1 and c2 >= (o1 + c1) / 2.0 and c2 < o1:
            detected_pattern = "Piercing Line"
            confidence = 0.85

        # 5. Dark Cloud Cover
        elif c1 > o1 and c2 < o2 and o2 > h1 and c2 <= (o1 + c1) / 2.0 and c2 > o1:
            detected_pattern = "Dark Cloud Cover"
            confidence = 0.85

        # 6. Tweezer Tops & Bottoms
        elif abs(h2 - h1) / (h1 + 1e-9) <= 0.001 and c1 > o1 and c2 < o2:
            detected_pattern = "Tweezer Top"
            confidence = 0.80

        elif abs(l2 - l1) / (l1 + 1e-9) <= 0.001 and c1 < o1 and c2 > o2:
            detected_pattern = "Tweezer Bottom"
            confidence = 0.80

        # 7. Inside Bar
        elif h2 < h1 and l2 > l1:
            detected_pattern = "Inside Bar"
            confidence = 0.75

        # --- 3-Candle Patterns (i-2, i-1, and i) ---
        
        # 8. Morning Star
        # Day 1: large bearish, Day 2: small body gap down, Day 3: large bullish close above 50% midpoint
        if not detected_pattern:
            if c0 < o0 and b_abs1 <= (h1 - l1) * 0.35 and max(o1, c1) < c0 and c2 > o2 and c2 >= (o0 + c0) / 2.0 and min(o2, c2) > max(o1, c1):
                detected_pattern = "Morning Star"
                confidence = 0.95

        # 9. Evening Star
            elif c0 > o0 and b_abs1 <= (h1 - l1) * 0.35 and min(o1, c1) > c0 and c2 < o2 and c2 <= (o0 + c0) / 2.0 and max(o2, c2) < min(o1, c1):
                detected_pattern = "Evening Star"
                confidence = 0.95

        # 10. Three White Soldiers
            elif c2 > o2 and c1 > o1 and c0 > o0 and c2 > c1 > c0 and o2 > o1 > o0:
                detected_pattern = "Three White Soldiers"
                confidence = 0.90

        # 11. Three Black Crows
            elif c2 < o2 and c1 < o1 and c0 < o0 and c2 < c1 < c0 and o2 < o1 < o0:
                detected_pattern = "Three Black Crows"
                confidence = 0.90

        if detected_pattern:
            patterns.append({
                "timestamp": idx,
                "pattern_type": detected_pattern,
                "confidence": confidence
            })
            logger.info(f"Multi-candlestick scanner complete. Pattern: {detected_pattern} on {sym}")

    return patterns
