"""
Unit tests for the setup risk validator.
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

from market_ai.db.models import TradingSetup, DataQualityCheck, CorporateAction
from market_ai.risk.setup_validator import SetupRiskValidator

@pytest.mark.asyncio
async def test_validator_success_and_sizing():
    db_session = AsyncMock()
    
    # Sequential calls:
    # 1. _check_duplicate_setup -> None
    # 2. _check_liquidity -> 100000 (high)
    # 3. _check_data_quality -> None
    # 4. _check_corporate_actions -> None
    
    res_dup = MagicMock()
    res_dup.scalar_one_or_none.return_value = None
    
    res_liq = MagicMock()
    res_liq.scalar_one_or_none.return_value = 100000.0
    
    res_dq = MagicMock()
    res_dq.scalar_one_or_none.return_value = None
    
    res_ca = MagicMock()
    res_ca.scalar_one_or_none.return_value = None
    
    db_session.execute.side_effect = [res_dup, res_liq, res_dq, res_ca]
    
    validator = SetupRiskValidator(db_session, account_size=10000.0, max_risk_pct=0.01)
    
    setup = TradingSetup(
        asset_id=1,
        entry_price=100.0,
        stop_loss=90.0,
        target_1=120.0,
        template_name="anish_style_hammer",
        status="detected",
        star_rating=5,
        checklist_result={}
    )
    
    is_valid = await validator.validate_and_size(setup)
    
    assert is_valid is True
    assert setup.status == "validated"
    assert setup.position_size == 10.0

@pytest.mark.asyncio
async def test_validator_reject_bad_dq():
    db_session = AsyncMock()
    
    # 1. _check_duplicate_setup -> None
    # 2. _check_liquidity -> 100000 (high)
    # 3. _check_data_quality -> Failed DQ
    
    res_dup = MagicMock()
    res_dup.scalar_one_or_none.return_value = None
    
    res_liq = MagicMock()
    res_liq.scalar_one_or_none.return_value = 100000.0
    
    dq_mock = DataQualityCheck(status="failed")
    res_dq = MagicMock()
    res_dq.scalar_one_or_none.return_value = dq_mock
    
    db_session.execute.side_effect = [res_dup, res_liq, res_dq]
    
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
    assert "Data quality is failed" in setup.invalidation_text
