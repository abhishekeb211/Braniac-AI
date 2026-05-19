from __future__ import annotations

import logging
from sqlalchemy import select
from market_ai.db.session import AsyncSessionLocal
from market_ai.db.models import Asset, OhlcvBar

logger = logging.getLogger(__name__)

async def scan_assets(filters: dict) -> list[str]:
    """
    Scans active assets based on provided filters.
    
    Supported filters in this iteration:
    - min_volume: float
    """
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Asset).where(Asset.active.is_(True)))
        assets = result.scalars().all()
        
        matches = []
        for asset in assets:
            bar_result = await db.execute(
                select(OhlcvBar)
                .where(OhlcvBar.asset_id == asset.id, OhlcvBar.interval == "1d")
                .order_by(OhlcvBar.time.desc())
                .limit(1)
            )
            latest_bar = bar_result.scalar_one_or_none()
            if latest_bar is None:
                continue
                
            volume = float(latest_bar.volume) if latest_bar.volume else 0.0
            
            if "min_volume" in filters:
                if volume < filters["min_volume"]:
                    continue
                    
            matches.append(asset.internal_symbol)
            
        return matches
