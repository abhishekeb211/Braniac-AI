"""
Unit tests for the SetupNewsIntegrator.
"""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock

from market_ai.db.models import TradingSetup, NewsEvent
from market_ai.strategies.news_integrator import SetupNewsIntegrator

@pytest.mark.asyncio
async def test_news_integrator_bullish_downgrade():
    db_session = AsyncMock()
    
    # Mocking negative news (Tier 2, Negative sentiment)
    news = [
        NewsEvent(asset_id=1, sentiment="negative", source_tier=2, event_type="earnings", published_at=datetime.now(timezone.utc))
    ]
    
    mock_res = MagicMock()
    mock_res.scalars.return_value.all.return_value = news
    db_session.execute.return_value = mock_res
    
    setup = TradingSetup(
        asset_id=1,
        entry_price=100.0,
        target_1=120.0, # Bullish
        star_rating=5,
        status="validated",
        checklist_result={}
    )
    
    integrator = SetupNewsIntegrator(db_session)
    await integrator.integrate_news_with_setup(setup)
    
    # 5 star should decrease by 2 to 3 star.
    # Status should demote to watchlist_only.
    assert setup.star_rating == 3
    assert setup.status == "watchlist_only"
    assert setup.event_risk_flag is True # flagged since event_type is earnings

@pytest.mark.asyncio
async def test_news_integrator_bearish_downgrade():
    db_session = AsyncMock()
    
    # Mocking positive news
    news = [
        NewsEvent(asset_id=1, sentiment="positive", source_tier=2, event_type="other", published_at=datetime.now(timezone.utc))
    ]
    
    mock_res = MagicMock()
    mock_res.scalars.return_value.all.return_value = news
    db_session.execute.return_value = mock_res
    
    setup = TradingSetup(
        asset_id=1,
        entry_price=100.0,
        target_1=80.0, # Bearish
        star_rating=5,
        status="validated",
        checklist_result={}
    )
    
    integrator = SetupNewsIntegrator(db_session)
    await integrator.integrate_news_with_setup(setup)
    
    assert setup.star_rating == 3
    assert setup.status == "watchlist_only"

@pytest.mark.asyncio
async def test_news_integrator_rumor_demotion():
    db_session = AsyncMock()
    
    # Mocking positive rumor (Tier 4, Positive sentiment)
    news = [
        NewsEvent(asset_id=1, sentiment="positive", source_tier=4, event_type="rumor", published_at=datetime.now(timezone.utc))
    ]
    
    mock_res = MagicMock()
    mock_res.scalars.return_value.all.return_value = news
    db_session.execute.return_value = mock_res
    
    setup = TradingSetup(
        asset_id=1,
        entry_price=100.0,
        target_1=120.0, # Bullish
        star_rating=5,
        status="validated",
        checklist_result={}
    )
    
    integrator = SetupNewsIntegrator(db_session)
    await integrator.integrate_news_with_setup(setup)
    
    # Positive rumor should not upgrade but demote to watchlist because rumors are risky
    assert setup.status == "watchlist_only"
