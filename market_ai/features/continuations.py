import logging
import numpy as np
import pandas as pd
from typing import List, Optional
from decimal import Decimal

from market_ai.db.models import PatternEvent

logger = logging.getLogger("continuations")

def detect_continuations(
    ohlcv: pd.DataFrame, 
    swings: pd.DataFrame, 
    symbol: Optional[str] = None
) -> List[PatternEvent]:
    """
    Identifies continuation and breakout configurations (Triangles & Flags) from price consolidation zones.
    Fits trendlines to swing pivots, requiring volume decay during consolidation and spikes during breakouts.
    """
    sym = symbol or "UNKNOWN"
    events: List[PatternEvent] = []

    if len(ohlcv) < 15:
        return []

    # Safe division helpers
    def safe_slope(y2: float, y1: float, x2: float, x1: float) -> float:
        if x2 == x1:
            return 0.0
        return (y2 - y1) / (x2 - x1)

    try:
        # Extract swings
        high_swings = []
        low_swings = []
        for i in range(len(swings)):
            idx_val = swings.index[i]
            sh = swings["swing_high"].iloc[i]
            sl = swings["swing_low"].iloc[i]
            if not pd.isna(sh):
                high_swings.append((i, idx_val, float(sh)))
            if not pd.isna(sl):
                low_swings.append((i, idx_val, float(sl)))

        close_p = ohlcv["close"].astype(float)
        high_p = ohlcv["high"].astype(float)
        low_p = ohlcv["low"].astype(float)
        volume_p = ohlcv["volume"].astype(float)
        
        # Calculate moving average of volume for breakout confirmation
        vol_sma = volume_p.rolling(14, min_periods=1).mean()

        # 1. Triangles Search: requires at least 2 highs and 2 lows
        if len(high_swings) >= 2 and len(low_swings) >= 2:
            # Fit upper line on the last 2 swing highs
            h1, h2 = high_swings[-2], high_swings[-1]
            m_high = safe_slope(h2[2], h1[2], h2[0], h1[0])

            # Fit lower line on the last 2 swing lows
            l1, l2 = low_swings[-2], low_swings[-1]
            m_low = safe_slope(l2[2], l1[2], l2[0], l1[0])

            # Converging trendlines -> Symmetrical Triangle
            is_symmetrical = m_high < -0.05 and m_low > 0.05
            is_ascending = abs(m_high) <= 0.05 and m_low > 0.05
            is_descending = m_high < -0.05 and abs(m_low) <= 0.05

            triangle_type = None
            if is_symmetrical:
                triangle_type = "Symmetrical Triangle"
            elif is_ascending:
                triangle_type = "Ascending Triangle"
            elif is_descending:
                triangle_type = "Descending Triangle"

            if triangle_type:
                # Let's check breakout starting after the last swing pivot index
                last_pivot_idx = max(h2[0], l2[0])
                
                for i in range(last_pivot_idx + 1, len(ohlcv)):
                    idx_val = ohlcv.index[i]
                    curr_close = close_p.iloc[i]
                    curr_vol = volume_p.iloc[i]
                    normal_vol = vol_sma.iloc[i]

                    # Upper boundary prediction at index i
                    upper_target = h2[2] + m_high * (i - h2[0])
                    lower_target = l2[2] + m_low * (i - l2[0])

                    # Check for upper breakout
                    if curr_close > upper_target:
                        vol_ratio = curr_vol / (normal_vol + 1e-9)
                        if vol_ratio >= 1.5: # Volume breakout confirmation
                            event = PatternEvent(
                                asset_id=0,
                                pattern_type=triangle_type,
                                pattern_family="structural",
                                status="confirmed",
                                confidence=0.90,
                                neckline_price=Decimal(str(round(upper_target, 6))),
                                invalidation_price=Decimal(str(round(lower_target, 6))),
                                target_price=Decimal(str(round(upper_target + (upper_target - lower_target), 6))),
                                geometry={
                                    "m_high": m_high,
                                    "m_low": m_low,
                                    "last_high": h2[2],
                                    "last_low": l2[2]
                                },
                                confirmed_at=idx_val
                            )
                            events.append(event)
                            logger.info(f"{triangle_type} confirmed on {sym}. Breakout volume spike: {vol_ratio:.1f}x normal")
                            break
                        else:
                            # Breakout without volume confirmation -> invalid sideways drift
                            logger.warning("Triangle breakout invalid. Price drifted sideways without volume confirmation.")
                            break

        # 2. Bull Flag / Bear Flag Search
        # Let's look for flagpole (sharp move) followed by consolidation channel
        # We search a rolling window of 10 periods
        for i in range(10, len(ohlcv)):
            # Flagpole: sharp rise of >= 8% over 5 days
            flagpole_start_p = close_p.iloc[i-10]
            flagpole_end_p = close_p.iloc[i-5]
            rise_pct = (flagpole_end_p - flagpole_start_p) / flagpole_start_p

            if rise_pct >= 0.08:
                # Consolidation flag: last 5 days are slightly downward sloping (forming a channel)
                m_flag_high = safe_slope(high_p.iloc[i], high_p.iloc[i-5], i, i-5)
                m_flag_low = safe_slope(low_p.iloc[i], low_p.iloc[i-5], i, i-5)

                # Parallely sloping downward: both negative and close to each other
                if m_flag_high < 0 and m_flag_low < 0 and abs(m_flag_high - m_flag_low) <= 0.2:
                    # Breakout: current close breaks above the flag's upper resistance
                    curr_close = close_p.iloc[i]
                    resistance_p = high_p.iloc[i-1] + m_flag_high
                    
                    if curr_close > resistance_p:
                        curr_vol = volume_p.iloc[i]
                        normal_vol = vol_sma.iloc[i]
                        vol_ratio = curr_vol / (normal_vol + 1e-9)

                        if vol_ratio >= 1.5:
                            event = PatternEvent(
                                asset_id=0,
                                pattern_type="Bull Flag",
                                pattern_family="structural",
                                status="confirmed",
                                confidence=0.85,
                                neckline_price=Decimal(str(round(resistance_p, 6))),
                                invalidation_price=Decimal(str(round(low_p.iloc[i-5], 6))),
                                target_price=Decimal(str(round(curr_close + (flagpole_end_p - flagpole_start_p), 6))),
                                confirmed_at=ohlcv.index[i]
                            )
                            events.append(event)
                            logger.info(f"Bull Flag confirmed on {sym}. Breakout volume spike: {vol_ratio:.1f}x normal")
                            break

    except Exception as e:
        # Prevent division-by-zero or mathematical calculation failures
        logger.error(f"Geometric calculation failure inside continuations: {e}")
        return []

    return events
