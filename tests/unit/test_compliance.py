"""
Unit tests for the Market Data Compliance Module.
"""

import pytest
from fastapi import HTTPException
from market_ai.data.compliance import enforce_data_compliance
from config.settings import get_settings

settings = get_settings()


def test_compliance_allows_eod_data():
    # Setup test condition
    original_mode = settings.data_license_mode
    settings.data_license_mode = "internal"

    try:
        # 1d should not raise an exception
        enforce_data_compliance(interval="1d")
        enforce_data_compliance(interval="1w")
        enforce_data_compliance(interval="1M")
    except HTTPException:
        pytest.fail("HTTPException raised unexpectedly for valid EOD interval.")
    finally:
        # Teardown
        settings.data_license_mode = original_mode


def test_compliance_blocks_intraday_in_internal_mode():
    original_mode = settings.data_license_mode
    settings.data_license_mode = "internal"

    try:
        with pytest.raises(HTTPException) as excinfo:
            enforce_data_compliance(interval="1m")
        
        assert excinfo.value.status_code == 403
        assert "Intraday data" in excinfo.value.detail
        
        with pytest.raises(HTTPException) as excinfo2:
            enforce_data_compliance(interval="1h")
            
        assert excinfo2.value.status_code == 403
    finally:
        settings.data_license_mode = original_mode


def test_compliance_allows_all_in_licensed_mode():
    original_mode = settings.data_license_mode
    settings.data_license_mode = "licensed"

    try:
        # Licensed mode should allow 1m, 5m, etc.
        enforce_data_compliance(interval="1m")
        enforce_data_compliance(interval="15m")
        enforce_data_compliance(interval="1h")
    except HTTPException:
        pytest.fail("HTTPException raised unexpectedly in licensed mode.")
    finally:
        settings.data_license_mode = original_mode
