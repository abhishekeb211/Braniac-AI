import pytest
from unittest.mock import AsyncMock, MagicMock
from fastapi import HTTPException
from services.api.routers.models import (
    StatusUpdateRequest,
    PromoteRequest,
    update_model_lifecycle_status,
    promote_model_governance,
)
from market_ai.db.models import ModelRegistry, AuditLog, User

@pytest.mark.asyncio
async def test_update_model_lifecycle_status():
    db = MagicMock()
    db.execute = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    user = User(id=1, username="admin")
    payload = StatusUpdateRequest(status="candidate", dataset_version="v1.2", comments="Approved for sandbox")

    # Mock DB query to return a ModelRegistry entry
    model_entry = ModelRegistry(model_name="ensemble_v1_equity_us", is_active=False)
    mock_execute_result = MagicMock()
    mock_execute_result.scalar_one_or_none.return_value = model_entry
    db.execute.return_value = mock_execute_result

    # Status candidate does not alter is_active
    res = await update_model_lifecycle_status(
        model_name="ensemble_v1_equity_us",
        payload=payload,
        db=db,
        current_user=user,
    )
    
    assert res["model_name"] == "ensemble_v1_equity_us"
    assert res["status"] == "candidate"
    assert res["dataset_version"] == "v1.2"
    assert res["comments"] == "Approved for sandbox"


@pytest.mark.asyncio
async def test_update_model_lifecycle_status_production():
    db = MagicMock()
    db.execute = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    user = User(id=1, username="admin")
    payload = StatusUpdateRequest(status="production", dataset_version="v2.0", comments="Deploying to prod")

    model_entry = ModelRegistry(model_name="ensemble_v1_equity_us", is_active=False)
    mock_execute_result = MagicMock()
    mock_execute_result.scalar_one_or_none.return_value = model_entry
    db.execute.return_value = mock_execute_result

    res = await update_model_lifecycle_status(
        model_name="ensemble_v1_equity_us",
        payload=payload,
        db=db,
        current_user=user,
    )
    
    assert res["status"] == "production"
    assert model_entry.is_active is True


@pytest.mark.asyncio
async def test_promote_model_governance():
    db = MagicMock()
    db.execute = AsyncMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    user = User(id=1, username="admin")
    payload = PromoteRequest(is_champion=True, dataset_version="v2.1", comments="Swapping model")

    model_entry = ModelRegistry(model_name="ensemble_v1_equity_us", asset_type="equity_us", is_active=False)
    mock_execute_result = MagicMock()
    mock_execute_result.scalar_one_or_none.return_value = model_entry
    
    # Return empty list of other active champions to demote
    mock_scalars = MagicMock()
    mock_scalars.all.return_value = []
    mock_other_result = MagicMock()
    mock_other_result.scalars.return_value = mock_scalars
    
    db.execute.side_effect = [mock_execute_result, mock_other_result]

    res = await promote_model_governance(
        model_name="ensemble_v1_equity_us",
        payload=payload,
        db=db,
        current_user=user,
    )

    assert res["is_active"] is True
    assert res["role"] == "champion"
