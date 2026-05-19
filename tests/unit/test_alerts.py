import pytest
from unittest import mock
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession

from services.worker.tasks.alerts import _async_evaluate_alerts
from market_ai.db.models import AutomationRule, Asset, OhlcvBar

@pytest.mark.asyncio
async def test_evaluate_alerts_no_rules():
    """Verify that evaluate_alerts returns 0 triggered when no rules exist."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    mock_db.__aenter__.return_value = mock_db
    
    mock_result = mock.MagicMock()
    mock_result.all.return_value = []
    mock_db.execute.return_value = mock_result
    
    with mock.patch("services.worker.tasks.alerts.AsyncSessionLocal", return_value=mock_db):
        res = await _async_evaluate_alerts()
        assert res["status"] == "completed"
        assert res["triggered"] == 0

@pytest.mark.asyncio
async def test_evaluate_alerts_trigger_price_above():
    """Verify that an alert triggers when price crosses above."""
    mock_rule = AutomationRule(
        id=1,
        asset_id=42,
        trigger_type="price_above",
        trigger_config={"price": 100.0},
        action_type="alert",
        action_config={"description": "Test alert"},
        is_active=True
    )
    mock_asset = Asset(id=42, internal_symbol="AAPL")
    
    mock_bar = OhlcvBar(asset_id=42, close=105.0, interval="1d", time=datetime.now())
    
    mock_db = mock.AsyncMock(spec=AsyncSession)
    mock_db.__aenter__.return_value = mock_db
    
    # Mock first execute (fetch rules)
    mock_rules_result = mock.MagicMock()
    mock_rules_result.all.return_value = [(mock_rule, mock_asset)]
    
    # Mock second execute (fetch bar)
    mock_bar_result = mock.MagicMock()
    mock_bar_result.scalar_one_or_none.return_value = mock_bar
    
    mock_db.execute.side_effect = [mock_rules_result, mock_bar_result]
    
    with mock.patch("services.worker.tasks.alerts.AsyncSessionLocal", return_value=mock_db):
        res = await _async_evaluate_alerts()
        assert res["status"] == "completed"
        assert res["triggered"] == 1
        
        # Verify rule was deactivated
        assert mock_rule.is_active is False
        mock_db.commit.assert_called_once()
