import pytest
from unittest import mock
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import Asset, DataQualityCheck
from market_ai.data.blocking_guard import gate_signal_generation, SignalBlockedException

@gate_signal_generation
async def mock_generate_signals(db: AsyncSession, asset_id: int) -> str:
    return "SUCCESS_SIGNALS"

@pytest.mark.asyncio
async def test_gate_signal_generation_blocked_stale():
    """Verify that a stale asset triggers the blocking exception."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    mock_db.__aenter__.return_value = mock_db

    mock_asset = mock.MagicMock(spec=Asset)
    mock_asset.internal_symbol = "TCS"
    
    mock_asset_res = mock.MagicMock()
    mock_asset_res.scalar_one_or_none.return_value = mock_asset

    mock_dq = mock.MagicMock(spec=DataQualityCheck)
    mock_dq.status = "stale"

    mock_dq_res = mock.MagicMock()
    mock_dq_res.scalar_one_or_none.return_value = mock_dq

    mock_db.execute.side_effect = [mock_asset_res, mock_dq_res]

    with pytest.raises(SignalBlockedException) as exc_info:
        await mock_generate_signals(mock_db, asset_id=12)
        
    assert "SIGNAL GENERATION BLOCKED" in str(exc_info.value)
    assert "Asset TCS matches status: STALE" in str(exc_info.value)

@pytest.mark.asyncio
async def test_gate_signal_generation_allowed_clean():
    """Verify that a clean asset proceeds through the workflow without blocks."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    mock_db.__aenter__.return_value = mock_db

    mock_asset = mock.MagicMock(spec=Asset)
    mock_asset.internal_symbol = "RELIANCE"
    
    mock_asset_res = mock.MagicMock()
    mock_asset_res.scalar_one_or_none.return_value = mock_asset

    mock_dq = mock.MagicMock(spec=DataQualityCheck)
    mock_dq.status = "warning"

    mock_dq_res = mock.MagicMock()
    mock_dq_res.scalar_one_or_none.return_value = mock_dq

    mock_db.execute.side_effect = [mock_asset_res, mock_dq_res]

    res = await mock_generate_signals(mock_db, asset_id=4)
    assert res == "SUCCESS_SIGNALS"
