import logging
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from market_ai.db.models import OhlcvBar, TechnicalIndicator, Feature

logger = logging.getLogger("feature_precalculator")

async def build_wide_features(db: AsyncSession, asset_id: int, date: datetime) -> dict:
    """
    Calculates and returns a wide feature dictionary row ready for insertion.
    Saves computed features into the database features table.
    """
    # 1. Fetch close and volume for target date
    bar_res = await db.execute(
        select(OhlcvBar).where(and_(OhlcvBar.asset_id == asset_id, OhlcvBar.time == date))
    )
    bar = bar_res.scalar_one_or_none()
    if not bar:
        msg = "Feature building skipped. Component technical indicators are not fully computed yet."
        logger.error(msg)
        return {}

    # Fetch previous bar for volume change ratio calculation
    prev_bar_res = await db.execute(
        select(OhlcvBar)
        .where(and_(OhlcvBar.asset_id == asset_id, OhlcvBar.time < date))
        .order_by(OhlcvBar.time.desc())
        .limit(1)
    )
    prev_bar = prev_bar_res.scalar_one_or_none()

    # 2. Fetch technical indicators for target date
    ind_res = await db.execute(
        select(TechnicalIndicator).where(and_(TechnicalIndicator.asset_id == asset_id, TechnicalIndicator.indicator_date == date))
    )
    indicators = {ind.name: ind.value for ind in ind_res.scalars().all()}

    # Required indicators check
    required = ["sma_50", "sma_200", "bb_upper_20", "bb_lower_20", "bb_mid_20", "rsi_14"]
    
    # Check if any standard ones like 'bb_upper' or 'rsi' are in database or fallback names
    map_names = {
        "sma_50": "sma_50",
        "sma_200": "sma_200",
        "bb_upper_20": "bb_upper",
        "bb_lower_20": "bb_lower",
        "bb_mid_20": "bb_mid",
        "rsi_14": "rsi_14"
    }
    for k, v in map_names.items():
        if v in indicators and k not in indicators:
            indicators[k] = indicators[v]
                
    if any(k not in indicators or indicators[k] is None for k in required):
        msg = "Feature building skipped. Component technical indicators are not fully computed yet."
        logger.error(msg)
        return {}

    close = float(bar.close)
    vol = float(bar.volume) if bar.volume is not None else 0.0

    # Computations
    sma_50 = indicators["sma_50"]
    sma_200 = indicators["sma_200"]
    bb_upper = indicators["bb_upper_20"]
    bb_lower = indicators["bb_lower_20"]
    bb_mid = indicators["bb_mid_20"]
    rsi = indicators["rsi_14"]

    distance_to_sma50 = (close / sma_50) - 1.0 if sma_50 else 0.0
    distance_to_sma200 = (close / sma_200) - 1.0 if sma_200 else 0.0
    bollinger_bandwidth = (bb_upper - bb_lower) / (bb_mid + 1e-9) if bb_mid else 0.0
    rsi_value = rsi

    volume_change_ratio = 0.0
    if prev_bar and prev_bar.volume:
        prev_vol = float(prev_bar.volume)
        if prev_vol > 0:
            volume_change_ratio = (vol / prev_vol) - 1.0

    features_dict = {
        "distance_to_sma50": distance_to_sma50,
        "distance_to_sma200": distance_to_sma200,
        "bollinger_bandwidth": bollinger_bandwidth,
        "rsi_value": rsi_value,
        "volume_change_ratio": volume_change_ratio
    }

    # Store in dedicated features table
    for name, val in features_dict.items():
        exist_res = await db.execute(
            select(Feature).where(and_(
                Feature.asset_id == asset_id,
                Feature.feature_date == date,
                Feature.feature_name == name
            ))
        )
        existing = exist_res.scalar_one_or_none()
        if existing:
            existing.value = val
        else:
            feat = Feature(
                asset_id=asset_id,
                feature_date=date,
                feature_name=name,
                value=val
            )
            db.add(feat)

    await db.commit()

    date_str = date.strftime("%Y-%m-%d")
    logger.info(f"Pre-calculated features for asset {asset_id} on {date_str}. Features parsed: {len(features_dict)}.")
    return features_dict
