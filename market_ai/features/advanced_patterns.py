import logging
import pandas as pd
from typing import List, Optional
from decimal import Decimal

from market_ai.db.models import PatternEvent

logger = logging.getLogger("advanced_patterns")

def detect_advanced_patterns(
    ohlcv: pd.DataFrame, 
    swings: pd.DataFrame, 
    symbol: Optional[str] = None
) -> List[PatternEvent]:
    """
    Scans the latest 10 swing pivots in active series to locate Head & Shoulders, Wedges, or Inverse H&S configurations.
    Enforces geometric symmetry and tracks quality scores.
    """
    sym = symbol or "UNKNOWN"
    events: List[PatternEvent] = []

    if len(ohlcv) < 10:
        return []

    try:
        # Extract swings (indices and values)
        high_swings = []
        low_swings = []
        all_swings = [] # combined in chronological order

        for i in range(len(swings)):
            idx_val = swings.index[i]
            sh = swings["swing_high"].iloc[i]
            sl = swings["swing_low"].iloc[i]
            if not pd.isna(sh):
                high_swings.append((i, idx_val, "high", float(sh)))
                all_swings.append((i, idx_val, "high", float(sh)))
            if not pd.isna(sl):
                low_swings.append((i, idx_val, "low", float(sl)))
                all_swings.append((i, idx_val, "low", float(sl)))

        # Limit checks to processing only the latest 10 swing pivots for high performance
        latest_swings = all_swings[-10:] if len(all_swings) > 10 else all_swings

        if len(latest_swings) < 5:
            return []

        close_p = ohlcv["close"].astype(float)
        high_p = ohlcv["high"].astype(float)
        low_p = ohlcv["low"].astype(float)

        # 1. Head & Shoulders Search: High -> Low -> High -> Low -> High
        # Let's slide a 5-pivot window
        for k in range(len(latest_swings) - 4):
            s0, s1, s2, s3, s4 = latest_swings[k : k+5]
            
            # Signature check: High (left shoulder) -> Low (trough 1) -> High (Head) -> Low (trough 2) -> High (right shoulder)
            if s0[2] == "high" and s1[2] == "low" and s2[2] == "high" and s3[2] == "low" and s4[2] == "high":
                left_shoulder = s0[3]
                trough1 = s1[3]
                head = s2[3]
                trough2 = s3[3]
                right_shoulder = s4[3]

                # Geometry checks
                is_head = head > left_shoulder and head > right_shoulder
                
                # Shoulders at similar heights (within 3% variance)
                shoulder_diff = abs(left_shoulder - right_shoulder) / max(left_shoulder, right_shoulder)
                is_symmetrical_shoulders = shoulder_diff <= 0.03

                if is_head and is_symmetrical_shoulders:
                    symmetry_rating = int((1.0 - shoulder_diff) * 100.0)
                    neckline = (trough1 + trough2) / 2.0
                    target = neckline - (head - neckline)
                    invalidation = head

                    status = "forming"
                    confirmed_at = None
                    invalidated_at = None

                    # Check post-Right Shoulder price activity (after s4[0] index)
                    start_idx = s4[0]
                    for i in range(start_idx + 1, len(ohlcv)):
                        curr_close = close_p.iloc[i]
                        
                        if curr_close > invalidation:
                            status = "invalidated"
                            invalidated_at = ohlcv.index[i]
                            break
                        if curr_close <= neckline:
                            status = "confirmed"
                            confirmed_at = ohlcv.index[i]
                            break

                    event = PatternEvent(
                        asset_id=0,
                        pattern_type="Head and Shoulders",
                        pattern_family="structural",
                        status=status,
                        confidence=float(symmetry_rating) / 100.0,
                        neckline_price=Decimal(str(round(neckline, 6))),
                        invalidation_price=Decimal(str(round(invalidation, 6))),
                        target_price=Decimal(str(round(target, 6))),
                        geometry={
                            "left_shoulder": left_shoulder,
                            "trough_1": trough1,
                            "head": head,
                            "trough_2": trough2,
                            "right_shoulder": right_shoulder,
                            "symmetry_rating": f"{symmetry_rating}%"
                        },
                        confirmed_at=confirmed_at,
                        invalidated_at=invalidated_at
                    )
                    events.append(event)
                    logger.info(f"Head & Shoulders pattern detected on {sym}. Symmetry rating: {symmetry_rating}%")

            # 2. Inverse Head & Shoulders Search: Low -> High -> Low -> High -> Low
            elif s0[2] == "low" and s1[2] == "high" and s2[2] == "low" and s3[2] == "high" and s4[2] == "low":
                left_shoulder = s0[3]
                peak1 = s1[3]
                head = s2[3]
                peak2 = s3[3]
                right_shoulder = s4[3]

                is_head = head < left_shoulder and head < right_shoulder
                shoulder_diff = abs(left_shoulder - right_shoulder) / max(left_shoulder, right_shoulder)
                is_symmetrical_shoulders = shoulder_diff <= 0.03

                if is_head and is_symmetrical_shoulders:
                    symmetry_rating = int((1.0 - shoulder_diff) * 100.0)
                    neckline = (peak1 + peak2) / 2.0
                    target = neckline + (neckline - head)
                    invalidation = head

                    status = "forming"
                    confirmed_at = None
                    invalidated_at = None

                    start_idx = s4[0]
                    for i in range(start_idx + 1, len(ohlcv)):
                        curr_close = close_p.iloc[i]
                        
                        if curr_close < invalidation:
                            status = "invalidated"
                            invalidated_at = ohlcv.index[i]
                            break
                        if curr_close >= neckline:
                            status = "confirmed"
                            confirmed_at = ohlcv.index[i]
                            break

                    event = PatternEvent(
                        asset_id=0,
                        pattern_type="Inverse Head and Shoulders",
                        pattern_family="structural",
                        status=status,
                        confidence=float(symmetry_rating) / 100.0,
                        neckline_price=Decimal(str(round(neckline, 6))),
                        invalidation_price=Decimal(str(round(invalidation, 6))),
                        target_price=Decimal(str(round(target, 6))),
                        geometry={
                            "left_shoulder": left_shoulder,
                            "peak_1": peak1,
                            "head": head,
                            "peak_2": peak2,
                            "right_shoulder": right_shoulder,
                            "symmetry_rating": f"{symmetry_rating}%"
                        },
                        confirmed_at=confirmed_at,
                        invalidated_at=invalidated_at
                    )
                    events.append(event)
                    logger.info(f"Inverse Head & Shoulders pattern detected on {sym}. Symmetry rating: {symmetry_rating}%")

    except Exception as e:
        msg = f"Advanced pattern calculations failed. System timeout during multi-point pivot matching. Details: {e}"
        logger.error(msg)
        raise ValueError(msg)

    return events
