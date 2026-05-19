from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from market_ai.data.quality.live_gate import (
    LiveDataQualityError,
    assert_live_quality_allowed,
    get_live_quality_status,
)


@pytest.mark.asyncio
async def test_live_quality_gate_blocks_missing_status():
    db = MagicMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    db.execute = AsyncMock(return_value=result)

    status = await get_live_quality_status(db, 1)
    assert status.allowed is False
    assert status.status == "missing"

    with pytest.raises(LiveDataQualityError):
        await assert_live_quality_allowed(db, 1)


@pytest.mark.asyncio
async def test_live_quality_gate_allows_warning_with_issues():
    row = MagicMock()
    row.status = "warning"
    row.issues = [{"check": "zero_volume", "severity": "warning"}]
    row.checked_at = datetime.now(timezone.utc)

    result = MagicMock()
    result.scalar_one_or_none.return_value = row
    db = MagicMock()
    db.execute = AsyncMock(return_value=result)

    status = await assert_live_quality_allowed(db, 1)
    assert status.allowed is True
    assert status.is_warning is True
    assert status.issues[0]["check"] == "zero_volume"

