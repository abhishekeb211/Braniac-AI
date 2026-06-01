"""
Sentiment router — enriched sentiment analysis with impact highlighting.

GET /api/v1/sentiment/{symbol}       — full per-headline analysis with highlighted keywords
GET /api/v1/sentiment/market-overview — aggregated market sentiment across all tracked assets
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.session import get_db
from market_ai.db.models import Asset, NewsEvent
from market_ai.data.assets.asset_resolver import resolve_to_record, AssetNotFoundError
from market_ai.sentiment.finbert import ModelUnavailableError, get_analyser

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/{symbol}")
async def get_sentiment_for_symbol(
    symbol: str,
    limit: int = Query(10, ge=1, le=30),
    db: AsyncSession = Depends(get_db),
):
    """
    Full enriched sentiment analysis for a symbol.
    Returns per-headline: sentiment, impact_factor (1-10), highlighted_html, impact_keywords.
    """
    try:
        record = resolve_to_record(symbol)
    except AssetNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    result = await db.execute(
        select(Asset.id, Asset.internal_symbol, Asset.display_symbol, Asset.asset_type)
        .where(Asset.internal_symbol == record["internal_symbol"])
    )
    row = result.one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Asset not registered.")
    
    asset_id, internal_symbol, display_symbol, asset_type = row

    # Fetch recent headlines from DB
    news_result = await db.execute(
        select(NewsEvent)
        .where(NewsEvent.asset_id == asset_id)
        .order_by(desc(NewsEvent.published_at))
        .limit(limit)
    )
    news_list = news_result.scalars().all()

    # Build headline dicts for FinBERT
    headlines = []
    for n in news_list:
        headlines.append({
            "title": n.headline,
            "link": n.source_url or "",
            "published_at": n.published_at.isoformat() if n.published_at else None,
        })

    # Run FinBERT analysis with enrichment
    analyser = get_analyser()
    try:
        sentiment_result = analyser.analyse(headlines)
    except ModelUnavailableError as exc:
        logger.warning("FinBERT unavailable for %s: %s", internal_symbol, exc.reason)
        sentiment_result = {
            "sentiment": "neutral", "positive": 0.0, "negative": 0.0,
            "neutral": 1.0, "headlines_analysed": len(headlines),
            "model": "stub", "data_available": False, "articles": [],
        }

    # Compute overall mood
    pos = sentiment_result.get("positive", 0)
    neg = sentiment_result.get("negative", 0)
    if pos > 0.5:
        mood = {"emoji": "🚀", "label": "Bullish", "description": "Strong positive sentiment across headlines"}
    elif pos > neg:
        mood = {"emoji": "📈", "label": "Cautiously Bullish", "description": "Slightly positive sentiment overall"}
    elif neg > 0.5:
        mood = {"emoji": "📉", "label": "Bearish", "description": "Strong negative sentiment detected"}
    elif neg > pos:
        mood = {"emoji": "⚠️", "label": "Cautiously Bearish", "description": "Slightly negative sentiment overall"}
    else:
        mood = {"emoji": "😐", "label": "Neutral", "description": "No strong sentiment signal"}

    return {
        "symbol": internal_symbol,
        "display_symbol": display_symbol,
        "mood": mood,
        "sentiment_summary": {
            "positive": sentiment_result["positive"],
            "negative": sentiment_result["negative"],
            "neutral": sentiment_result["neutral"],
            "dominant": sentiment_result["sentiment"],
        },
        "headlines_analysed": sentiment_result["headlines_analysed"],
        "articles": sentiment_result.get("articles", []),
    }


@router.get("/market-overview/summary")
async def get_market_sentiment_overview(
    db: AsyncSession = Depends(get_db),
):
    """
    Aggregated market sentiment across all tracked assets.
    Returns overall sentiment distribution and top impact headlines.
    """
    # Fetch most recent headlines across all assets
    news_result = await db.execute(
        select(NewsEvent, Asset.display_symbol)
        .join(Asset, NewsEvent.asset_id == Asset.id)
        .order_by(desc(NewsEvent.published_at))
        .limit(20)
    )
    rows = news_result.all()

    headlines = []
    for news, display_symbol in rows:
        headlines.append({
            "title": news.headline,
            "link": news.source_url or "",
            "published_at": news.published_at.isoformat() if news.published_at else None,
            "symbol": display_symbol,
        })

    analyser = get_analyser()
    try:
        result = analyser.analyse(headlines)
    except ModelUnavailableError as exc:
        logger.warning("FinBERT unavailable for market overview: %s", exc.reason)
        result = {
            "sentiment": "neutral", "positive": 0.0, "negative": 0.0,
            "neutral": 1.0, "headlines_analysed": len(headlines),
            "model": "stub", "data_available": False, "articles": [],
        }

    # Attach symbol to enriched articles
    for i, article in enumerate(result.get("articles", [])):
        if i < len(headlines):
            article["symbol"] = headlines[i].get("symbol", "")

    pos = result.get("positive", 0)
    neg = result.get("negative", 0)
    if pos > 0.5:
        mood = {"emoji": "🚀", "label": "Bullish Market", "description": "Market-wide positive sentiment"}
    elif neg > 0.5:
        mood = {"emoji": "📉", "label": "Bearish Market", "description": "Market-wide negative sentiment"}
    else:
        mood = {"emoji": "⚖️", "label": "Mixed Signals", "description": "No dominant market sentiment"}

    return {
        "mood": mood,
        "sentiment_summary": {
            "positive": result["positive"],
            "negative": result["negative"],
            "neutral": result["neutral"],
            "dominant": result["sentiment"],
        },
        "total_headlines": result["headlines_analysed"],
        "articles": result.get("articles", []),
    }
