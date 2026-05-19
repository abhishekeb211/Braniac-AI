"""
News + Technical Integration Engine.
Adjusts trading setup ratings and flags based on news sentiment and event risks.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, List

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import TradingSetup, NewsEvent

logger = logging.getLogger(__name__)

class SetupNewsIntegrator:
    """
    Integrates fundamental news catalysts and event-risk flags with TradingSetups.
    """
    def __init__(self, db: AsyncSession):
        self.db = db

    async def integrate_news_with_setup(self, setup: TradingSetup) -> None:
        """
        Retrieves news events, computes a news sentiment score, flags event risk,
        and dynamically updates setup rating/status.
        """
        if not setup.entry_price or not setup.target_1:
            return

        entry = float(setup.entry_price)
        target = float(setup.target_1)
        is_long = target > entry

        # 1. Fetch news events for the asset from the last 48 hours
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=2)
        
        result = await self.db.execute(
            select(NewsEvent)
            .where(
                and_(
                    NewsEvent.asset_id == setup.asset_id,
                    NewsEvent.published_at >= cutoff_date
                )
            )
        )
        news_events: List[NewsEvent] = result.scalars().all()

        if not news_events:
            logger.info(f"No news events found for asset {setup.asset_id} in the last 48 hours.")
            return

        # 2. Compute weighted sentiment score and analyze event risks
        weighted_score = 0.0
        total_weight = 0.0
        has_earnings_risk = False
        has_rumor = False

        for ne in news_events:
            # Define weight based on source tier
            tier_weight = {1: 1.0, 2: 0.8, 3: 0.4, 4: 0.1}.get(ne.source_tier, 0.3)
            
            # Map sentiment
            sentiment_val = {"positive": 1.0, "negative": -1.0, "neutral": 0.0}.get(ne.sentiment, 0.0)
            
            weighted_score += sentiment_val * tier_weight
            total_weight += tier_weight

            # Check Event Risk (e.g. earnings or critical regulatory news)
            if ne.event_type in ("earnings", "regulatory"):
                has_earnings_risk = True
                
            # Check if there is an unverified rumor
            if ne.source_tier == 4 or ne.event_type == "rumor":
                has_rumor = True

        normalized_score = weighted_score / total_weight if total_weight > 0 else 0.0

        # 3. Apply Event Risk flag
        if has_earnings_risk:
            setup.event_risk_flag = True
            logger.info(f"Setup {setup.id} flagged with Event Risk due to upcoming earnings/regulatory catalysts.")

        # 4. Apply Rating Adjustments (Downgrades / Upgrades)
        original_rating = setup.star_rating or 3
        adjusted_rating = original_rating

        # Rule A: Downgrade bullish setup on high-trust negative news
        if is_long and normalized_score < -0.3:
            adjusted_rating = max(0, original_rating - 2)
            logger.info(f"Downgrading bullish setup {setup.id} due to negative news sentiment (Score: {normalized_score:.2f})")
            if adjusted_rating <= 3:
                setup.status = "watchlist_only" # demote from validated

        # Rule B: Downgrade bearish setup on high-trust positive news
        elif not is_long and normalized_score > 0.3:
            adjusted_rating = max(0, original_rating - 2)
            logger.info(f"Downgrading bearish setup {setup.id} due to positive news sentiment (Score: {normalized_score:.2f})")
            if adjusted_rating <= 3:
                setup.status = "watchlist_only"

        # Rule C: Upgrade breakout if supported by high-trust positive official event
        elif is_long and normalized_score > 0.5 and not has_rumor:
            adjusted_rating = min(5, original_rating + 1)
            logger.info(f"Upgraded setup {setup.id} to {adjusted_rating}-star due to strong positive news alignment.")

        # Rule D: Prevent unverified rumors from promoting setup to validated state
        if has_rumor and setup.status == "validated":
            setup.status = "watchlist_only"
            logger.info(f"Demoted setup {setup.id} to watchlist due to rumor-based noise.")

        setup.star_rating = adjusted_rating
        
        # Save integration metrics inside the checklist_result json for full evidence tracking
        if setup.checklist_result is None:
            setup.checklist_result = {}
            
        new_result = dict(setup.checklist_result)
        new_result["news_integration"] = {
            "news_count": len(news_events),
            "sentiment_score": round(normalized_score, 4),
            "has_earnings_risk": has_earnings_risk,
            "has_rumor": has_rumor,
            "original_rating": original_rating,
            "final_rating": adjusted_rating
        }
        setup.checklist_result = new_result
