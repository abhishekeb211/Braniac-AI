import logging
import numpy as np
import pandas as pd
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from market_ai.db.models import ChartAnnotation

logger = logging.getLogger("swing_detector")

def detect_swing_points(ohlcv: pd.DataFrame, window: int = 5, atr_factor: float = 1.5) -> pd.DataFrame:
    """
    Finds major localized pivot points across historical price series.
    Requires 14 periods of history to calculate the ATR volatility filter.
    Returns a DataFrame with columns: swing_high, swing_low, status, atr
    """
    # 1. ATR checks
    if ohlcv.empty or len(ohlcv) < 14:
        msg = "Swing analysis failed. Calculation requires ATR indicators which are missing."
        logger.error(msg)
        raise ValueError(msg)

    high = ohlcv["high"].astype(float)
    low = ohlcv["low"].astype(float)
    close = ohlcv["close"].astype(float)
    close_prev = close.shift(1)

    # Compute ATR over 14 periods
    tr1 = high - low
    tr2 = (high - close_prev).abs()
    tr3 = (low - close_prev).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(14, min_periods=14).mean()

    # Re-verify ATR completeness
    if atr.isna().all():
        msg = "Swing analysis failed. Calculation requires ATR indicators which are missing."
        logger.error(msg)
        raise ValueError(msg)

    out = pd.DataFrame(index=ohlcv.index)
    out["swing_high"] = np.nan
    out["swing_low"] = np.nan
    out["status"] = "none"
    out["atr"] = atr

    n = len(ohlcv)
    for i in range(n):
        if i < window or i >= n - window:
            continue

        current_atr = atr.iloc[i]
        if pd.isna(current_atr):
            continue

        # Check local maximum for Swing High
        sub_highs = high.iloc[i - window : i + window + 1]
        is_local_high = high.iloc[i] == sub_highs.max()
        
        # Check local minimum for Swing Low
        sub_lows = low.iloc[i - window : i + window + 1]
        is_local_low = low.iloc[i] == sub_lows.min()

        # ATR Filter to ignore minor fluctuations
        p_high_range = high.iloc[i] - sub_lows.min()
        p_low_range = sub_highs.max() - low.iloc[i]

        is_significant_high = p_high_range >= (atr_factor * current_atr)
        is_significant_low = p_low_range >= (atr_factor * current_atr)

        # Look-ahead confirmation status checking:
        # A swing point at index i requires the subsequent window bars to be closed.
        # So we can only mark it 'confirmed' if the current sequence length is at least i + window + 1.
        # Inside historical analysis, if i + window < n, it is 'confirmed'.
        # If it is closer to the end than that, it is 'forming'.
        status = "confirmed" if (i + window < n - 1) else "forming"

        if is_local_high and is_significant_high:
            out.at[ohlcv.index[i], "swing_high"] = high.iloc[i]
            out.at[ohlcv.index[i], "status"] = status

        if is_local_low and is_significant_low:
            out.at[ohlcv.index[i], "swing_low"] = low.iloc[i]
            out.at[ohlcv.index[i], "status"] = status

    return out


async def save_swing_annotations(db: AsyncSession, asset_id: int, swing_df: pd.DataFrame) -> int:
    """
    Stores detected pivot details in chart_annotations table to enable visual overlays.
    """
    count = 0
    for idx, row in swing_df.iterrows():
        status = row["status"]
        if status == "none":
            continue

        is_high = not pd.isna(row["swing_high"])
        is_low = not pd.isna(row["swing_low"])

        if is_high or is_low:
            val = row["swing_high"] if is_high else row["swing_low"]
            annot_type = "swing_high" if is_high else "swing_low"
            lbl = f"Swing High at {val:.2f}" if is_high else f"Swing Low at {val:.2f}"

            # Prevent duplicate annotations on same date/asset
            exist_res = await db.execute(
                select(ChartAnnotation).where(and_(
                    ChartAnnotation.asset_id == asset_id,
                    ChartAnnotation.annotation_date == idx,
                    ChartAnnotation.annotation_type == annot_type
                ))
            )
            existing = exist_res.scalar_one_or_none()
            if not existing:
                annot = ChartAnnotation(
                    asset_id=asset_id,
                    annotation_date=idx,
                    annotation_type=annot_type,
                    value=val,
                    label=lbl,
                    extra_data={"status": status}
                )
                db.add(annot)
                count += 1
                logger.info(f"Swing pivots updated. Detected {annot_type.capitalize().replace('_', ' ')} at {val:.2f} for asset {asset_id}")

    await db.commit()
    return count
