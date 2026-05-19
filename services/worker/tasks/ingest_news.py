"""
Celery task for ingesting news and creating NewsEvent records.
Complies with Content Rights Policy (metadata only).
"""

import asyncio
import logging
from datetime import datetime, timezone
from celery import shared_task

from market_ai.db.session import get_db_context
from market_ai.db.models import Asset, NewsEvent
from market_ai.sentiment.finbert import get_analyser
from sqlalchemy import select

logger = logging.getLogger(__name__)

async def _ingest_news_async() -> int:
    """Async core for news ingestion."""
    analyser = get_analyser()
    events_created = 0
    
    async with get_db_context() as db:
        # Get all active assets
        result = await db.execute(
            select(Asset).where(Asset.is_active == True)
        )
        assets = result.scalars().all()
        
        for asset in assets:
            if not asset.symbol:
                continue
                
            ticker = asset.yahoo_ticker if asset.yahoo_ticker else asset.symbol
            
            try:
                # analyse_for_asset now returns the individual headlines in "articles"
                analysis = await analyser.analyse_for_asset(ticker=ticker, asset_type=asset.asset_type)
                articles = analysis.get("articles", [])
                
                for article in articles:
                    # Skip if missing URL
                    url = article.get("url")
                    if not url:
                        continue
                        
                    # Check if exists
                    existing = await db.execute(
                        select(NewsEvent).where(NewsEvent.source_url == url).limit(1)
                    )
                    if existing.scalar_one_or_none():
                        continue # Already ingested
                        
                    published_at = article.get("published_at")
                    if not published_at:
                        published_at = datetime.now(timezone.utc)
                        
                    event = NewsEvent(
                        asset_id=asset.id,
                        internal_symbol=asset.symbol,
                        source_url=url,
                        headline=article.get("headline", ""),
                        published_at=published_at,
                        event_type=article.get("event_type", "other"),
                        sentiment=article.get("sentiment", "neutral"),
                        source_tier=article.get("source_tier", 3),
                        verified=False, # Wait for official confirmation logic
                        content_rights_status="rss_allowed"
                    )
                    db.add(event)
                    events_created += 1
                    
            except Exception as e:
                logger.error(f"Error ingesting news for {asset.symbol}: {e}")
                
        await db.commit()
        return events_created

@shared_task(name="tasks.ingest_news")
def ingest_news() -> dict:
    """
    Periodic task to ingest RSS news feeds for all active assets.
    """
    logger.info("Starting news ingestion pipeline...")
    
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
    events_created = loop.run_until_complete(_ingest_news_async())
    
    logger.info(f"News ingestion complete. Created {events_created} NewsEvents.")
    return {"status": "success", "events_created": events_created}
