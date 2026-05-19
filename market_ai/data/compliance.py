"""
Market Data Compliance Module.
Enforces licensing restrictions based on DATA_LICENSE_MODE.
"""

from __future__ import annotations

from fastapi import HTTPException, status
from config.settings import get_settings

settings = get_settings()


def enforce_data_compliance(interval: str, endpoint_type: str = "api") -> None:
    """
    Validates if the requested data interval is permitted under the current licensing mode.
    
    Args:
        interval: The timeframe requested (e.g., "1d", "1m", "5m").
        endpoint_type: The type of endpoint making the request ("api", "dashboard").
        
    Raises:
        HTTPException: 403 Forbidden if the request violates licensing.
    """
    if settings.data_license_mode == "licensed":
        # Fully licensed environments have no restrictions.
        return

    # In "internal" mode, restrict intraday data.
    # Supported EOD / higher timeframe intervals:
    allowed_internal_intervals = {"1d", "1w", "1M"}

    if interval not in allowed_internal_intervals:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Compliance restriction: Intraday data ({interval}) is not permitted "
                "under the current 'internal' license mode. Please request '1d' or upgrade license."
            ),
        )
