import logging
import pandas as pd
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal

from market_ai.db.models import PatternEvent

logger = logging.getLogger("double_reversals")

def detect_double_reversals(
    asset_id: int, 
    ohlcv: pd.DataFrame, 
    swings: pd.DataFrame, 
    tolerance_pct: float = 0.015
) -> List[PatternEvent]:
    """
    Analyzes consecutive swing points to detect Double Top or Double Bottom patterns.
    Returns a list of PatternEvent models (not yet saved to DB).
    """
    # Safety Check: Inconsistent length or mismatch index
    if len(ohlcv) != len(swings) or not ohlcv.index.equals(swings.index):
        msg = "Pattern tracking failure. Inconsistent timeseries data format on input."
        logger.error(msg)
        raise ValueError(msg)

    # Extract clean swing list in chronological order: (idx, timestamp, type, value)
    swing_list = []
    for i in range(len(swings)):
        idx_val = swings.index[i]
        sh = swings["swing_high"].iloc[i]
        sl = swings["swing_low"].iloc[i]
        
        if not pd.isna(sh):
            swing_list.append((i, idx_val, "high", float(sh)))
        if not pd.isna(sl):
            swing_list.append((i, idx_val, "low", float(sl)))

    events: List[PatternEvent] = []

    # 1. Double Top Search: High 1 -> Low -> High 2
    for k in range(len(swing_list) - 2):
        s0, s1, s2 = swing_list[k], swing_list[k+1], swing_list[k+2]
        if s0[2] == "high" and s1[2] == "low" and s2[2] == "high":
            # Check price matching tolerance
            p1, trough_p, p2 = s0[3], s1[3], s2[3]
            avg_p = (p1 + p2) / 2.0
            diff = abs(p1 - p2) / max(p1, p2)
            
            if diff <= tolerance_pct:
                neckline = trough_p
                target = neckline - (avg_p - neckline)
                invalidation = max(p1, p2) * 1.01  # 1% above highest peak

                # Determine current status based on price activity since s2 (High 2)
                status = "forming"
                confirmed_at = None
                invalidated_at = None
                
                start_i = s2[0]
                for i in range(start_i + 1, len(ohlcv)):
                    curr_close = float(ohlcv["close"].iloc[i])
                    curr_high = float(ohlcv["high"].iloc[i])
                    curr_low = float(ohlcv["low"].iloc[i])
                    
                    if curr_high >= invalidation:
                        status = "invalidated"
                        invalidated_at = ohlcv.index[i]
                        break
                    if curr_close <= neckline:
                        status = "confirmed"
                        confirmed_at = ohlcv.index[i]
                        break

                event = PatternEvent(
                    asset_id=asset_id,
                    pattern_type="Double Top",
                    pattern_family="structural",
                    status=status,
                    confidence=0.90,
                    neckline_price=Decimal(str(round(neckline, 6))),
                    invalidation_price=Decimal(str(round(invalidation, 6))),
                    target_price=Decimal(str(round(target, 6))),
                    geometry={
                        "peak_1": {"date": str(s0[1]), "price": p1},
                        "trough": {"date": str(s1[1]), "price": trough_p},
                        "peak_2": {"date": str(s2[1]), "price": p2}
                    },
                    confirmed_at=confirmed_at,
                    invalidated_at=invalidated_at
                )
                events.append(event)
                logger.info(f"Double Top detected. Status: {status.upper()}. Neckline: {neckline:.2f}")

    # 2. Double Bottom Search: Low 1 -> High -> Low 2
    for k in range(len(swing_list) - 2):
        s0, s1, s2 = swing_list[k], swing_list[k+1], swing_list[k+2]
        if s0[2] == "low" and s1[2] == "high" and s2[2] == "low":
            t1, peak_p, t2 = s0[3], s1[3], s2[3]
            avg_t = (t1 + t2) / 2.0
            diff = abs(t1 - t2) / max(t1, t2)
            
            if diff <= tolerance_pct:
                neckline = peak_p
                target = neckline + (neckline - avg_t)
                invalidation = min(t1, t2) * 0.99  # 1% below lowest trough

                status = "forming"
                confirmed_at = None
                invalidated_at = None
                
                start_i = s2[0]
                for i in range(start_i + 1, len(ohlcv)):
                    curr_close = float(ohlcv["close"].iloc[i])
                    curr_high = float(ohlcv["high"].iloc[i])
                    curr_low = float(ohlcv["low"].iloc[i])
                    
                    if curr_low <= invalidation:
                        status = "invalidated"
                        invalidated_at = ohlcv.index[i]
                        break
                    if curr_close >= neckline:
                        status = "confirmed"
                        confirmed_at = ohlcv.index[i]
                        break

                event = PatternEvent(
                    asset_id=asset_id,
                    pattern_type="Double Bottom",
                    pattern_family="structural",
                    status=status,
                    confidence=0.90,
                    neckline_price=Decimal(str(round(neckline, 6))),
                    invalidation_price=Decimal(str(round(invalidation, 6))),
                    target_price=Decimal(str(round(target, 6))),
                    geometry={
                        "trough_1": {"date": str(s0[1]), "price": t1},
                        "peak": {"date": str(s1[1]), "price": peak_p},
                        "trough_2": {"date": str(s2[1]), "price": t2}
                    },
                    confirmed_at=confirmed_at,
                    invalidated_at=invalidated_at
                )
                events.append(event)
                logger.info(f"Double Bottom detected. Status: {status.upper()}. Neckline: {neckline:.2f}")

    return events


async def save_double_reversals_to_db(db: AsyncSession, events: List[PatternEvent]) -> int:
    """
    Saves a list of pattern events to the database and commits them.
    """
    if not events:
        return 0
    
    for e in events:
        db.add(e)
    await db.commit()
    return len(events)
