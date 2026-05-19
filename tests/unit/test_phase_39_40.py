import pytest
from unittest.mock import AsyncMock, patch
import httpx

from market_ai.notifications.notifier import SignalNotifier

@pytest.mark.asyncio
@patch("httpx.AsyncClient.post")
async def test_telegram_notification(mock_post):
    mock_post.return_value = MagicMock(status_code=200)
    
    signal_data = {
        "symbol": "TCS.NS",
        "direction": "BUY",
        "entry_price": 4000.0,
        "stop_loss": 3900.0,
        "target_1": 4200.0,
        "confidence": 0.85,
        "trigger_reason": "Double bottom confirmed"
    }
    
    with patch("market_ai.notifications.notifier.get_settings") as mock_settings:
        mock_settings.return_value.telegram_bot_token = "dummy_token"
        mock_settings.return_value.telegram_chat_id = "12345"
        
        success = await SignalNotifier.notify_telegram(signal_data)
        assert success is True
        
        # Verify message content
        args, kwargs = mock_post.call_args
        message = kwargs["json"]["text"]
        assert "TCS.NS" in message
        assert "Entry:* 4000.0" in message
        assert "85.00%" in message

@pytest.mark.asyncio
@patch("httpx.AsyncClient.post")
@patch("asyncio.sleep", return_value=None) # Skip sleep for fast tests
async def test_webhook_dispatch_retry(mock_sleep, mock_post):
    # Mock failure twice, then success
    mock_post.side_effect = [
        httpx.HTTPError("Failed"),
        httpx.HTTPError("Failed"),
        MagicMock(status_code=200)
    ]
    
    signal_data = {"symbol": "BTC/USDT", "direction": "BUY"}
    
    with patch("market_ai.notifications.notifier.get_settings") as mock_settings:
        mock_settings.return_value.webhook_url = "http://example.com/webhook"
        
        success = await SignalNotifier.dispatch_webhook(signal_data)
        assert success is True
        assert mock_post.call_count == 3
        assert mock_sleep.call_count == 2

from unittest.mock import MagicMock
