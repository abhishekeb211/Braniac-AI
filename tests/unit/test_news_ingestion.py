"""
Unit tests for the news ingestion pipeline.
"""

import pytest
from unittest.mock import AsyncMock, patch

from market_ai.sentiment.finbert import FinBertAnalyser, _neutral_result
from market_ai.db.models import NewsEvent

@pytest.fixture
def mock_analyser():
    analyser = FinBertAnalyser()
    # Mock pipeline loading
    analyser._pipeline = "unavailable"
    return analyser

def test_event_classification(mock_analyser):
    assert mock_analyser._classify_event("Apple beats earnings estimates") == "earnings"
    assert mock_analyser._classify_event("Tesla announces 3-for-1 stock split") == "corporate_action"
    assert mock_analyser._classify_event("SEC probes crypto exchange") == "regulatory"
    assert mock_analyser._classify_event("Amazon to acquire generic tech startup") == "m&a"
    assert mock_analyser._classify_event("Random daily market chatter") == "other"

def test_source_tier_classification(mock_analyser):
    assert mock_analyser._classify_source_tier("https://www.sec.gov/news") == 1
    assert mock_analyser._classify_source_tier("https://finance.yahoo.com/news") == 2
    assert mock_analyser._classify_source_tier("https://www.random-blog.com") == 3
    assert mock_analyser._classify_source_tier("https://twitter.com/elonmusk") == 4

@patch("market_ai.sentiment.finbert.FinBertAnalyser._fetch_headlines")
@pytest.mark.asyncio
async def test_analyse_for_asset(mock_fetch, mock_analyser):
    mock_fetch.return_value = [
        {"title": "Apple beats Q3 revenue", "link": "https://finance.yahoo.com", "published_at": None}
    ]
    
    # Bypass actual finbert inference, we just want to see the dictionary packing
    with patch.object(mock_analyser, "analyse") as mock_analyse:
        mock_analyse.return_value = {
            "sentiment": "positive",
            "positive": 0.8,
            "negative": 0.1,
            "neutral": 0.1,
            "headlines_analysed": 1,
            "model": "ProsusAI/finbert",
            "articles": [
                {
                    "headline": "Apple beats Q3 revenue",
                    "url": "https://finance.yahoo.com",
                    "published_at": None,
                    "sentiment": "positive",
                    "event_type": "earnings",
                    "source_tier": 2
                }
            ]
        }
        
        result = await mock_analyser.analyse_for_asset("AAPL", "us")
        
        assert result["ticker"] == "AAPL"
        assert len(result["articles"]) == 1
        assert result["articles"][0]["event_type"] == "earnings"
        assert result["articles"][0]["source_tier"] == 2
