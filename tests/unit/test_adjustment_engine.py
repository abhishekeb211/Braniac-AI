"""
Unit tests for the corporate actions adjustment engine.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone, timedelta

from market_ai.db.models import Asset, OhlcvBar, CorporateAction
from market_ai.data.actions.adjustment_engine import apply_corporate_actions, rollback_corporate_action

@pytest.mark.asyncio
async def test_apply_and_rollback_corporate_actions():
    db_session = AsyncMock()

    action_date = datetime.now(timezone.utc) - timedelta(days=5)
    
    # Mock return for unapplied actions
    mock_action = CorporateAction(
        id=1,
        asset_id=1,
        action_type="split",
        action_date=action_date,
        adjustment_factor=2.0,
        applied=False
    )
    
    # Setup the mock query response
    scalars = MagicMock()
    scalars.all.return_value = [mock_action]
    result = MagicMock()
    result.scalars.return_value = scalars
    result.scalar_one_or_none.return_value = mock_action
    
    db_session.execute.return_value = result

    # 1. Test Application
    applied_count = await apply_corporate_actions(db_session, 1)
    
    assert applied_count == 1
    assert mock_action.applied is True
    assert mock_action.applied_at is not None
    assert db_session.commit.called

    # 2. Test Rollback
    success = await rollback_corporate_action(db_session, 1)
    
    assert success is True
    assert mock_action.applied is False
    assert mock_action.applied_at is None
    assert db_session.commit.call_count == 2
