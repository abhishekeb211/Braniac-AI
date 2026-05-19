import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from market_ai.db.models import TradingSetup, OhlcvBar
from market_ai.risk.setup_validator import SetupRiskValidator

@pytest.mark.asyncio
async def test_validator_reject_duplicate():
    db_session = AsyncMock()
    
    # 1. Mock _check_duplicate_setup to return True (found a duplicate)
    # The order of execution calls:
    # 1. _check_duplicate_setup
    
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = 123 # duplicate ID
    db_session.execute.return_value = result_mock
    
    validator = SetupRiskValidator(db_session)
    
    setup = TradingSetup(
        asset_id=1,
        entry_price=100.0,
        stop_loss=90.0,
        target_1=120.0,
        template_name="anish_style_hammer",
        status="detected"
    )
    
    is_valid = await validator.validate_and_size(setup)
    
    assert is_valid is False
    assert setup.status == "rejected"
    assert "Duplicate setup detected" in setup.invalidation_text

@pytest.mark.asyncio
async def test_validator_reject_low_liquidity():
    db_session = AsyncMock()
    
    # 1. Mock _check_duplicate_setup to return None (no duplicate)
    # 2. Mock _check_liquidity to return low volume
    
    result_duplicate = MagicMock()
    result_duplicate.scalar_one_or_none.return_value = None
    
    result_liquidity = MagicMock()
    result_liquidity.scalar_one_or_none.return_value = 1000.0 # Low volume < 50000
    
    db_session.execute.side_effect = [result_duplicate, result_liquidity]
    
    validator = SetupRiskValidator(db_session, min_avg_volume=50000.0)
    
    setup = TradingSetup(
        asset_id=1,
        entry_price=100.0,
        stop_loss=90.0,
        target_1=120.0,
        template_name="anish_style_hammer",
        status="detected"
    )
    
    is_valid = await validator.validate_and_size(setup)
    
    assert is_valid is False
    assert setup.status == "rejected"
    assert "Insufficient liquidity" in setup.invalidation_text
