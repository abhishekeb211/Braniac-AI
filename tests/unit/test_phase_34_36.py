import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from market_ai.news.processor import NewsProcessor
from market_ai.news.classifier import NewsClassifier

@pytest.fixture
def news_xml():
    return """<?xml version="1.0" encoding="UTF-8" ?>
<rss version="2.0">
<channel>
 <title>Test News</title>
 <item>
  <title>Apple profits surge by 20 percent</title>
  <link>http://feeds.finance.yahoo.com/apple1</link>
  <description>Strong quarterly results.</description>
  <pubDate>Mon, 06 May 2026 12:00:00 GMT</pubDate>
 </item>
 <item>
  <title>Tesla stock plunges on lawsuit</title>
  <link>http://feeds.finance.yahoo.com/tesla1</link>
  <description>Legal troubles ahead.</description>
  <pubDate>Mon, 06 May 2026 13:00:00 GMT</pubDate>
 </item>
</channel>
</rss>"""

@patch("market_ai.news.processor.secure_fetch_rss")
def test_news_processor_deduplication(mock_fetch, news_xml):
    mock_fetch.return_value = news_xml
    processor = NewsProcessor()
    
    # 1. First pass
    events = processor.process_feed("http://feeds.finance.yahoo.com/rss")
    assert len(events) == 2
    assert events[0]["headline"] == "Apple profits surge by 20 percent"
    
    # 2. Second pass with same feed - should be deduplicated
    events_dup = processor.process_feed("http://feeds.finance.yahoo.com/rss")
    assert len(events_dup) == 0

def test_news_classifier_rules():
    classifier = NewsClassifier(use_llm=False)
    
    # Positive Earnings
    res1 = classifier.classify("Apple profits surge in Q1")
    assert res1["sentiment"] == "positive"
    assert res1["event_type"] == "earnings"
    assert res1["impact_level"] == "medium"
    assert "financial_performance" in res1["risk_tags"]
    
    # Negative Regulatory
    res2 = classifier.classify("SEC investigation into Tesla fraud")
    assert res2["sentiment"] == "negative"
    assert res2["event_type"] == "regulatory"
    assert res2["impact_level"] == "high"
    assert "regulatory_threat" in res2["risk_tags"]
    
    # Neutral/Other
    res3 = classifier.classify("New iPhone colors announced")
    assert res3["sentiment"] == "neutral"
    assert res3["event_type"] == "other"
    assert res3["impact_level"] == "low"
    assert "general_news" in res3["risk_tags"]

@patch("ollama.chat")
def test_news_classifier_llm_mock(mock_chat):
    # Mock LLM response
    mock_chat.return_value = {
        'message': {
            'content': '{"sentiment": "positive", "event_type": "corporate", "confidence": 0.9, "impact_level": "medium", "risk_tags": ["m&a_catalyst"]}'
        }
    }
    
    classifier = NewsClassifier(use_llm=True)
    classifier._llm_available = True # Force available for test
    
    res = classifier.classify("Microsoft acquires small AI startup")
    assert res["sentiment"] == "positive"
    assert res["event_type"] == "corporate"
    assert res["confidence"] == 0.9
    assert res["impact_level"] == "medium"
    assert "m&a_catalyst" in res["risk_tags"]

