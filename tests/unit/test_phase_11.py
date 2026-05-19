import pytest
from unittest import mock
from datetime import datetime
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Asset, CorporateAction
from market_ai.data.actions.corporate_action_tracker import register_corporate_action, ActionSchema

@pytest.mark.asyncio
async def test_register_corporate_action_success():
    """Verify that a stock split is successfully saved and multipliers cast to Decimals."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    
    # Mock asset query
    mock_asset = mock.MagicMock(spec=Asset)
    mock_asset.id = 12
    
    # Mock duplication check (returns None -> no duplicate)
    mock_asset_result = mock.MagicMock()
    mock_asset_result.scalar_one_or_none.return_value = mock_asset
    
    mock_dup_result = mock.MagicMock()
    mock_dup_result.scalar_one_or_none.return_value = None
    
    # Sequence the execution returns: First execute returns asset, second returns duplicate check
    mock_db.execute.side_effect = [mock_asset_result, mock_dup_result]
    
    action = ActionSchema(
        internal_symbol="AAPL",
        action_type="split",
        action_date=datetime(2026, 6, 1),
        adjustment_factor=0.1,  # e.g., 10:1 split
        details={"ratio": "10:1"}
    )
    
    result = await register_corporate_action(mock_db, action)
    
    assert result is not None
    assert result.asset_id == 12
    assert result.action_type == "split"
    assert result.adjustment_factor == Decimal("0.1")
    assert result.applied is False
    mock_db.add.assert_called_once()
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once()

@pytest.mark.asyncio
async def test_register_corporate_action_duplicate_skipped():
    """Verify duplicate checks block secondary registration attempts."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    
    mock_asset = mock.MagicMock(spec=Asset)
    mock_asset.id = 12
    
    mock_existing_action = mock.MagicMock(spec=CorporateAction)
    
    # Return sequence: asset exists, duplicate action exists
    mock_asset_result = mock.MagicMock()
    mock_asset_result.scalar_one_or_none.return_value = mock_asset
    mock_dup_result = mock.MagicMock()
    mock_dup_result.scalar_one_or_none.return_value = mock_existing_action
    
    mock_db.execute.side_effect = [mock_asset_result, mock_dup_result]
    
    action = ActionSchema(
        internal_symbol="AAPL",
        action_type="dividend",
        action_date=datetime(2026, 6, 1),
        dividend_amount=0.50
    )
    
    result = await register_corporate_action(mock_db, action)
    
    # Assert we returned the existing record
    assert result is mock_existing_action
    
    # Verify no new writes were performed
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_called()

@pytest.mark.asyncio
async def test_register_corporate_action_missing_asset():
    """Verify graceful handling when symbol is missing from registry."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    
    mock_asset_result = mock.MagicMock()
    mock_asset_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_asset_result
    
    action = ActionSchema(
        internal_symbol="UNKNOWN",
        action_type="split",
        action_date=datetime.now()
    )
    
    result = await register_corporate_action(mock_db, action)
    assert result is None
    mock_db.add.assert_not_called()
