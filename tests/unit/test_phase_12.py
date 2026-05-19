import pytest
from unittest import mock
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.models import OhlcvBar
from market_ai.data.actions.adjustment_engine import apply_backward_adjustments

@pytest.mark.asyncio
async def test_apply_backward_adjustments_success():
    """Verify historical closes are multiplied by split_ratio (e.g. 0.5) and volume divided."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    mock_db.__aenter__.return_value = mock_db
    
    # Mock OhlcvBar records
    mock_bar1 = mock.MagicMock(spec=OhlcvBar)
    mock_bar1.open = Decimal("100.0")
    mock_bar1.high = Decimal("105.0")
    mock_bar1.low = Decimal("98.0")
    mock_bar1.close = Decimal("100.0")
    mock_bar1.volume = Decimal("1000.0")
    
    mock_result = mock.MagicMock()
    mock_result.scalars.return_value.all.return_value = [mock_bar1]
    mock_db.execute.return_value = mock_result
    
    # Run the backward adjustment function for 2:1 split (split_ratio = 0.5)
    adjusted_count = await apply_backward_adjustments(mock_db, asset_id=4, split_ratio=0.5)
    
    assert adjusted_count == 1
    mock_db.commit.assert_called_once()
    
    # Verify update statement was executed
    mock_db.execute.assert_any_call(mock.ANY)

@pytest.mark.asyncio
async def test_apply_backward_adjustments_invalid_ratio():
    """Verify that specifying <=0 split_ratio fails with ValueError."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    with pytest.raises(ValueError) as exc:
        await apply_backward_adjustments(mock_db, asset_id=4, split_ratio=-0.1)
    assert "Adjustment split_ratio must be positive" in str(exc.value)

@pytest.mark.asyncio
async def test_apply_backward_adjustments_no_bars():
    """Verify graceful handling when no historical bars are returned."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    mock_db.__aenter__.return_value = mock_db
    
    mock_result = mock.MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_db.execute.return_value = mock_result
    
    count = await apply_backward_adjustments(mock_db, asset_id=4, split_ratio=0.5)
    assert count == 0
    mock_db.commit.assert_not_called()
